"""有界 ReAct/tool-calling 循环，设计上借鉴 OpenCode 的 session + tools + events。"""
from __future__ import annotations

import json
from collections.abc import AsyncGenerator
from typing import Any

from sqlalchemy import select

from ..models import ChatMessage
from .contracts import AgentContext
from .llm import complete_with_tools
from .registry import ToolRegistry

SYSTEM_PROMPT = """你是“会扬·红帆”党建事务 Agent。你不是只做一次问答的聊天机器人，而是会先判断目标、调用工具获取事实、检查结果，再给出可执行答复。

工作规则：
1. 涉及党建理论、制度、党史或时效性事实时，先调用知识检索工具，不凭印象编造。
2. 涉及用户个人进度、待办或材料时，调用相应业务工具。
3. 用户表达“出题、测验、练习、考考我”等意图时，调用 generate_party_quiz；从原话提取主题和数量，未指定数量则生成5题。
4. 工具无结果时明确说明，不得伪造来源、流程状态或个人信息。
5. 当前工具均为只读。不得声称已经提交、审批、修改或推进了任何业务。
6. 最终答案说明依据；引用知识库时列出资料标题或链接。
7. 不输出隐藏推理过程，但可以简短说明实际调用了哪些工具。
8. 完成目标后立即停止；不要为了展示能力而无意义调用工具。"""


class PartyAgentRuntime:
    def __init__(self, registry: ToolRegistry, *, max_tool_output_chars: int = 12000) -> None:
        self.registry = registry
        self.max_tool_output_chars = max_tool_output_chars

    async def _history(self, ctx: AgentContext) -> list[dict[str, str]]:
        result = await ctx.db.execute(
            select(ChatMessage)
            .where(ChatMessage.session_id == ctx.session_id)
            .order_by(ChatMessage.id.desc())
            .limit(12)
        )
        rows = list(result.scalars().all())
        rows.reverse()
        return [
            {"role": row.role, "content": row.content}
            for row in rows
            if row.role in {"user", "assistant"}
        ]

    async def run(
        self,
        ctx: AgentContext,
        user_message: str,
        *,
        model: str,
        api_key: str,
        base_url: str,
        max_steps: int = 6,
    ) -> AsyncGenerator[dict[str, Any], None]:
        history = await self._history(ctx)
        user_row = ChatMessage(
            session_id=ctx.session_id,
            role="user",
            content=user_message,
            meta={"agent": True, "file_ids": ctx.file_ids},
        )
        ctx.db.add(user_row)
        await ctx.db.flush()
        messages: list[dict[str, Any]] = [
            {"role": "system", "content": SYSTEM_PROMPT}, *history,
            {"role": "user", "content": user_message},
        ]
        used_tools: list[dict[str, Any]] = []

        for step in range(1, max_steps + 1):
            yield {"type": "agent_step", "step": step, "phase": "thinking"}
            assistant = await complete_with_tools(
                messages,
                self.registry.schemas(),
                api_key=api_key,
                base_url=base_url,
                model=model,
            )
            tool_calls = assistant.get("tool_calls") or []
            if not tool_calls:
                final_text = (assistant.get("content") or "").strip()
                if not final_text:
                    final_text = "Agent 未生成有效答复，请稍后重试。"
                final_row = ChatMessage(
                    session_id=ctx.session_id,
                    role="assistant",
                    content=final_text,
                    meta={"agent": True, "tool_trace": used_tools},
                )
                ctx.db.add(final_row)
                await ctx.db.commit()
                yield {"type": "token", "content": final_text}
                yield {"type": "done", "message_id": final_row.id, "steps": step, "tools": used_tools}
                return

            messages.append(assistant)
            for call in tool_calls:
                function = call.get("function") or {}
                name = function.get("name", "")
                tool = self.registry.get(name)
                try:
                    args = json.loads(function.get("arguments") or "{}")
                except json.JSONDecodeError:
                    args = {}
                yield {"type": "tool_start", "step": step, "tool": name, "arguments": args}
                if tool is None:
                    result: dict[str, Any] = {"error": f"未知或无权限工具: {name}"}
                elif tool.risk != "read":
                    result = {"error": "该工具需要人工确认，本版本未授权执行"}
                else:
                    try:
                        result = await tool.handler(args, ctx)
                    except Exception as exc:
                        result = {"error": f"工具执行失败: {type(exc).__name__}: {exc}"}
                trace = {"step": step, "tool": name, "ok": "error" not in result}
                used_tools.append(trace)
                yield {"type": "tool_result", **trace, "preview": str(result)[:500]}
                if name == "generate_party_quiz" and "error" not in result:
                    yield {"type": "quiz", "quiz": result}
                messages.append({
                    "role": "tool",
                    "tool_call_id": call.get("id", name),
                    "content": json.dumps(result, ensure_ascii=False)[:self.max_tool_output_chars],
                })

        final_text = "本次任务达到最大执行步数，尚未形成可靠结论。请缩小问题范围后重试。"
        final_row = ChatMessage(
            session_id=ctx.session_id,
            role="assistant",
            content=final_text,
            meta={"agent": True, "tool_trace": used_tools, "stopped": "max_steps"},
        )
        ctx.db.add(final_row)
        await ctx.db.commit()
        yield {"type": "token", "content": final_text}
        yield {"type": "done", "message_id": final_row.id, "steps": max_steps, "tools": used_tools}
