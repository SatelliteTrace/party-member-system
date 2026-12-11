"""Obsidian 本地知识库检索（v2 - 参考官方 obsidian skill 改进）。

核心改进：
  1. 检索时同时搜索"文件名"和"文件内容"，不仅靠正文命中
  2. 大幅提升正文片段长度（800 → 4000），确保 LLM 拿到足够上下文
  3. 更智能的相关性过滤：标题命中权重更高，短文档优先
  4. 避免返回 manifest/索引文件等无实质内容的文件
  5. 加载日志输出更多调试信息

适用于中小型 vault（数百篇以内）。大型库可换成 sqlite FTS5 或向量库。
"""
from __future__ import annotations

import logging
import re
from pathlib import Path
from typing import List

from ..config import settings
from .base import KnowledgeChunk, KnowledgeSource
from . import obsidian_index

logger = logging.getLogger(__name__)

_cache: list[dict] | None = None  # [{title, path, full_text, sections:[{heading,text}]}]

# 应跳过的文件名模式（索引/清单/配置类文件，无实质学习内容）
_SKIP_FILES = {
    "manifest", "manifest_clean", "index", "readme", "toc", "summary",
    "目录", "索引", "清单", "总览",
}


def is_configured() -> bool:
    return bool(settings.obsidian_vault_path) and Path(settings.obsidian_vault_path).exists()


def _should_skip(filename: str) -> bool:
    """判断文件是否应该跳过（索引/清单类文件无实质内容）。"""
    stem = filename.lower().replace("-", "_").replace(" ", "_")
    for skip in _SKIP_FILES:
        if skip in stem:
            return True
    return False


def _load_vault() -> list[dict]:
    global _cache
    if _cache is not None:
        return _cache

    vault = Path(settings.obsidian_vault_path)
    docs: list[dict] = []
    if not vault.exists():
        logger.warning("Obsidian vault 路径不存在: %s", vault)
        _cache = docs
        return docs

    loaded = 0
    skipped = 0
    for md in vault.rglob("*.md"):
        try:
            text = md.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            continue
        # 跳过隐藏目录（.obsidian 等）
        if any(part.startswith(".") for part in md.relative_to(vault).parts):
            continue
        # 跳过索引/清单类文件
        if _should_skip(md.stem):
            skipped += 1
            continue
        # 跳过内容过短的文件（< 50 字符，可能是空模板）
        if len(text.strip()) < 50:
            skipped += 1
            continue

        sections = _split_sections(text)
        docs.append(
            {
                "title": md.stem,
                "path": str(md.relative_to(vault)).replace("\\", "/"),
                "full_text": text,
                "sections": sections,
            }
        )
        loaded += 1

    logger.info("Obsidian vault 加载完成: %d 篇有效笔记, 跳过 %d 篇（索引/空文件）", loaded, skipped)
    _cache = docs
    return docs


def _split_sections(text: str) -> list[dict]:
    """按 markdown 标题切分。"""
    sections: list[dict] = []
    current_heading = "开头"
    current_lines: list[str] = []
    for line in text.splitlines():
        m = re.match(r"^(#{1,6})\s+(.*)$", line)
        if m:
            if current_lines:
                sections.append({"heading": current_heading, "text": "\n".join(current_lines).strip()})
            current_heading = m.group(2).strip()
            current_lines = []
        else:
            current_lines.append(line)
    if current_lines:
        sections.append({"heading": current_heading, "text": "\n".join(current_lines).strip()})
    # 过滤空段落
    return [s for s in sections if s["text"]]


def reload() -> None:
    """强制重新加载 vault（知识库更新后调用）。"""
    global _cache
    _cache = None
    if settings.obsidian_auto_index:
        obsidian_index.build_incremental(
            settings.obsidian_vault_path,
            settings.obsidian_index_path,
            settings.obsidian_include_dirs_list,
        )
    else:
        _load_vault()


def search(query: str, *, top_k: int = 5, keywords: list[str] | None = None) -> List[KnowledgeChunk]:
    """关键词检索 vault。

    Args:
        query: 原始查询
        top_k: 返回最多条数
        keywords: 可选，外部传入的语义关键词（来自 DeepSeek 生成）。
                  优先使用 keywords；否则用 jieba 分词；再否则按标点切分。
    """
    # 关键词提取：优先用传入的语义关键词
    if keywords:
        kws = [k for k in keywords if isinstance(k, str) and len(k) >= 2]
    else:
        try:
            import jieba.analyse
            kws = jieba.analyse.extract_tags(query, topK=8)
        except ImportError:
            kws = []
        if not kws:
            kws = [w for w in re.split(r"[\s,，。、；;！!?？]+", query) if len(w) >= 2]

    if not kws:
        kws = [query]

    if settings.obsidian_auto_index:
        index_file = Path(settings.obsidian_index_path)
        if not index_file.exists():
            obsidian_index.build_incremental(
                settings.obsidian_vault_path,
                settings.obsidian_index_path,
                settings.obsidian_include_dirs_list,
            )
        # Short Chinese phrases should not be diluted into generic OR terms.
        phrase = query.strip()
        rows = []
        if 2 <= len(phrase) <= 40 and re.search(r"[\u4e00-\u9fff]", phrase):
            rows = obsidian_index.search(
                settings.obsidian_index_path, [phrase], top_k=top_k, literal_first=True,
            )
        if not rows:
            rows = obsidian_index.search(settings.obsidian_index_path, kws, top_k=top_k)
        return [
            KnowledgeChunk(
                source=KnowledgeSource.OBSIDIAN,
                title=f"{row.title} · {row.heading}",
                content=row.content,
                url=f"obsidian://open?path={row.path}",
                score=row.score,
            )
            for row in rows
        ]

    docs = _load_vault()
    if not docs:
        return []

    logger.info("Obsidian search: query=%s, keywords=%s", query[:40], kws)

    # 对每个文档打分（综合标题 + 全文）
    scored: list[tuple[float, dict, dict | None]] = []  # (score, doc, section_or_none)
    for doc in docs:
        title = doc["title"]
        title_lower = title.lower()
        full_text = doc["full_text"]
        full_text_lower = full_text.lower()

        # === 标题打分 ===
        title_score = 0
        for kw in kws:
            kw_lower = kw.lower()
            if kw_lower in title_lower:
                title_score += 5  # 标题命中权重最高

        # === 全文打分 ===
        full_text_score = 0
        for kw in kws:
            kw_lower = kw.lower()
            cnt = full_text_lower.count(kw_lower)
            full_text_score += cnt

        # 综合分数 = 标题分 × 5 + 全文分
        doc_total_score = title_score * 5 + full_text_score

        if doc_total_score <= 0:
            continue

        # === 找最相关的 section ===
        best_sec: dict | None = None
        best_sec_score = 0
        for sec in doc["sections"]:
            sec_text = sec["text"]
            sec_text_lower = sec_text.lower()
            sec_score = 0
            for kw in kws:
                kw_lower = kw.lower()
                # section 标题命中
                if kw_lower in sec["heading"].lower():
                    sec_score += 3
                # section 正文命中
                sec_score += sec_text_lower.count(kw_lower)
            if sec_score > best_sec_score:
                best_sec_score = sec_score
                best_sec = sec

        scored.append((doc_total_score, doc, best_sec))

    scored.sort(key=lambda x: x[0], reverse=True)

    # 相关性过滤：只保留分数 >= 最高分 1/5 的结果
    if scored:
        max_score = scored[0][0]
        threshold = max_score / 5
        before = len(scored)
        scored = [s for s in scored if s[0] >= threshold]
        logger.info("Obsidian 相关性过滤: %d → %d 条 (阈值 %.1f, 最高分 %.1f)",
                    before, len(scored), threshold, max_score)

    chunks: list[KnowledgeChunk] = []
    for score, doc, sec in scored[:top_k]:
        # 优先用最相关 section 的文本，如果没有则用全文前 4000 字
        if sec and sec["text"]:
            snippet = sec["text"][:4000]
            display_title = f"{doc['title']} · {sec['heading']}"
        else:
            snippet = doc["full_text"][:4000]
            display_title = doc["title"]

        chunks.append(
            KnowledgeChunk(
                source=KnowledgeSource.OBSIDIAN,
                title=display_title,
                content=snippet,
                url=f"obsidian://{doc['path']}",
                score=float(score),
                extra={"path": doc["path"]},
            )
        )
    logger.info("Obsidian 检索完成: 命中 %d 条", len(chunks))
    return chunks
