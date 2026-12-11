"""知识库路由：检索测试、来源状态、Obsidian 重载、IMA 知识库管理。

IMA 凭证从 api_keys 表读取（全局公用），不再依赖 .env。
"""
from __future__ import annotations

import logging
import asyncio

from fastapi import APIRouter, Depends, HTTPException, Query

logger = logging.getLogger(__name__)
from sqlalchemy.ext.asyncio import AsyncSession

from ..config import settings
from ..database import get_db
from ..deps import get_current_user
from ..models import User
from ..routers.settings import get_ima_config
from ..schemas import KnowledgeChunk, KnowledgeSearchResult
from ..services import ima_kb, obsidian_kb, obsidian_index
from ..services.obsidian_jobs import index_jobs

router = APIRouter(prefix="/api/knowledge", tags=["知识库"])


@router.get("/sources")
async def knowledge_sources(
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """返回各知识来源的配置状态。"""
    ima_cfg = await get_ima_config(db)
    ima_configured = ima_cfg is not None
    return {
        "ima": {
            "configured": ima_configured,
            "kb_id": (ima_cfg or {}).get("kb_id", ""),
        },
        "obsidian": {
            "configured": obsidian_kb.is_configured(),
            "vault_path": settings.obsidian_vault_path or "",
            "index": obsidian_index.stats(settings.obsidian_index_path),
        },
        "web_search": {
            "domains": settings.web_search_domains_list,
        },
    }


@router.get("/search", response_model=KnowledgeSearchResult)
async def search_knowledge(
    q: str = Query(..., min_length=1, description="检索关键词"),
    top_k: int = Query(5, ge=1, le=20),
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """检索 IMA + Obsidian 知识库（不含网页）。"""
    chunks: list[KnowledgeChunk] = []

    ima_cfg = await get_ima_config(db)
    if ima_cfg:
        for c in await ima_kb.search(
            q, top_k=top_k,
            client_id=ima_cfg["client_id"],
            api_key=ima_cfg["api_key"],
            kb_id=ima_cfg.get("kb_id") or None,
        ):
            chunks.append(KnowledgeChunk(source=c.source.value, title=c.title, content=c.content, url=c.url))

    if obsidian_kb.is_configured():
        found = await asyncio.to_thread(obsidian_kb.search, q, top_k=top_k)
        for c in found:
            chunks.append(KnowledgeChunk(source=c.source.value, title=c.title, content=c.content, url=c.url))

    return KnowledgeSearchResult(query=q, chunks=chunks)


@router.post("/obsidian/reload")
async def reload_obsidian(_user: User = Depends(get_current_user)):
    """兼容旧接口：启动后台增量索引。"""
    return {
        "detail": "Obsidian 增量索引任务已启动",
        "job": index_jobs.start(),
    }


@router.get("/obsidian/index-status")
async def obsidian_index_status(_user: User = Depends(get_current_user)):
    return index_jobs.snapshot()


@router.post("/obsidian/index-build", status_code=202)
async def start_obsidian_index(_user: User = Depends(get_current_user)):
    if not obsidian_kb.is_configured():
        raise HTTPException(400, "Obsidian Vault 路径未配置或不存在")
    return index_jobs.start()


@router.post("/obsidian/index-cancel")
async def cancel_obsidian_index(_user: User = Depends(get_current_user)):
    return index_jobs.cancel()


# ===== IMA 知识库浏览/测试（凭证从 api_keys 表读） =====

@router.get("/ima/bases")
async def list_ima_knowledge_bases(
    query: str = Query("", description="按名称搜索，空字符串返回全部"),
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """列出当前 IMA 凭证下的所有知识库。"""
    ima_cfg = await get_ima_config(db)
    if not ima_cfg:
        raise HTTPException(400, "IMA 未配置凭证，请先在设置中保存 Client ID 和 API Key")
    result = await ima_kb.search_knowledge_bases(
        query, limit=20,
        client_id=ima_cfg["client_id"],
        api_key=ima_cfg["api_key"],
    )
    # 检查是否返回了错误（_error 字段）
    if isinstance(result, dict) and result.get("_error"):
        raise HTTPException(400, f"IMA 认证失败: {result['_error']}（请检查 Client ID 和 API Key 是否正确）")
    # 正常情况 result 是 list
    raw_bases = result if isinstance(result, list) else []
    # 🔍 DEBUG: 打印 IMA 原始字段名
    if raw_bases:
        logger.info("IMA search_knowledge_bases 原始字段名: %s", list(raw_bases[0].keys()))
    # 字段映射：IMA OpenAPI 返回 id/name，前端期望 kb_id/kb_name
    bases = [
        {
            "kb_id": b.get("kb_id") or b.get("id") or b.get("knowledge_base_id", ""),
            "kb_name": b.get("kb_name") or b.get("name") or b.get("knowledge_base_name", ""),
            "cover_url": b.get("cover_url", ""),
            "content_count": b.get("content_count", ""),
            "base_type": b.get("base_type", ""),
            "role_type": b.get("role_type", ""),
        }
        for b in raw_bases
    ]
    return {"bases": bases, "total": len(bases)}


@router.get("/ima/bases/{kb_id}")
async def get_ima_knowledge_base_detail(
    kb_id: str,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """获取指定 IMA 知识库的详情。"""
    ima_cfg = await get_ima_config(db)
    if not ima_cfg:
        raise HTTPException(400, "IMA 未配置凭证")
    info = await ima_kb.get_knowledge_base_info(
        kb_id, client_id=ima_cfg["client_id"], api_key=ima_cfg["api_key"]
    )
    if not info:
        raise HTTPException(404, "知识库不存在或无权限访问")
    # 字段映射对齐前端
    return {
        "kb_id": info.get("kb_id") or info.get("id", ""),
        "kb_name": info.get("kb_name") or info.get("name", ""),
        "cover_url": info.get("cover_url", ""),
        "content_count": info.get("content_count", ""),
        "base_type": info.get("base_type", ""),
        "role_type": info.get("role_type", ""),
        "raw": info,
    }


@router.post("/ima/test-search")
async def test_ima_search(
    body: dict,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """测试在 IMA 知识库中搜索。"""
    ima_cfg = await get_ima_config(db)
    if not ima_cfg:
        raise HTTPException(400, "IMA 未配置凭证")
    query = body.get("query", "").strip()
    if not query:
        raise HTTPException(400, "请输入搜索关键词")
    kb_id = body.get("kb_id") or ima_cfg.get("kb_id")
    if not kb_id:
        raise HTTPException(400, "未指定知识库 ID")
    result = await ima_kb.search_knowledge(
        query, kb_id,
        client_id=ima_cfg["client_id"],
        api_key=ima_cfg["api_key"],
    )
    return {
        "query": query,
        "kb_id": kb_id,
        "results": result.get("info_list", []),
        "total": len(result.get("info_list", [])),
    }
