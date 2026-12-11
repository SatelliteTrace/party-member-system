"""自测题服务模块。

功能：
1. 根据主题和题数，调用 RAG（知识库+网页）检索相关知识
2. 调用 DeepSeek 生成四选一选择题（JSON 格式）
3. 每题附带正确答案、解析、引用来源
4. 生成答题报告（Markdown / HTML）

题目 JSON 格式：
{
  "questions": [
    {
      "id": 1,
      "question": "党的二十大党章修正案新增了什么内容？",
      "options": ["A. ...", "B. ...", "C. ...", "D. ..."],
      "answer": "B",
      "explanation": "根据《中国共产党章程（修正案）》...",
      "sources": [
        {"title": "二十大党章修正案解读", "url": "https://..."}
      ]
    }
  ]
}
"""
from __future__ import annotations

import json
import logging
import re
from typing import Any

from ..config import settings
from . import ima_kb, obsidian_kb, web_search
from .base import KnowledgeChunk
from .deepseek import chat_completion
from .rag import _retrieve, _build_context_block

logger = logging.getLogger(__name__)

# 出题系统 Prompt
QUIZ_SYSTEM_PROMPT = """你是一个党建知识出题专家。请根据提供的「参考资料」，为用户生成高质量的四选一选择题。

严格要求：
1. 题目内容必须基于参考资料，不得编造事实
2. 每题必须有 4 个选项（A/B/C/D），且只有 1 个正确答案
3. 干扰项要具有迷惑性但明确错误
4. 每题必须提供详细解析，说明正确答案为何正确、其他选项为何错误
5. 每题必须标注引用来源（标题和URL）
6. 题目难度适中，考查对知识点的理解和应用
7. 题目表述清晰无歧义

只返回 JSON，不要其他内容。格式如下：
{
  "questions": [
    {
      "id": 1,
      "question": "题干文本",
      "options": ["A. 选项A内容", "B. 选项B内容", "C. 选项C内容", "D. 选项D内容"],
      "answer": "B",
      "explanation": "详细解析：正确答案是B，因为...。A错误因为...，C错误因为...，D错误因为...",
      "sources": [
        {"title": "参考资料标题", "url": "参考资料URL或空字符串"}
      ]
    }
  ]
}"""


def _build_quiz_context(chunks: list[KnowledgeChunk]) -> str:
    """把检索到的知识片段拼接成出题用的上下文。"""
    if not chunks:
        return ""
    parts = ["【参考资料 - 请基于以下内容出题】"]
    for i, c in enumerate(chunks, 1):
        url_part = f"（来源URL: {c.url}）" if c.url else ""
        parts.append(f"{i}. 【{c.title}】{url_part}")
        # 截取内容片段，避免上下文过长
        content = c.content[:1500] if c.content else ""
        parts.append(content)
    return "\n\n".join(parts)


async def generate_quiz(
    topic: str,
    count: int,
    *,
    db=None,
    api_key: str | None = None,
    base_url: str | None = None,
    model: str = "deepseek-v4-flash",
    use_knowledge: bool = True,
    use_web: bool = True,
) -> dict:
    """生成自测题。

    返回: {
        "topic": str,
        "count": int,
        "questions": [...],
        "sources": [{title, url, source}]
    }
    """
    count = max(1, min(count, 20))  # 限制 1-20 题

    # 1. 检索相关知识
    chunks: list[KnowledgeChunk] = []
    try:
        chunks = await _retrieve(
            topic,
            use_knowledge=use_knowledge,
            use_web=use_web,
            db=db,
            ds_key=api_key,
            ds_base=base_url,
            model=model,
        )
        logger.info("自测题检索: 主题=%s, 命中 %d 条参考资料", topic, len(chunks))
    except Exception as e:
        logger.warning("自测题检索失败: %s", e)

    # 2. 构造上下文
    context_block = _build_quiz_context(chunks)
    system_content = QUIZ_SYSTEM_PROMPT + (f"\n\n{context_block}" if context_block else "")

    # 3. 调用 DeepSeek 生成题目
    user_prompt = f"请围绕主题「{topic}」出 {count} 道四选一选择题。确保题目不重复，覆盖该主题的不同知识点。"

    try:
        resp = await chat_completion(
            messages=[
                {"role": "system", "content": system_content},
                {"role": "user", "content": user_prompt},
            ],
            model=model,
            temperature=0.7,  # 出题需要一定创造性
            max_tokens=4096 + count * 500,  # 题目越多 token 越多
            feature="自测题生成",
            api_key=api_key or settings.deepseek_api_key,
            base_url=base_url or settings.deepseek_base_url,
        )
    except Exception as e:
        logger.error("DeepSeek 出题失败: %s", e)
        raise

    # 4. 解析 JSON
    quiz_data = _parse_quiz_json(resp, count)

    # 5. 补充来源信息
    all_sources = [
        {"title": c.title, "url": c.url or "", "source": c.source.value}
        for c in chunks
    ]

    return {
        "topic": topic,
        "count": len(quiz_data.get("questions", [])),
        "questions": quiz_data.get("questions", []),
        "sources": all_sources,
    }


def _parse_quiz_json(text: str, expected_count: int) -> dict:
    """解析 DeepSeek 返回的题目 JSON，容错处理。"""
    text = text.strip()
    # 去除 markdown 代码块包裹
    if text.startswith("```"):
        lines = text.split("\n")
        if lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        text = "\n".join(lines)

    # 尝试提取 JSON 对象
    match = re.search(r"\{[\s\S]*\}", text)
    if not match:
        logger.error("无法解析题目 JSON: %s", text[:300])
        return {"questions": []}

    try:
        data = json.loads(match.group())
    except json.JSONDecodeError as e:
        logger.error("题目 JSON 解析失败: %s, 原文: %s", e, text[:300])
        return {"questions": []}

    questions = data.get("questions", [])
    # 规范化每道题
    normalized = []
    for i, q in enumerate(questions[:expected_count], 1):
        if not isinstance(q, dict):
            continue
        # 确保必要字段
        question_text = q.get("question", "").strip()
        options = q.get("options", [])
        answer = str(q.get("answer", "")).strip().upper()
        explanation = q.get("explanation", "").strip()
        sources = q.get("sources", [])

        # answer 只取字母
        answer_match = re.match(r"^([ABCD])", answer)
        if not answer_match:
            # 尝试从 answer 文本中提取
            for letter in ["A", "B", "C", "D"]:
                if answer.startswith(letter):
                    answer = letter
                    break
            else:
                # 默认 A
                answer = "A"

        # 确保 options 是 4 个
        if len(options) < 4:
            # 补充占位
            while len(options) < 4:
                options.append(f"{chr(65 + len(options))}. （选项缺失）")

        # 规范化 sources
        norm_sources = []
        for s in sources:
            if isinstance(s, dict):
                norm_sources.append({
                    "title": s.get("title", ""),
                    "url": s.get("url", ""),
                })
            elif isinstance(s, str):
                norm_sources.append({"title": s, "url": ""})

        normalized.append({
            "id": i,
            "question": question_text,
            "options": options[:4],
            "answer": answer,
            "explanation": explanation,
            "sources": norm_sources,
        })

    return {"questions": normalized}


def generate_report(
    topic: str,
    questions: list[dict],
    user_answers: list[dict],
) -> str:
    """生成答题报告（Markdown 格式）。

    user_answers: [{"question_id": 1, "user_answer": "B", "is_correct": true}, ...]
    """
    total = len(questions)
    correct = sum(1 for a in user_answers if a.get("is_correct"))
    accuracy = (correct / total * 100) if total > 0 else 0

    lines = [
        f"# 党建知识自测报告",
        f"",
        f"- **测试主题**：{topic}",
        f"- **题目总数**：{total}",
        f"- **正确题数**：{correct}",
        f"- **错误题数**：{total - correct}",
        f"- **正确率**：{accuracy:.1f}%",
        f"- **测试时间**：{__import__('datetime').datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        f"",
        f"---",
        f"",
        f"## 答题详情",
        f"",
    ]

    for i, q in enumerate(questions, 1):
        user_ans = next((a for a in user_answers if a.get("question_id") == q["id"]), None)
        user_letter = user_ans.get("user_answer", "未作答") if user_ans else "未作答"
        is_correct = user_ans.get("is_correct", False) if user_ans else False
        status = "✅ 正确" if is_correct else "❌ 错误"

        lines.append(f"### 第 {i} 题 {status}")
        lines.append(f"")
        lines.append(f"**题干**：{q['question']}")
        lines.append(f"")
        lines.append(f"**选项**：")
        for opt in q["options"]:
            lines.append(f"- {opt}")
        lines.append(f"")
        lines.append(f"**你的答案**：{user_letter}")
        lines.append(f"**正确答案**：{q['answer']}")
        lines.append(f"")
        lines.append(f"**解析**：{q.get('explanation', '无')}")
        lines.append(f"")

        # 引用来源
        srcs = q.get("sources", [])
        if srcs:
            lines.append(f"**引用来源**：")
            for s in srcs:
                title = s.get("title", "")
                url = s.get("url", "")
                if url:
                    lines.append(f"- [{title}]({url})")
                else:
                    lines.append(f"- {title}")
            lines.append(f"")

        lines.append(f"---")
        lines.append(f"")

    # 总结建议
    lines.append(f"## 总结建议")
    lines.append(f"")
    if accuracy >= 80:
        lines.append(f"🎉 表现优秀！你对「{topic}」相关知识掌握扎实，可继续深入学习拓展。")
    elif accuracy >= 60:
        lines.append(f"👍 表现良好，建议重点复习答错的题目涉及的知识点。")
    else:
        lines.append(f"📚 需要继续努力，建议系统学习「{topic}」相关知识后再来测试。")
    lines.append(f"")

    return "\n".join(lines)
