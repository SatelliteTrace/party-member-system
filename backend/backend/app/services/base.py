"""服务层共享数据结构。"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Optional


class KnowledgeSource(str, Enum):
    IMA = "ima"
    OBSIDIAN = "obsidian"
    WEB = "web"
    FILE = "file"


@dataclass
class KnowledgeChunk:
    """一条检索到的知识片段。"""
    source: KnowledgeSource
    title: str
    content: str
    url: Optional[str] = None
    score: Optional[float] = None
    extra: dict = field(default_factory=dict)

    def to_prompt_text(self) -> str:
        """转成喂给 LLM 的引用文本。"""
        url_part = f"（来源: {self.url}）" if self.url else ""
        return f"【{self.title}】{url_part}\n{self.content}".strip()
