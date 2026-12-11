"""DeepSeek 多密钥客户端：最少占用轮询、业务分流、故障切换与连接复用。"""
from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import time
from contextvars import ContextVar
from contextlib import asynccontextmanager
from dataclasses import dataclass
from typing import Any, AsyncGenerator, Literal

import httpx

from ..config import settings

logger = logging.getLogger(__name__)

Workload = Literal["interactive", "review"]
ThinkingMode = Literal["enabled", "disabled"]
Credential = tuple[str, str]
_usage_user_id: ContextVar[int | None] = ContextVar("deepseek_usage_user_id", default=None)


def set_usage_user(user_id: int | None) -> None:
    """绑定当前请求的登录用户；ContextVar确保并发请求之间互不串号。"""
    _usage_user_id.set(user_id)


class DeepSeekError(RuntimeError):
    pass


class DeepSeekHTTPError(DeepSeekError):
    def __init__(self, status_code: int, body: str):
        super().__init__(f"DeepSeek 返回 {status_code}: {body[:300]}")
        self.status_code = status_code


@dataclass
class _KeyState:
    in_flight: int = 0
    failures: int = 0
    cooldown_until: float = 0.0
    last_error: str = ""


class DeepSeekKeyPool:
    """单进程密钥池；生产环境当前固定一个Uvicorn worker。"""

    def __init__(self) -> None:
        self._credentials: list[Credential] = []
        self._states: dict[str, _KeyState] = {}
        self._per_key_limits: dict[str, asyncio.Semaphore] = {}
        self._lock = asyncio.Lock()
        self._cursor = 0

    @staticmethod
    def fingerprint(credential: Credential) -> str:
        api_key, base_url = credential
        raw = f"{base_url.rstrip('/')}|{api_key}".encode("utf-8")
        return hashlib.sha256(raw).hexdigest()[:12]

    async def configure(self, credentials: list[Credential]) -> None:
        """更新启用密钥快照；去重且不在日志中暴露明文。"""
        normalized: list[Credential] = []
        seen: set[str] = set()
        for api_key, base_url in credentials:
            key = api_key.strip()
            if not key:
                continue
            credential = (key, (base_url or settings.deepseek_base_url).rstrip("/"))
            fingerprint = self.fingerprint(credential)
            if fingerprint in seen:
                continue
            seen.add(fingerprint)
            normalized.append(credential)

        async with self._lock:
            self._credentials = normalized
            for credential in normalized:
                fingerprint = self.fingerprint(credential)
                self._states.setdefault(fingerprint, _KeyState())
                self._per_key_limits.setdefault(
                    fingerprint,
                    asyncio.Semaphore(max(1, settings.deepseek_per_key_concurrency)),
                )

    async def candidates(
        self, api_key: str | None, base_url: str | None
    ) -> list[Credential]:
        """按冷却状态、当前占用数和轮询游标生成本次尝试顺序。"""
        async with self._lock:
            credentials = list(self._credentials)
            if api_key:
                explicit = (
                    api_key,
                    (base_url or settings.deepseek_base_url).rstrip("/"),
                )
                fingerprints = {self.fingerprint(item) for item in credentials}
                if self.fingerprint(explicit) not in fingerprints:
                    credentials.insert(0, explicit)
            if not credentials and settings.deepseek_api_key:
                credentials = [
                    (
                        settings.deepseek_api_key,
                        settings.deepseek_base_url.rstrip("/"),
                    )
                ]
            if not credentials:
                return []

            for credential in credentials:
                fingerprint = self.fingerprint(credential)
                self._states.setdefault(fingerprint, _KeyState())
                self._per_key_limits.setdefault(
                    fingerprint,
                    asyncio.Semaphore(max(1, settings.deepseek_per_key_concurrency)),
                )

            offset = self._cursor % len(credentials)
            self._cursor += 1
            rotated = credentials[offset:] + credentials[:offset]
            now = time.monotonic()
            return sorted(
                rotated,
                key=lambda item: (
                    self._states[self.fingerprint(item)].cooldown_until > now,
                    self._states[self.fingerprint(item)].in_flight,
                ),
            )

    @asynccontextmanager
    async def lease(self, credential: Credential):
        fingerprint = self.fingerprint(credential)
        semaphore = self._per_key_limits[fingerprint]
        await semaphore.acquire()
        async with self._lock:
            self._states[fingerprint].in_flight += 1
        try:
            yield fingerprint
        finally:
            async with self._lock:
                self._states[fingerprint].in_flight -= 1
            semaphore.release()

    async def mark_success(self, fingerprint: str) -> None:
        async with self._lock:
            state = self._states[fingerprint]
            state.failures = 0
            state.cooldown_until = 0.0
            state.last_error = ""

    async def mark_failure(
        self, fingerprint: str, error: Exception, *, long_cooldown: bool = False
    ) -> None:
        cooldown = (
            settings.deepseek_key_auth_cooldown_seconds
            if long_cooldown
            else settings.deepseek_key_cooldown_seconds
        )
        async with self._lock:
            state = self._states[fingerprint]
            state.failures += 1
            state.cooldown_until = time.monotonic() + max(1, cooldown)
            state.last_error = type(error).__name__
        logger.warning(
            "DeepSeek key=%s 暂时冷却 %ss: %s",
            fingerprint,
            cooldown,
            type(error).__name__,
        )

    async def snapshot(self) -> dict[str, Any]:
        async with self._lock:
            now = time.monotonic()
            items = []
            for credential in self._credentials:
                fingerprint = self.fingerprint(credential)
                state = self._states[fingerprint]
                items.append(
                    {
                        "fingerprint": fingerprint,
                        "in_flight": state.in_flight,
                        "failures": state.failures,
                        "cooldown_seconds": max(0, round(state.cooldown_until - now)),
                        "last_error": state.last_error,
                    }
                )
            return {
                "configured_keys": len(self._credentials),
                "keys": items,
                "limits": {
                    "total": settings.deepseek_max_concurrency,
                    "interactive": settings.deepseek_interactive_concurrency,
                    "review": settings.deepseek_review_concurrency,
                    "per_key": settings.deepseek_per_key_concurrency,
                },
            }


key_pool = DeepSeekKeyPool()
_client: httpx.AsyncClient | None = None
_total_semaphore = asyncio.Semaphore(max(1, settings.deepseek_max_concurrency))
_interactive_semaphore = asyncio.Semaphore(max(1, settings.deepseek_interactive_concurrency))
_review_semaphore = asyncio.Semaphore(max(1, settings.deepseek_review_concurrency))


async def configure_key_pool(credentials: list[Credential]) -> None:
    await key_pool.configure(credentials)


async def get_pool_status() -> dict[str, Any]:
    return await key_pool.snapshot()


def _get_client() -> httpx.AsyncClient:
    global _client
    if _client is None or _client.is_closed:
        limits = httpx.Limits(
            max_connections=max(1, settings.http_max_connections),
            max_keepalive_connections=max(1, settings.http_max_connections // 2),
        )
        _client = httpx.AsyncClient(timeout=180, limits=limits)
    return _client


async def close_client() -> None:
    global _client
    if _client is not None and not _client.is_closed:
        await _client.aclose()
    _client = None


async def _save_usage(
    *, workload: Workload, feature: str, model: str, fingerprint: str, request_id: str,
    usage: dict[str, Any] | None, started_at: float,
) -> None:
    """把官方响应中的 usage 落库；计量失败不影响主业务。"""
    if not usage:
        return
    try:
        from ..database import AsyncSessionLocal
        from ..models import DeepSeekUsageRecord

        record = DeepSeekUsageRecord(
            user_id=_usage_user_id.get(),
            workload=workload,
            feature=feature or "其他模型调用",
            model=model,
            key_fingerprint=fingerprint,
            request_id=request_id or "",
            prompt_tokens=int(usage.get("prompt_tokens") or 0),
            completion_tokens=int(usage.get("completion_tokens") or 0),
            total_tokens=int(usage.get("total_tokens") or 0),
            prompt_cache_hit_tokens=int(usage.get("prompt_cache_hit_tokens") or 0),
            prompt_cache_miss_tokens=int(usage.get("prompt_cache_miss_tokens") or 0),
            duration_ms=max(0, round((time.perf_counter() - started_at) * 1000)),
        )
        async with AsyncSessionLocal() as db:
            db.add(record)
            await db.commit()
    except Exception:
        logger.exception("DeepSeek 用量台账写入失败")


@asynccontextmanager
async def _workload_slot(workload: Workload):
    lane = _review_semaphore if workload == "review" else _interactive_semaphore
    acquired_lane = False
    acquired_total = False
    try:
        await asyncio.wait_for(
            lane.acquire(), timeout=max(1, settings.deepseek_queue_timeout_seconds)
        )
        acquired_lane = True
        await asyncio.wait_for(
            _total_semaphore.acquire(),
            timeout=max(1, settings.deepseek_queue_timeout_seconds),
        )
        acquired_total = True
        yield
    except TimeoutError as exc:
        raise DeepSeekError(f"DeepSeek {workload} 请求排队超时，请稍后重试") from exc
    finally:
        if acquired_total:
            _total_semaphore.release()
        if acquired_lane:
            lane.release()


def _headers(api_key: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}


def _should_failover(exc: Exception) -> tuple[bool, bool]:
    """返回 (是否尝试下一密钥, 是否长时间冷却)。"""
    if isinstance(exc, DeepSeekHTTPError):
        if exc.status_code in {401, 402, 403}:
            return True, True
        return exc.status_code in {408, 409, 429, 500, 502, 503, 504}, False
    if isinstance(exc, (httpx.TimeoutException, httpx.TransportError)):
        return True, False
    return False, False


async def chat_completion_message(
    messages: list[dict[str, Any]],
    *,
    model: str,
    temperature: float = 0.3,
    max_tokens: int = 2048,
    api_key: str | None = None,
    base_url: str | None = None,
    workload: Workload = "interactive",
    feature: str = "智能问答",
    tools: list[dict[str, Any]] | None = None,
    tool_choice: str | None = None,
    thinking: ThinkingMode | None = None,
) -> dict[str, Any]:
    """返回完整 message；失败时在启用密钥间自动切换。"""
    candidates = await key_pool.candidates(api_key, base_url)
    if not candidates:
        raise DeepSeekError("未配置 DeepSeek API Key")
    payload: dict[str, Any] = {
        "model": model,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
        "stream": False,
    }
    if tools is not None:
        payload["tools"] = tools
        payload["tool_choice"] = tool_choice or "auto"
    if thinking is not None:
        payload["thinking"] = {"type": thinking}
        payload["reasoning_effort"] = "none" if thinking == "disabled" else "high"

    last_error: Exception | None = None
    async with _workload_slot(workload):
        for credential in candidates:
            api_key_value, api_base = credential
            async with key_pool.lease(credential) as fingerprint:
                started_at = time.perf_counter()
                try:
                    logger.info(
                        "DS_REQUEST_START feature=%s workload=%s model=%s key=%s stream=false",
                        feature, workload, model, fingerprint,
                    )
                    response = await _get_client().post(
                        f"{api_base.rstrip('/')}/v1/chat/completions",
                        headers=_headers(api_key_value),
                        json=payload,
                        timeout=180,
                    )
                    if response.status_code != 200:
                        raise DeepSeekHTTPError(response.status_code, response.text)
                    data = response.json()
                    if data["choices"][0].get("finish_reason") == "length":
                        raise DeepSeekError("模型输出达到长度上限，内容不完整，请拆分材料后重试")
                    message = data["choices"][0]["message"]
                    await _save_usage(
                        workload=workload, feature=feature, model=model, fingerprint=fingerprint,
                        request_id=str(data.get("id") or ""), usage=data.get("usage"),
                        started_at=started_at,
                    )
                    usage = data.get("usage") or {}
                    logger.info(
                        "DS_REQUEST_DONE feature=%s model=%s key=%s request_id=%s "
                        "prompt_tokens=%s completion_tokens=%s total_tokens=%s duration_ms=%s",
                        feature, model, fingerprint, str(data.get("id") or ""),
                        int(usage.get("prompt_tokens") or 0),
                        int(usage.get("completion_tokens") or 0),
                        int(usage.get("total_tokens") or 0),
                        max(0, round((time.perf_counter() - started_at) * 1000)),
                    )
                    await key_pool.mark_success(fingerprint)
                    return message
                except Exception as exc:
                    last_error = exc
                    failover, long_cooldown = _should_failover(exc)
                    if not failover:
                        raise
                    await key_pool.mark_failure(fingerprint, exc, long_cooldown=long_cooldown)

    if last_error:
        raise DeepSeekError(f"全部 DeepSeek 密钥调用失败: {last_error}") from last_error
    raise DeepSeekError("没有可用的 DeepSeek 密钥")


async def chat_completion(
    messages: list[dict],
    *,
    model: str = "deepseek-v4-flash",
    temperature: float = 0.3,
    max_tokens: int = 2048,
    api_key: str | None = None,
    base_url: str | None = None,
    workload: Workload = "interactive",
    feature: str = "智能问答",
    thinking: ThinkingMode | None = None,
) -> str:
    message = await chat_completion_message(
        messages,
        model=model,
        temperature=temperature,
        max_tokens=max_tokens,
        api_key=api_key,
        base_url=base_url,
        workload=workload,
        feature=feature,
        thinking=thinking,
    )
    return message.get("content") or ""


async def chat_stream(
    messages: list[dict],
    *,
    model: str = "deepseek-v4-flash",
    temperature: float = 0.3,
    max_tokens: int = 4096,
    api_key: str | None = None,
    base_url: str | None = None,
    workload: Workload = "interactive",
    feature: str = "知识库问答",
) -> AsyncGenerator[dict, None]:
    """流式调用；仅在尚未输出任何片段时自动切换失败密钥。"""
    candidates = await key_pool.candidates(api_key, base_url)
    if not candidates:
        raise DeepSeekError("未配置 DeepSeek API Key")
    payload = {
        "model": model,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
        "stream": True,
        "stream_options": {"include_usage": True},
    }
    last_error: Exception | None = None
    emitted = False
    async with _workload_slot(workload):
        for credential in candidates:
            api_key_value, api_base = credential
            async with key_pool.lease(credential) as fingerprint:
                started_at = time.perf_counter()
                final_usage: dict[str, Any] | None = None
                request_id = ""
                try:
                    logger.info(
                        "DS_REQUEST_START feature=%s workload=%s model=%s key=%s stream=true",
                        feature, workload, model, fingerprint,
                    )
                    async with _get_client().stream(
                        "POST",
                        f"{api_base.rstrip('/')}/v1/chat/completions",
                        headers=_headers(api_key_value),
                        json=payload,
                        timeout=180,
                    ) as response:
                        if response.status_code != 200:
                            body = await response.aread()
                            raise DeepSeekHTTPError(
                                response.status_code, body.decode("utf-8", "ignore")
                            )
                        async for line in response.aiter_lines():
                            if not line or not line.startswith("data:"):
                                continue
                            chunk = line[5:].strip()
                            if chunk == "[DONE]":
                                break
                            try:
                                obj = json.loads(chunk)
                            except json.JSONDecodeError:
                                continue
                            request_id = str(obj.get("id") or request_id)
                            if obj.get("usage"):
                                final_usage = obj["usage"]
                            delta = obj.get("choices", [{}])[0].get("delta", {})
                            reasoning_piece = delta.get("reasoning_content")
                            if reasoning_piece:
                                emitted = True
                                yield {"type": "reasoning", "content": reasoning_piece}
                            content_piece = delta.get("content")
                            if content_piece:
                                emitted = True
                                yield {"type": "content", "content": content_piece}
                    await _save_usage(
                        workload=workload, feature=feature, model=model, fingerprint=fingerprint,
                        request_id=request_id, usage=final_usage, started_at=started_at,
                    )
                    usage = final_usage or {}
                    logger.info(
                        "DS_REQUEST_DONE feature=%s model=%s key=%s request_id=%s "
                        "prompt_tokens=%s completion_tokens=%s total_tokens=%s duration_ms=%s",
                        feature, model, fingerprint, request_id,
                        int(usage.get("prompt_tokens") or 0),
                        int(usage.get("completion_tokens") or 0),
                        int(usage.get("total_tokens") or 0),
                        max(0, round((time.perf_counter() - started_at) * 1000)),
                    )
                    await key_pool.mark_success(fingerprint)
                    return
                except Exception as exc:
                    last_error = exc
                    failover, long_cooldown = _should_failover(exc)
                    if emitted or not failover:
                        raise
                    await key_pool.mark_failure(fingerprint, exc, long_cooldown=long_cooldown)

    if last_error:
        raise DeepSeekError(f"全部 DeepSeek 密钥调用失败: {last_error}") from last_error
    raise DeepSeekError("没有可用的 DeepSeek 密钥")
