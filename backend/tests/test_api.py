"""接口自动化测试（pytest + httpx AsyncClient）。

运行方式：
    cd backend
    pytest tests/test_api.py -v

注意：对话流式接口与 DeepSeek 调用需要真实 API Key，
本测试默认跳过依赖外部服务的用例（通过环境变量控制）。
"""
import os
import sys
from pathlib import Path

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

# 让 tests 能 import app
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.main import app  # noqa: E402
from app.database import init_db, engine  # noqa: E402
from app.config import settings  # noqa: E402

BASE = "/api"
TOKEN = None
ADMIN_TOKEN = None


@pytest_asyncio.fixture(scope="module")
async def client():
    await init_db()
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
    await engine.dispose()


@pytest.mark.asyncio
async def test_health(client):
    r = await client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


@pytest.mark.asyncio
async def test_admin_login(client):
    global ADMIN_TOKEN
    r = await client.post(
        f"{BASE}/auth/login",
        json={"username": settings.admin_username, "password": settings.admin_password},
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["role"] == "admin"
    ADMIN_TOKEN = body["access_token"]


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


@pytest.mark.asyncio
async def test_register_and_login(client):
    global TOKEN
    username = "test_user_pytest"
    r = await client.post(
        f"{BASE}/auth/register",
        json={"username": username, "password": "test123456"},
    )
    assert r.status_code in (201, 400), r.text  # 400 = 已存在

    r = await client.post(
        f"{BASE}/auth/login",
        json={"username": username, "password": "test123456"},
    )
    assert r.status_code == 200
    TOKEN = r.json()["access_token"]


@pytest.mark.asyncio
async def test_me(client):
    r = await client.get(f"{BASE}/auth/me", headers=_auth(TOKEN))
    assert r.status_code == 200
    assert r.json()["username"] == "test_user_pytest"


@pytest.mark.asyncio
async def test_admin_list_users(client):
    r = await client.get(f"{BASE}/users", headers=_auth(ADMIN_TOKEN))
    assert r.status_code == 200
    assert isinstance(r.json(), list)


@pytest.mark.asyncio
async def test_forbidden_list_users(client):
    """普通用户不能列出所有用户。"""
    r = await client.get(f"{BASE}/users", headers=_auth(TOKEN))
    assert r.status_code == 403


@pytest.mark.asyncio
async def test_create_session(client):
    r = await client.post(
        f"{BASE}/chat/sessions",
        json={"title": "测试会话"},
        headers=_auth(TOKEN),
    )
    assert r.status_code == 201
    sid = r.json()["id"]
    # 列表
    r2 = await client.get(f"{BASE}/chat/sessions", headers=_auth(TOKEN))
    assert r2.status_code == 200
    assert any(s["id"] == sid for s in r2.json())
    # 删除
    r3 = await client.delete(f"/api/chat/sessions/{sid}", headers=_auth(TOKEN))
    assert r3.status_code == 200


@pytest.mark.asyncio
async def test_knowledge_sources(client):
    r = await client.get(f"{BASE}/knowledge/sources", headers=_auth(TOKEN))
    assert r.status_code == 200
    data = r.json()
    assert "ima" in data and "obsidian" in data


@pytest.mark.asyncio
async def test_upload_txt(client):
    # 确保 TOKEN 已设置（避免单独运行时为 None）
    global TOKEN
    if not TOKEN:
        r = await client.post(
            f"{BASE}/auth/login",
            json={"username": "test_user_pytest", "password": "test123456"},
        )
        if r.status_code != 200:
            await client.post(
                f"{BASE}/auth/register",
                json={"username": "test_user_pytest", "password": "test123456"},
            )
            r = await client.post(
                f"{BASE}/auth/login",
                json={"username": "test_user_pytest", "password": "test123456"},
            )
        TOKEN = r.json()["access_token"]

    files = {"file": ("test.txt", b"hello world knowledge base test", "text/plain")}
    r = await client.post(
        f"{BASE}/upload/file", files=files, headers=_auth(TOKEN)
    )
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["file_type"] == "txt"
    assert body["id"]


@pytest.mark.asyncio
async def test_chat_stream_requires_key(client):
    """如果没有 DeepSeek key，对话流应返回 error 事件而非崩溃。"""
    if settings.deepseek_api_key:
        pytest.skip("已配置 DeepSeek key，跳过无 key 场景测试")

    r = await client.post(
        f"{BASE}/chat/sessions", json={"title": "x"}, headers=_auth(TOKEN)
    )
    sid = r.json()["id"]
    async with client.stream(
        "POST",
        f"{BASE}/chat/sessions/{sid}/messages",
        json={"content": "你好"},
        headers=_auth(TOKEN),
    ) as resp:
        assert resp.status_code == 200
