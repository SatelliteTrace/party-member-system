import asyncio

import httpx

from app.services import deepseek


def test_key_pool_round_robin_and_failover():
    asyncio.run(_assert_key_pool_round_robin_and_failover())


def test_non_thinking_payload():
    asyncio.run(_assert_non_thinking_payload())


async def _assert_key_pool_round_robin_and_failover():
    isolated_pool = deepseek.DeepSeekKeyPool()
    credentials = [
        ("key-a", "https://api.example.com"),
        ("key-b", "https://api.example.com"),
    ]
    await isolated_pool.configure(credentials)
    first = await isolated_pool.candidates(None, None)
    second = await isolated_pool.candidates(None, None)
    assert first[0][0] == "key-a"
    assert second[0][0] == "key-b"

    calls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        authorization = request.headers["Authorization"]
        calls.append(authorization)
        if authorization == "Bearer key-a":
            return httpx.Response(429, text="rate limited")
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": "ok"}}]},
        )

    old_pool = deepseek.key_pool
    old_client = deepseek._client
    mock_client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    try:
        deepseek.key_pool = deepseek.DeepSeekKeyPool()
        deepseek._client = mock_client
        await deepseek.configure_key_pool(credentials)
        result = await deepseek.chat_completion(
            [{"role": "user", "content": "test"}], model="test-model"
        )
        assert result == "ok"
        assert calls == ["Bearer key-a", "Bearer key-b"]
        status = await deepseek.get_pool_status()
        failed = next(item for item in status["keys"] if item["failures"] == 1)
        assert failed["cooldown_seconds"] > 0
    finally:
        await mock_client.aclose()
        deepseek.key_pool = old_pool
        deepseek._client = old_client


async def _assert_non_thinking_payload():
    captured: dict = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured.update(__import__("json").loads(request.content))
        return httpx.Response(200, json={"choices": [{"message": {"content": "ok"}}]})

    old_pool = deepseek.key_pool
    old_client = deepseek._client
    mock_client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    try:
        deepseek.key_pool = deepseek.DeepSeekKeyPool()
        deepseek._client = mock_client
        await deepseek.configure_key_pool([("key-a", "https://api.example.com")])
        result = await deepseek.chat_completion(
            [{"role": "user", "content": "test"}],
            model="deepseek-flash",
            workload="review",
            thinking="disabled",
        )
        assert result == "ok"
        assert captured["model"] == "deepseek-flash"
        assert captured["thinking"] == {"type": "disabled"}
        assert captured["reasoning_effort"] == "none"
    finally:
        await mock_client.aclose()
        deepseek.key_pool = old_pool
        deepseek._client = old_client
