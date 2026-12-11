"""Agent Runtime HTTP/SSE 接口。"""
from __future__ import annotations

import json

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sse_starlette.sse import EventSourceResponse

from ..agent.contracts import AgentContext, AgentRunRequest
from ..agent.runtime import PartyAgentRuntime
from ..agent.tools import build_registry
from ..database import AsyncSessionLocal
from ..deps import get_current_user
from ..models import ChatSession, User
from .settings import get_active_deepseek_key

router = APIRouter(prefix="/api/agent", tags=["Agent"])
registry = build_registry()
runtime = PartyAgentRuntime(registry)


@router.get("/tools")
async def list_agent_tools(_user: User = Depends(get_current_user)):
    return registry.describe()


@router.post("/sessions/{session_id}/runs")
async def run_agent(
    session_id: str,
    body: AgentRunRequest,
    user: User = Depends(get_current_user),
):
    async def events():
        async with AsyncSessionLocal() as db:
            session_result = await db.execute(
                select(ChatSession).where(
                    ChatSession.id == session_id, ChatSession.user_id == user.id
                )
            )
            if session_result.scalar_one_or_none() is None:
                yield {"event": "error", "data": json.dumps({"message": "会话不存在"}, ensure_ascii=False)}
                return
            credentials = await get_active_deepseek_key(db)
            if credentials is None:
                yield {"event": "error", "data": json.dumps({"message": "未配置可用的模型 API Key"}, ensure_ascii=False)}
                return
            ctx = AgentContext(
                db=db,
                user=user,
                session_id=session_id,
                file_ids=body.file_ids,
                api_key=credentials[0],
                base_url=credentials[1],
                model=body.model,
            )
            try:
                async for event in runtime.run(
                    ctx,
                    body.message,
                    model=body.model,
                    api_key=credentials[0],
                    base_url=credentials[1],
                    max_steps=body.max_steps,
                ):
                    yield {"event": event["type"], "data": json.dumps(event, ensure_ascii=False)}
            except Exception as exc:
                await db.rollback()
                yield {"event": "error", "data": json.dumps({"message": str(exc)}, ensure_ascii=False)}

    return EventSourceResponse(events())
