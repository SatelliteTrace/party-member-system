"""对话路由：会话管理 + 流式消息（SSE）。"""
from __future__ import annotations

import json

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sse_starlette.sse import EventSourceResponse

from ..database import get_db, AsyncSessionLocal
from ..deps import get_current_user
from ..models import ChatMessage, ChatSession, User
from ..routers.settings import get_active_deepseek_key, get_ima_config
from ..schemas import MessageCreate, MessageOut, SessionCreate, SessionOut
from ..services.rag import stream_answer

router = APIRouter(prefix="/api/chat", tags=["对话"])


@router.post("/sessions", response_model=SessionOut, status_code=201)
async def create_session(
    body: SessionCreate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    session = ChatSession(title=body.title or "新对话", user_id=user.id)
    db.add(session)
    await db.commit()
    await db.refresh(session)
    return session


@router.get("/sessions", response_model=list[SessionOut])
async def list_sessions(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(ChatSession)
        .where(ChatSession.user_id == user.id)
        .order_by(ChatSession.updated_at.desc())
    )
    return result.scalars().all()


@router.delete("/sessions/{session_id}")
async def delete_session(
    session_id: str,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(ChatSession).where(ChatSession.id == session_id, ChatSession.user_id == user.id)
    )
    session = result.scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=404, detail="会话不存在")
    await db.delete(session)
    await db.commit()
    return {"detail": "会话已删除"}


@router.get("/sessions/{session_id}/messages", response_model=list[MessageOut])
async def list_messages(
    session_id: str,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(ChatSession).where(ChatSession.id == session_id, ChatSession.user_id == user.id)
    )
    if not result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="会话不存在")
    msg_result = await db.execute(
        select(ChatMessage)
        .where(ChatMessage.session_id == session_id)
        .order_by(ChatMessage.id)
    )
    return msg_result.scalars().all()


@router.post("/sessions/{session_id}/messages")
async def send_message(
    session_id: str,
    body: MessageCreate,
    user: User = Depends(get_current_user),
):
    """发送消息并以 SSE 流式返回。

    SSE 事件流：
      event: retrieval  data: {chunks:[...]}
      event: token      data: {content:"..."}
      event: done       data: {message_id:...}
      event: error      data: {message:"..."}
    """

    async def event_generator():
        # 用独立 session，避免与请求生命周期耦合
        async with AsyncSessionLocal() as db:
            # 校验会话归属
            result = await db.execute(
                select(ChatSession).where(
                    ChatSession.id == session_id, ChatSession.user_id == user.id
                )
            )
            if not result.scalar_one_or_none():
                yield {"event": "error", "data": json.dumps({"message": "会话不存在"}, ensure_ascii=False)}
                return

            # 尝试从 api_keys 表读取 DeepSeek 凭证（没有则用 .env）
            ds_creds = await get_active_deepseek_key(db)
            ds_key = ds_creds[0] if ds_creds else None
            ds_base = ds_creds[1] if ds_creds else None

            async for evt in stream_answer(
                db,
                session_id,
                body.content,
                file_ids=body.file_ids,
                use_knowledge=body.use_knowledge,
                use_web_search=body.use_web_search,
                model=body.model or "deepseek-v4-flash",
                api_key=ds_key,
                base_url=ds_base,
            ):
                yield {"event": evt["type"], "data": json.dumps(evt, ensure_ascii=False)}

    return EventSourceResponse(event_generator())
