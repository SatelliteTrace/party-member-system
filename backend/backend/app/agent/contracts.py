"""Agent 内核的稳定数据契约。"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Awaitable, Callable

from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from ..models import User


class AgentRunRequest(BaseModel):
    message: str = Field(min_length=1, max_length=8000)
    model: str = "deepseek-chat"
    max_steps: int = Field(default=6, ge=1, le=10)
    file_ids: list[str] = Field(default_factory=list)


@dataclass(slots=True)
class AgentContext:
    db: AsyncSession
    user: User
    session_id: str
    file_ids: list[str] = field(default_factory=list)
    api_key: str = ""
    base_url: str = ""
    model: str = "deepseek-chat"


ToolHandler = Callable[[dict[str, Any], AgentContext], Awaitable[dict[str, Any]]]


@dataclass(frozen=True, slots=True)
class AgentTool:
    name: str
    description: str
    parameters: dict[str, Any]
    handler: ToolHandler
    risk: str = "read"

    def openai_schema(self) -> dict[str, Any]:
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters,
            },
        }
