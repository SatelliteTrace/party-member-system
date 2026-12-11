"""API 密钥管理路由 —— 仅管理员可操作。

支持服务商：
  - deepseek  : DeepSeek 大模型
  - ima       : IMA 知识库
  - obsidian  : Obsidian 本地知识库（通常不需要 key）
  - web_search: 网页搜索
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..database import get_db
from ..deps import require_admin
from ..models import ApiKey, User
from ..schemas import ApiKeyCreate, ApiKeyOut, ApiKeyUpdate, GenericResp

router = APIRouter(prefix="/api/admin/keys", tags=["api-keys"])


async def _refresh_deepseek_pool(db: AsyncSession, provider: str) -> None:
    if provider == "deepseek":
        from .settings import get_active_deepseek_keys

        await get_active_deepseek_keys(db)


def _mask(key: str) -> str:
    """接口只返回掩码，避免密钥通过响应、日志或截图泄露。"""
    if not key or len(key) <= 8:
        return "****"
    return f"{key[:4]}...{key[-4:]}"


@router.get("", response_model=list[ApiKeyOut])
async def list_keys(
    provider: str | None = None,
    _: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """列出所有 API Key（管理员）。可按 provider 筛选。"""
    stmt = select(ApiKey).order_by(ApiKey.provider, ApiKey.id)
    if provider:
        stmt = stmt.where(ApiKey.provider == provider)
    result = await db.execute(stmt)
    keys = result.scalars().all()
    return [
        ApiKeyOut(
            id=k.id,
            provider=k.provider,
            key_name=k.key_name,
            api_key_masked=_mask(k.api_key),
            base_url=k.base_url,
            model=k.model,
            is_active=k.is_active,
            created_at=k.created_at,
            updated_at=k.updated_at,
        )
        for k in keys
    ]


@router.post("", response_model=ApiKeyOut, status_code=201)
async def create_key(
    body: ApiKeyCreate,
    _: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """新增一个 API Key（管理员）。"""
    key = ApiKey(
        provider=body.provider,
        key_name=body.key_name,
        api_key=body.api_key,
        base_url=body.base_url,
        model=body.model,
        is_active=body.is_active,
    )
    db.add(key)
    await db.flush()
    await db.refresh(key)
    await _refresh_deepseek_pool(db, key.provider)
    return ApiKeyOut(
        id=key.id,
        provider=key.provider,
        key_name=key.key_name,
        api_key_masked=_mask(key.api_key),
        base_url=key.base_url,
        model=key.model,
        is_active=key.is_active,
        created_at=key.created_at,
        updated_at=key.updated_at,
    )


@router.put("/{key_id}", response_model=ApiKeyOut)
async def update_key(
    key_id: int,
    body: ApiKeyUpdate,
    _: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """修改一个 API Key（管理员）。"""
    key = await db.get(ApiKey, key_id)
    if key is None:
        raise HTTPException(404, "API Key 不存在")

    if body.key_name is not None:
        key.key_name = body.key_name
    if body.api_key is not None:
        key.api_key = body.api_key
    if body.base_url is not None:
        key.base_url = body.base_url
    if body.model is not None:
        key.model = body.model
    if body.is_active is not None:
        key.is_active = body.is_active

    await db.flush()
    await db.refresh(key)
    await _refresh_deepseek_pool(db, key.provider)
    return ApiKeyOut(
        id=key.id,
        provider=key.provider,
        key_name=key.key_name,
        api_key_masked=_mask(key.api_key),
        base_url=key.base_url,
        model=key.model,
        is_active=key.is_active,
        created_at=key.created_at,
        updated_at=key.updated_at,
    )


@router.delete("/{key_id}", response_model=GenericResp)
async def delete_key(
    key_id: int,
    _: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """删除一个 API Key（管理员）。"""
    key = await db.get(ApiKey, key_id)
    if key is None:
        raise HTTPException(404, "API Key 不存在")
    provider = key.provider
    await db.delete(key)
    await db.flush()
    await _refresh_deepseek_pool(db, provider)
    return GenericResp(detail="已删除")


# ===== 供后端内部调用：从数据库读取激活的 API Key =====
async def get_active_key(
    db: AsyncSession, provider: str
) -> ApiKey | None:
    """获取指定 provider 的第一个激活的 API Key。

    供 deepseek.py / ima_kb.py 等服务调用，实现密钥集中管理。
    """
    stmt = (
        select(ApiKey)
        .where(ApiKey.provider == provider, ApiKey.is_active == True)  # noqa: E712
        .order_by(ApiKey.id)
        .limit(1)
    )
    result = await db.execute(stmt)
    return result.scalar_one_or_none()
