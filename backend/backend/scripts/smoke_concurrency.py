"""不调用大模型的轻量并发冒烟测试。

示例：
  python scripts/smoke_concurrency.py --base-url https://your-domain --requests 100 --concurrency 20
"""
from __future__ import annotations

import argparse
import asyncio
import math
import time

import httpx


def percentile(values: list[float], fraction: float) -> float:
    ordered = sorted(values)
    if not ordered:
        return 0.0
    index = min(len(ordered) - 1, math.ceil(len(ordered) * fraction) - 1)
    return ordered[index]


async def run(base_url: str, path: str, requests: int, concurrency: int) -> int:
    semaphore = asyncio.Semaphore(max(1, concurrency))
    timings: list[float] = []
    statuses: dict[int | str, int] = {}

    async with httpx.AsyncClient(base_url=base_url, timeout=30) as client:
        async def one() -> None:
            async with semaphore:
                started = time.perf_counter()
                try:
                    response = await client.get(path)
                    key: int | str = response.status_code
                    if response.status_code == 200 and path == "/health":
                        try:
                            if response.json().get("status") != "ok":
                                key = "invalid_health_body"
                        except (ValueError, AttributeError):
                            key = "invalid_health_body"
                except Exception as exc:
                    key = type(exc).__name__
                timings.append((time.perf_counter() - started) * 1000)
                statuses[key] = statuses.get(key, 0) + 1

        wall_started = time.perf_counter()
        await asyncio.gather(*(one() for _ in range(requests)))
        wall_seconds = time.perf_counter() - wall_started

    errors = sum(count for status, count in statuses.items() if status != 200)
    print(f"目标: {base_url.rstrip('/')}{path}")
    print(f"请求: {requests}, 并发: {concurrency}, 状态: {statuses}")
    print(
        f"总耗时: {wall_seconds:.2f}s, 吞吐: {requests / max(wall_seconds, 0.001):.2f} req/s, "
        f"P50: {percentile(timings, 0.50):.1f}ms, P95: {percentile(timings, 0.95):.1f}ms"
    )
    return 1 if errors else 0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", required=True)
    parser.add_argument("--path", default="/health")
    parser.add_argument("--requests", type=int, default=100)
    parser.add_argument("--concurrency", type=int, default=20)
    args = parser.parse_args()
    return asyncio.run(
        run(args.base_url, args.path, args.requests, args.concurrency)
    )


if __name__ == "__main__":
    raise SystemExit(main())
