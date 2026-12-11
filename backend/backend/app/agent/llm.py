"""OpenAI-compatible tool-calling adapter。"""
from __future__ import annotations

from typing import Any

from ..services.deepseek import DeepSeekError, chat_completion_message


class AgentModelError(RuntimeError):
    pass


async def complete_with_tools(
    messages: list[dict[str, Any]],
    tools: list[dict[str, Any]],
    *,
    api_key: str,
    base_url: str,
    model: str,
) -> dict[str, Any]:
    if not api_key:
        raise AgentModelError("未配置模型 API Key")
    try:
        return await chat_completion_message(
            messages,
            model=model,
            temperature=0.2,
            max_tokens=4096,
            api_key=api_key,
            base_url=base_url,
            workload="interactive",
            feature="智能体任务规划",
            tools=tools,
            tool_choice="auto",
        )
    except (DeepSeekError, KeyError, IndexError, TypeError) as exc:
        raise AgentModelError(str(exc)) from exc
