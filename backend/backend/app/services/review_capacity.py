"""思想汇报审核的进程内并发门控。

审核包含文件解析、检索和多次大模型调用，不能像普通查询一样无限并发。
该门控让少量任务执行、其余任务有界排队，并向前端暴露可观测状态。
"""
from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager

from ..config import settings


class ReviewCapacityError(RuntimeError):
    """审核队列已满或排队超时。"""


class ReviewCapacity:
    def __init__(self, concurrency: int, queue_size: int, timeout_seconds: int):
        self.concurrency = max(1, concurrency)
        self.queue_size = max(0, queue_size)
        self.timeout_seconds = max(1, timeout_seconds)
        self._semaphore = asyncio.Semaphore(self.concurrency)
        self._state_lock = asyncio.Lock()
        self._active = 0
        self._waiting = 0

    @asynccontextmanager
    async def slot(self):
        async with self._state_lock:
            if self._waiting >= self.queue_size and self._active >= self.concurrency:
                raise ReviewCapacityError("当前审核任务较多，排队队列已满，请稍后重试")
            self._waiting += 1

        acquired = False
        counted_active = False
        counted_waiting = True
        try:
            try:
                await asyncio.wait_for(
                    self._semaphore.acquire(), timeout=self.timeout_seconds
                )
                acquired = True
            except TimeoutError as exc:
                raise ReviewCapacityError("审核排队超时，请稍后重试") from exc

            async with self._state_lock:
                self._waiting -= 1
                counted_waiting = False
                self._active += 1
                counted_active = True
            yield
        finally:
            async with self._state_lock:
                if counted_active:
                    self._active -= 1
                elif counted_waiting:
                    self._waiting = max(0, self._waiting - 1)
            if acquired:
                self._semaphore.release()

    async def snapshot(self) -> dict[str, int]:
        async with self._state_lock:
            return {
                "active": self._active,
                "waiting": self._waiting,
                "concurrency_limit": self.concurrency,
                "queue_limit": self.queue_size,
            }


review_capacity = ReviewCapacity(
    concurrency=settings.review_concurrency,
    queue_size=settings.review_queue_size,
    timeout_seconds=settings.review_queue_timeout_seconds,
)
