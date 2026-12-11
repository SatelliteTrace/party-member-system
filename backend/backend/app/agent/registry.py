"""显式工具注册表；未注册的能力不可被模型调用。"""
from __future__ import annotations

from .contracts import AgentTool


class ToolRegistry:
    def __init__(self) -> None:
        self._tools: dict[str, AgentTool] = {}

    def register(self, tool: AgentTool) -> None:
        if tool.name in self._tools:
            raise ValueError(f"工具已注册: {tool.name}")
        self._tools[tool.name] = tool

    def get(self, name: str) -> AgentTool | None:
        return self._tools.get(name)

    def schemas(self) -> list[dict]:
        return [tool.openai_schema() for tool in self._tools.values()]

    def describe(self) -> list[dict[str, str]]:
        return [
            {"name": t.name, "description": t.description, "risk": t.risk}
            for t in self._tools.values()
        ]
