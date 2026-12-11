"""面向大型 Obsidian Vault 的 SQLite FTS5 增量索引。"""
from __future__ import annotations

import hashlib
import logging
import re
import sqlite3
import threading
from dataclasses import dataclass
from pathlib import Path
from collections.abc import Callable

logger = logging.getLogger(__name__)
_index_lock = threading.Lock()
_SKIP_STEMS = {
    "manifest", "manifest_clean", "index", "readme", "toc", "summary",
    "目录", "索引", "清单", "总览",
}


@dataclass(slots=True)
class IndexedChunk:
    title: str
    heading: str
    content: str
    path: str
    score: float


def _connect(index_path: Path) -> sqlite3.Connection:
    index_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(index_path, timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=NORMAL")
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS vault_files (
            path TEXT PRIMARY KEY,
            mtime_ns INTEGER NOT NULL,
            size INTEGER NOT NULL,
            content_hash TEXT NOT NULL,
            indexed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        CREATE VIRTUAL TABLE IF NOT EXISTS vault_chunks USING fts5(
            path UNINDEXED,
            title,
            heading,
            content,
            tokenize='unicode61'
        );
        CREATE TABLE IF NOT EXISTS index_meta (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        );
        """
    )
    return conn


def _split_markdown(text: str, max_chars: int = 2400, overlap: int = 180) -> list[tuple[str, str]]:
    sections: list[tuple[str, str]] = []
    heading = "正文"
    lines: list[str] = []

    def flush() -> None:
        body = "\n".join(lines).strip()
        if not body:
            return
        start = 0
        while start < len(body):
            end = min(start + max_chars, len(body))
            sections.append((heading, body[start:end]))
            if end >= len(body):
                break
            start = max(end - overlap, start + 1)

    for line in text.splitlines():
        match = re.match(r"^#{1,6}\s+(.+?)\s*$", line)
        if match:
            flush()
            heading = match.group(1).strip()
            lines = []
        else:
            lines.append(line)
    flush()
    return sections


def _fingerprint(path: Path) -> tuple[int, int, str, str]:
    raw = path.read_bytes()
    stat = path.stat()
    return stat.st_mtime_ns, stat.st_size, hashlib.sha1(raw).hexdigest(), raw.decode("utf-8", "ignore")


def _should_skip(path: Path) -> bool:
    stem = path.stem.lower().replace("-", "_").replace(" ", "_")
    return any(marker in stem for marker in _SKIP_STEMS)


def build_incremental(
    vault_path: str,
    index_path: str,
    include_dirs: list[str] | None = None,
    progress: Callable[[int, int], None] | None = None,
    cancel_event: threading.Event | None = None,
) -> dict[str, int]:
    """新增/更新变化文件并删除已不存在文件，返回本次统计。"""
    vault = Path(vault_path).resolve()
    target = Path(index_path).resolve()
    if not vault.exists():
        raise FileNotFoundError(f"Obsidian Vault 不存在: {vault}")

    with _index_lock:
        conn = _connect(target)
        try:
            known = {
                row["path"]: (row["mtime_ns"], row["size"], row["content_hash"])
                for row in conn.execute("SELECT path, mtime_ns, size, content_hash FROM vault_files")
            }
            current: set[str] = set()
            added = updated = unchanged = skipped = chunks = 0

            roots = []
            for name in include_dirs or []:
                candidate = (vault / name).resolve()
                if candidate.exists() and (candidate == vault or vault in candidate.parents):
                    roots.append(candidate)
            if not roots:
                roots = [vault]

            markdown_files = [md for root in roots for md in root.rglob("*.md")]
            total = len(markdown_files)
            for position, md in enumerate(markdown_files, 1):
                if cancel_event and cancel_event.is_set():
                    conn.commit()
                    return {
                        "added": added, "updated": updated, "removed": 0,
                        "unchanged": unchanged, "skipped": skipped,
                        "chunks_written": chunks, "cancelled": 1,
                    }
                relative = md.relative_to(vault)
                if any(part.startswith(".") for part in relative.parts):
                    skipped += 1
                    continue
                if _should_skip(md):
                    skipped += 1
                    continue
                rel = relative.as_posix()
                current.add(rel)
                stat = md.stat()
                previous = known.get(rel)
                if previous and previous[0] == stat.st_mtime_ns and previous[1] == stat.st_size:
                    unchanged += 1
                    continue
                mtime_ns, size, digest, text = _fingerprint(md)
                if previous and previous[2] == digest:
                    conn.execute(
                        "UPDATE vault_files SET mtime_ns=?, size=? WHERE path=?",
                        (mtime_ns, size, rel),
                    )
                    unchanged += 1
                    continue
                if len(text.strip()) < 50:
                    skipped += 1
                    continue
                conn.execute("DELETE FROM vault_chunks WHERE path=?", (rel,))
                title = md.stem
                parts = _split_markdown(text)
                conn.executemany(
                    "INSERT INTO vault_chunks(path, title, heading, content) VALUES (?, ?, ?, ?)",
                    [(rel, title, heading, content) for heading, content in parts],
                )
                conn.execute(
                    """INSERT INTO vault_files(path, mtime_ns, size, content_hash)
                       VALUES (?, ?, ?, ?)
                       ON CONFLICT(path) DO UPDATE SET
                         mtime_ns=excluded.mtime_ns, size=excluded.size,
                         content_hash=excluded.content_hash, indexed_at=CURRENT_TIMESTAMP""",
                    (rel, mtime_ns, size, digest),
                )
                chunks += len(parts)
                if previous:
                    updated += 1
                else:
                    added += 1
                if (added + updated) % 500 == 0:
                    conn.commit()
                if progress and (position == total or position % 100 == 0):
                    progress(position, total)

            removed_paths = set(known) - current
            for rel in removed_paths:
                conn.execute("DELETE FROM vault_chunks WHERE path=?", (rel,))
                conn.execute("DELETE FROM vault_files WHERE path=?", (rel,))
            conn.execute(
                "INSERT OR REPLACE INTO index_meta(key, value) VALUES ('vault_path', ?)",
                (str(vault),),
            )
            conn.execute(
                "INSERT OR REPLACE INTO index_meta(key, value) VALUES ('include_dirs', ?)",
                (",".join(include_dirs or []),),
            )
            conn.commit()
            result = {
                "added": added,
                "updated": updated,
                "removed": len(removed_paths),
                "unchanged": unchanged,
                "skipped": skipped,
                "chunks_written": chunks,
            }
            logger.info("Obsidian 增量索引完成: %s", result)
            return result
        finally:
            conn.close()


def _fts_expression(terms: list[str]) -> str:
    safe: list[str] = []
    for term in terms:
        cleaned = re.sub(r"[\"'():*^]", " ", term).strip()
        if len(cleaned) >= 2:
            safe.append(f'"{cleaned}"')
    return " OR ".join(safe[:12])


def search(index_path: str, terms: list[str], top_k: int = 8, *, literal_first: bool = False) -> list[IndexedChunk]:
    target = Path(index_path).resolve()
    if not target.exists():
        return []
    expression = _fts_expression(terms)
    if not expression:
        return []
    conn = _connect(target)
    try:
        rows = [] if literal_first else conn.execute(
            """SELECT path, title, heading,
                      snippet(vault_chunks, 3, '', '', ' … ', 80) AS excerpt,
                      bm25(vault_chunks, 0.0, 8.0, 4.0, 1.0) AS rank
               FROM vault_chunks
               WHERE vault_chunks MATCH ?
               ORDER BY rank
               LIMIT ?""",
            (expression, min(max(top_k, 1), 30)),
        ).fetchall()
        if not rows and any(re.search(r"[\u4e00-\u9fff]", term) for term in terms):
            # unicode61 treats continuous Chinese as one token. Preserve the
            # existing index and use literal substring matching on zero hits.
            chinese = list(dict.fromkeys(t.strip() for t in terms if len(t.strip()) >= 2))[:8]
            clauses = []
            values = []
            for term in chinese:
                clauses.append("(instr(title, ?) > 0 OR instr(heading, ?) > 0 OR instr(content, ?) > 0)")
                values.extend([term, term, term])
            fallback = conn.execute(
                "SELECT path, title, heading, content FROM vault_chunks WHERE "
                + " OR ".join(clauses), values,
            )
            best = []
            for row in fallback:
                score = sum(8 * (t in row['title']) + 4 * (t in row['heading']) + row['content'].count(t) for t in chinese)
                positions = [row['content'].find(t) for t in chinese if t in row['content']]
                start = max(0, min(positions, default=0) - 120)
                best.append((score, IndexedChunk(row['title'], row['heading'], row['content'][start:start+2400], row['path'], float(score))))
                # Keep memory bounded even when many long documents match.
                if len(best) > 200:
                    best.sort(key=lambda item:item[0], reverse=True)
                    del best[30:]
            best.sort(key=lambda item:item[0], reverse=True)
            return [item[1] for item in best[:min(max(top_k, 1), 30)]]
        return [
            IndexedChunk(
                title=row["title"],
                heading=row["heading"],
                content=row["excerpt"],
                path=row["path"],
                score=1.0 / (1.0 + abs(float(row["rank"]))),
            )
            for row in rows
        ]
    finally:
        conn.close()


def stats(index_path: str) -> dict[str, int | str | bool]:
    target = Path(index_path).resolve()
    if not target.exists():
        return {"ready": False, "files": 0, "chunks": 0}
    conn = _connect(target)
    try:
        files = conn.execute("SELECT count(*) FROM vault_files").fetchone()[0]
        chunks = conn.execute("SELECT count(*) FROM vault_chunks").fetchone()[0]
        return {"ready": True, "files": files, "chunks": chunks, "path": str(target)}
    finally:
        conn.close()
