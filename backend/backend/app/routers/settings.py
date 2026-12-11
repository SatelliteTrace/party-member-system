"""系统设置路由：全局 API Key 管理（DeepSeek + IMA）。

所有配置存储在 api_keys 表，是全局公用的，不与用户绑定。
- DeepSeek：支持多条 key 记录
- IMA：只有一条记录（client_id + api_key + kb_id 存在 extra JSON 字段）
"""
from __future__ import annotations

import asyncio

import json

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..config import settings
from ..database import get_db
from ..deps import get_current_user, require_admin
from ..models import ApiKey, KnowledgeSourceSetting, User
from ..services import obsidian_kb

router = APIRouter(prefix="/api/settings", tags=["系统设置"])

AVAILABLE_MODELS = [
    {"id": "deepseek-v4-flash", "name": "快速思考", "desc": "新一代快速思考模型，兼顾速度与推理，适合日常党建问答", "icon": "zap"},
    {"id": "deepseek-v4-pro", "name": "深度思考", "desc": "新一代深度思考模型，强推理能力，适合复杂问题与思想汇报审核", "icon": "brain"},
]


class DeepSeekKeySave(BaseModel):
    api_key: str
    base_url: str = "https://api.deepseek.com"
    key_name: str = "default"


class DeepSeekKeyActiveUpdate(BaseModel):
    is_active: bool


class ImaConfigSave(BaseModel):
    client_id: str
    api_key: str
    kb_id: str = ""


class SettingsOut(BaseModel):
    deepseek_keys: list[dict]
    ima: dict | None
    obsidian: dict | None
    knowledge_sources: dict
    models: list[dict]


def _mask(key: str) -> str:
    if not key or len(key) <= 8:
        return "****"
    return f"{key[:4]}...{key[-4:]}"


@router.get("", response_model=SettingsOut)
async def get_settings(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """返回所有全局配置：DeepSeek keys 列表 + IMA 配置 + 可用模型。"""
    # 只有管理员能看到密钥元数据，任何接口都不返回密钥明文。
    deepseek_keys = []
    if user.role == "admin":
        ds_result = await db.execute(
            select(ApiKey).where(ApiKey.provider == "deepseek").order_by(ApiKey.id)
        )
        deepseek_keys = [
            {
                "id": k.id,
                "key_name": k.key_name,
                "api_key_display": _mask(k.api_key),
                "base_url": k.base_url,
                "is_active": k.is_active,
                "created_at": k.created_at.isoformat() if k.created_at else "",
            }
            for k in ds_result.scalars().all()
        ]

    # IMA 配置（取第一条）
    ima_result = await db.execute(
        select(ApiKey).where(ApiKey.provider == "ima").order_by(ApiKey.id).limit(1)
    )
    ima_row = ima_result.scalar_one_or_none()
    ima_config = None
    if ima_row and user.role == "admin":
        extra = ima_row.extra or {}
        ima_config = {
            "id": ima_row.id,
            "client_id": extra.get("client_id", ""),
            "api_key_display": _mask(ima_row.api_key),
            "kb_id": extra.get("kb_id", ""),
            "configured": True,
        }

    # 知识库来源开关
    ks_result = await db.execute(select(KnowledgeSourceSetting))
    ks_map = {ks.source: ks.is_enabled for ks in ks_result.scalars().all()}
    knowledge_sources = {
        "ima_enabled": ks_map.get("ima", True),  # 默认开启
        "obsidian_enabled": ks_map.get("obsidian", True),  # 默认开启
    }

    return SettingsOut(
        deepseek_keys=deepseek_keys,
        ima=ima_config,
        obsidian={
            "configured": obsidian_kb.is_configured(),
            "vault_path": settings.obsidian_vault_path if user.role == "admin" else "",
            "note_count": len(obsidian_kb._load_vault()) if obsidian_kb.is_configured() else 0,
        },
        knowledge_sources=knowledge_sources,
        models=AVAILABLE_MODELS,
    )


# ===== Obsidian =====

class ObsidianConfigSave(BaseModel):
    vault_path: str


@router.put("/obsidian-config")
async def update_obsidian_config(
    body: ObsidianConfigSave,
    _: User = Depends(require_admin),
):
    """更新 Obsidian 知识库路径（运行时更新，不改 .env 文件）。"""
    from ..config import settings as app_settings
    app_settings.obsidian_vault_path = body.vault_path.strip()
    # 强制重新加载
    from ..services.obsidian_jobs import index_jobs
    job = index_jobs.start() if obsidian_kb.is_configured() else None
    from ..services import obsidian_index
    index_status = obsidian_index.stats(app_settings.obsidian_index_path)
    note_count = int(index_status.get("files", 0))
    return {
        "configured": obsidian_kb.is_configured(),
        "vault_path": app_settings.obsidian_vault_path,
        "note_count": note_count,
        "index_job": job,
    }


@router.post("/obsidian-reload")
async def reload_obsidian(
    _: User = Depends(require_admin),
):
    """强制重新加载 Obsidian 知识库。"""
    from ..services.obsidian_jobs import index_jobs
    job = index_jobs.start() if obsidian_kb.is_configured() else None
    from ..services import obsidian_index
    note_count = int(obsidian_index.stats(settings.obsidian_index_path).get("files", 0))
    return {
        "configured": obsidian_kb.is_configured(),
        "note_count": note_count,
        "index_job": job,
    }


# ===== 知识库来源开关 =====

class KnowledgeSourceToggle(BaseModel):
    source: str  # ima / obsidian
    is_enabled: bool


@router.put("/knowledge-source-toggle")
async def toggle_knowledge_source(
    body: KnowledgeSourceToggle,
    _: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """切换知识库来源的启用/禁用状态。"""
    if body.source not in ("ima", "obsidian"):
        raise HTTPException(400, f"不支持的知识库来源: {body.source}")

    result = await db.execute(
        select(KnowledgeSourceSetting).where(KnowledgeSourceSetting.source == body.source)
    )
    ks = result.scalar_one_or_none()
    if ks:
        ks.is_enabled = body.is_enabled
    else:
        ks = KnowledgeSourceSetting(source=body.source, is_enabled=body.is_enabled)
        db.add(ks)
    await db.commit()

    return {"source": body.source, "is_enabled": body.is_enabled}


@router.get("/knowledge-source-status")
async def knowledge_source_status(
    _: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """返回各知识库来源的启用状态及可用性。"""
    ks_result = await db.execute(select(KnowledgeSourceSetting))
    ks_map = {ks.source: ks.is_enabled for ks in ks_result.scalars().all()}

    ima_enabled = ks_map.get("ima", True)
    obsidian_enabled = ks_map.get("obsidian", True)

    # 检查实际是否可用（配置了且路径有效）
    ima_cfg = await get_ima_config(db)
    ima_available = ima_cfg is not None and ima_enabled
    obsidian_available = obsidian_kb.is_configured() and obsidian_enabled

    return {
        "ima": {"enabled": ima_enabled, "available": ima_available},
        "obsidian": {"enabled": obsidian_enabled, "available": obsidian_available},
        "any_available": ima_available or obsidian_available,
    }


# ===== DeepSeek =====

@router.post("/deepseek-key")
async def add_deepseek_key(
    body: DeepSeekKeySave,
    _: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """新增一条 DeepSeek API Key。支持多条。"""
    if not body.api_key.strip():
        raise HTTPException(400, "API Key 不能为空")
    new_key = ApiKey(
        provider="deepseek",
        key_name=body.key_name or "default",
        api_key=body.api_key.strip(),
        base_url=body.base_url,
        model="deepseek-flash",
        is_active=True,
    )
    db.add(new_key)
    await db.commit()
    await db.refresh(new_key)
    await get_active_deepseek_keys(db)
    return {"detail": "DeepSeek API Key 已添加", "id": new_key.id}


@router.put("/deepseek-key/{key_id}")
async def update_deepseek_key(
    key_id: int,
    body: DeepSeekKeySave,
    _: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """修改一条 DeepSeek API Key。"""
    key = await db.get(ApiKey, key_id)
    if not key or key.provider != "deepseek":
        raise HTTPException(404, "Key 不存在")
    key.api_key = body.api_key.strip()
    key.base_url = body.base_url
    key.key_name = body.key_name or key.key_name
    await db.commit()
    await get_active_deepseek_keys(db)
    return {"detail": "已更新"}


@router.patch("/deepseek-key/{key_id}/active")
async def set_deepseek_key_active(
    key_id: int,
    body: DeepSeekKeyActiveUpdate,
    _: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """启用或停用一条密钥，并立即刷新运行时密钥池。"""
    key = await db.get(ApiKey, key_id)
    if not key or key.provider != "deepseek":
        raise HTTPException(404, "Key 不存在")
    key.is_active = body.is_active
    await db.commit()
    await get_active_deepseek_keys(db)
    return {"detail": "已启用" if body.is_active else "已停用"}


@router.delete("/deepseek-key/{key_id}")
async def delete_deepseek_key(
    key_id: int,
    _: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """删除一条 DeepSeek API Key。"""
    key = await db.get(ApiKey, key_id)
    if not key or key.provider != "deepseek":
        raise HTTPException(404, "Key 不存在")
    await db.delete(key)
    await db.commit()
    await get_active_deepseek_keys(db)
    return {"detail": "已删除"}


@router.get("/deepseek-pool-status")
async def deepseek_pool_status(_: User = Depends(require_admin)):
    """返回脱敏后的密钥池占用、冷却与业务分流配置。"""
    from ..services.deepseek import get_pool_status

    return await get_pool_status()


# ===== IMA =====

@router.put("/ima-config")
async def save_ima_config(
    body: ImaConfigSave,
    _: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """保存 IMA 配置（全局唯一，upsert）。存在则更新，不存在则新增。"""
    body.client_id = body.client_id.strip()
    body.api_key = body.api_key.strip()
    body.kb_id = body.kb_id.strip()
    if not body.client_id or not body.api_key:
        raise HTTPException(400, "IMA Client ID 和 API Key 不能为空")
    result = await db.execute(
        select(ApiKey).where(ApiKey.provider == "ima").order_by(ApiKey.id).limit(1)
    )
    row = result.scalar_one_or_none()

    extra = {"client_id": body.client_id, "kb_id": body.kb_id}

    if row:
        row.api_key = body.api_key
        row.extra = extra
        row.base_url = "https://ima.qq.com"
    else:
        new_row = ApiKey(
            provider="ima",
            key_name="ima_config",
            api_key=body.api_key,
            base_url="https://ima.qq.com",
            model="",
            is_active=True,
            extra=extra,
        )
        db.add(new_row)

    await db.commit()

    # 同步到运行时 settings（让 ima_kb 立即生效，无需重启）
    settings.ima_client_id = body.client_id
    settings.ima_api_key = body.api_key
    settings.ima_kb_id = body.kb_id

    return {"detail": "IMA 配置已保存", "configured": True}


# ===== 供后端内部调用：从 api_keys 表读取激活的凭证 =====

async def get_active_deepseek_keys(db: AsyncSession) -> list[tuple[str, str]]:
    """返回全部启用凭证，并同步到进程内轮询池。"""
    result = await db.execute(
        select(ApiKey)
        .where(ApiKey.provider == "deepseek", ApiKey.is_active == True)  # noqa: E712
        .order_by(ApiKey.id)
    )
    credentials = [
        (row.api_key, row.base_url or settings.deepseek_base_url)
        for row in result.scalars().all()
        if row.api_key
    ]
    if not credentials and settings.deepseek_api_key:
        credentials = [(settings.deepseek_api_key, settings.deepseek_base_url)]

    from ..services.deepseek import configure_key_pool

    await configure_key_pool(credentials)
    return credentials


async def get_active_deepseek_key(db: AsyncSession) -> tuple[str, str] | None:
    """兼容旧调用；密钥池会使用全部启用密钥，而非只使用此首条。"""
    credentials = await get_active_deepseek_keys(db)
    return credentials[0] if credentials else None


async def get_ima_config(db: AsyncSession) -> dict | None:
    """返回 {"client_id":..., "api_key":..., "kb_id":...}，没有则 None。"""
    result = await db.execute(
        select(ApiKey).where(ApiKey.provider == "ima").order_by(ApiKey.id).limit(1)
    )
    row = result.scalar_one_or_none()
    if row and row.api_key:
        extra = row.extra or {}
        return {
            "client_id": extra.get("client_id", ""),
            "api_key": row.api_key,
            "kb_id": extra.get("kb_id", ""),
        }
    # fallback to .env
    if settings.ima_client_id and settings.ima_api_key:
        return {
            "client_id": settings.ima_client_id,
            "api_key": settings.ima_api_key,
            "kb_id": settings.ima_kb_id,
        }
    return None
