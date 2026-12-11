"""进程内 Obsidian 索引后台任务管理。生产多实例时可替换为 Celery/RQ。"""
from __future__ import annotations

import threading
from datetime import datetime, timezone
from typing import Any

from ..config import settings
from . import obsidian_index


class IndexJobManager:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._thread: threading.Thread | None = None
        self._cancel = threading.Event()
        self._state: dict[str, Any] = {
            "status": "idle", "processed": 0, "total": 0, "percent": 0.0,
        }

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            return {**self._state, "index": obsidian_index.stats(settings.obsidian_index_path)}

    def start(self) -> dict[str, Any]:
        with self._lock:
            if self._thread and self._thread.is_alive():
                return {**self._state, "accepted": False}
            self._cancel = threading.Event()
            self._state = {
                "status": "running", "processed": 0, "total": 0, "percent": 0.0,
                "started_at": datetime.now(timezone.utc).isoformat(),
            }
            self._thread = threading.Thread(target=self._run, name="obsidian-index", daemon=True)
            self._thread.start()
            return {**self._state, "accepted": True}

    def cancel(self) -> dict[str, Any]:
        self._cancel.set()
        with self._lock:
            if self._state.get("status") == "running":
                self._state["status"] = "cancelling"
            return dict(self._state)

    def _progress(self, processed: int, total: int) -> None:
        with self._lock:
            self._state.update({
                "processed": processed,
                "total": total,
                "percent": round(processed * 100 / total, 2) if total else 0.0,
            })

    def _run(self) -> None:
        try:
            result = obsidian_index.build_incremental(
                settings.obsidian_vault_path,
                settings.obsidian_index_path,
                settings.obsidian_include_dirs_list,
                progress=self._progress,
                cancel_event=self._cancel,
            )
            with self._lock:
                self._state.update({
                    "status": "cancelled" if result.get("cancelled") else "completed",
                    "result": result,
                    "finished_at": datetime.now(timezone.utc).isoformat(),
                })
        except Exception as exc:
            with self._lock:
                self._state.update({
                    "status": "failed",
                    "error": f"{type(exc).__name__}: {exc}",
                    "finished_at": datetime.now(timezone.utc).isoformat(),
                })


index_jobs = IndexJobManager()
