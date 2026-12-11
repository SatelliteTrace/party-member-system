"""RAG 编排器：检索 → 拼接上下文 → DeepSeek 流式生成。

流程：
  1. 持久化用户消息
  2. 并行检索 IMA / Obsidian / 网页（按开关）
  3. 拼接知识片段到 system prompt
  4. 取历史消息（窗口截断）+ 本次问题，调用 DeepSeek 流式
  5. 流式产出 token，结束后持久化 assistant 消息

IMA 检索优化（2026-06）：
  - 用 DeepSeek 生成语义搜索关键词（含同义词/相关概念），解决长句 0 结果问题
  - 例如"我校什么时候开始需要写思想汇报" → ["思想汇报","入党","发展党员","积极分子","中央财经大学","实施办法"]
  - 失败时 fallback 到 jieba 分词
"""
from __future__ import annotations

import asyncio
import json
import logging
import re
from typing import AsyncGenerator

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..config import settings
from ..models import ChatMessage, ChatSession, UploadedFile
from . import ima_kb, obsidian_kb, web_search
from .base import KnowledgeChunk, KnowledgeSource
from .deepseek import chat_completion, chat_stream

logger = logging.getLogger(__name__)

# 上下文窗口：保留最近 N 轮（user+assistant 各算一条）
HISTORY_ROUNDS = 8

SYSTEM_PROMPT = """你是一个基于知识库和网页检索的智能问答助手。请严格依据以下「参考资料」回答用户问题。

规则：
1. **必须优先使用参考资料中的信息回答**。如果参考资料中包含相关内容，请基于这些内容作答，并在回答中明确引用资料来源。
2. 只有当参考资料完全无法回答问题时，才可结合自身知识，但必须明确说明"参考资料中未找到相关内容，以下为通用知识"。
3. 回答末尾用【来源】标注引用了哪些资料（标题或网址）。
4. 若参考资料相互矛盾，请指出差异并给出最可信的判断。
5. 用户上传的文件内容视为补充资料，一并参考。
6. 语言简洁、条理清晰，必要时分点作答。
7. 如果资料中提到了具体的时间、流程、要求等细节，请如实引用，不要泛泛而谈。"""

# 语义关键词生成 prompt
KEYWORD_GEN_PROMPT = """你是一个党建知识库搜索助手。用户提出了一个问题，请生成 6-10 个适合在党建知识库中搜索的关键词。

要求：
1. 包含问题中的核心概念
2. 包含同义词和相关概念（例如"思想汇报"→入党/发展党员/积极分子/预备党员）
3. 包含更宽泛的上位概念（例如"我校"→中央财经大学/高校/学校）
4. 包含可能出现在文档标题中的关键词（因为知识库搜索主要匹配标题）
5. 每个关键词 2-8 个字，简短精炼
6. 按相关性排序

只返回 JSON 数组，不要其他内容。例如：
["思想汇报", "入党", "发展党员", "积极分子", "预备党员", "中央财经大学", "实施办法", "要求"]"""


def _build_context_block(chunks: list[KnowledgeChunk], file_texts: list[str]) -> str:
    parts: list[str] = []
    if chunks:
        parts.append("【知识库与网页参考资料】")
        for i, c in enumerate(chunks, 1):
            parts.append(f"{i}. {c.to_prompt_text()}")
    if file_texts:
        parts.append("\n【用户上传文件内容】")
        for i, t in enumerate(file_texts, 1):
            parts.append(f"文件{i}：\n{t[:2000]}")
    return "\n\n".join(parts) if parts else ""


async def _generate_semantic_keywords(
    query: str, *, api_key: str, base_url: str, model: str = "deepseek-v4-flash"
) -> list[str]:
    """用 DeepSeek 生成语义搜索关键词（含同义词/相关概念）。

    失败时返回空列表，由上层 fallback 到 jieba。
    """
    try:
        messages = [
            {"role": "system", "content": KEYWORD_GEN_PROMPT},
            {"role": "user", "content": f"用户问题：{query}"},
        ]
        resp = await chat_completion(
            messages,
            model=model,
            temperature=0.1,
            max_tokens=300,
            api_key=api_key,
            base_url=base_url,
            feature="知识库检索词生成",
        )
        # 解析 JSON 数组
        resp = resp.strip()
        if resp.startswith("```"):
            lines = resp.split("\n")
            if lines[0].startswith("```"):
                lines = lines[1:]
            if lines and lines[-1].strip() == "```":
                lines = lines[:-1]
            resp = "\n".join(lines)
        # 尝试解析数组
        match = re.search(r"\[[\s\S]*\]", resp)
        if match:
            keywords = json.loads(match.group())
            # 过滤过短或过长的
            keywords = [kw.strip() for kw in keywords if isinstance(kw, str) and 2 <= len(kw.strip()) <= 15]
            if keywords:
                logger.info("语义关键词生成成功: %s", keywords)
                return keywords
    except Exception as e:
        logger.warning("语义关键词生成失败，将 fallback 到 jieba: %s", e)
    return []


async def _get_knowledge_source_flags(db: AsyncSession) -> tuple[bool, bool]:
    """从数据库读取知识库来源开关。返回 (ima_enabled, obsidian_enabled)。"""
    from ..models import KnowledgeSourceSetting
    result = await db.execute(select(KnowledgeSourceSetting))
    ks_map = {ks.source: ks.is_enabled for ks in result.scalars().all()}
    return ks_map.get("ima", True), ks_map.get("obsidian", True)


async def _retrieve(
    query: str, *, use_knowledge: bool, use_web: bool, db: AsyncSession | None = None,
    ds_key: str | None = None, ds_base: str | None = None, model: str = "deepseek-v4-flash",
) -> list[KnowledgeChunk]:
    chunks: list[KnowledgeChunk] = []
    tasks: list = []

    # 先生成语义关键词（供 IMA 和 Obsidian 共用）
    semantic_keywords: list[str] = []
    if ds_key and (use_knowledge or use_web):
        semantic_keywords = await _generate_semantic_keywords(
            query, api_key=ds_key, base_url=ds_base or "", model="deepseek-v4-flash"
        )

    if use_knowledge:
        # 读取知识库来源开关
        ima_enabled = True
        obsidian_enabled = True
        if db is not None:
            ima_enabled, obsidian_enabled = await _get_knowledge_source_flags(db)

        # IMA: 优先从 api_keys 表读取配置，fallback 到 .env
        ima_cfg = None
        if ima_enabled and db is not None:
            from ..routers.settings import get_ima_config
            ima_cfg = await get_ima_config(db)
        if ima_cfg:
            async def _ima_smart_search(q: str, kws: list[str]) -> list:
                """智能 IMA 搜索：用语义关键词（或 jieba fallback）分别搜索。

                IMA search_knowledge 对长句匹配效果差，需要用关键词分别搜索。
                """
                keywords = list(kws)
                # fallback 到 jieba
                if not keywords:
                    import jieba.analyse
                    keywords = jieba.analyse.extract_tags(q, topK=6)
                    logger.info("jieba fallback keywords: %s", keywords)

                # 始终把原始 query 也加入搜索（作为兜底）
                if q and q not in keywords and 2 <= len(q) <= 20:
                    keywords.append(q)

                logger.info("IMA smart search: query=%s, keywords=%s", q[:50], keywords)

                all_chunks = []
                seen_titles = set()
                for kw in keywords:
                    if len(kw) < 2:
                        continue
                    r = await ima_kb.search(
                        kw, client_id=ima_cfg["client_id"],
                        api_key=ima_cfg["api_key"],
                        kb_id=ima_cfg.get("kb_id"),
                        top_k=5,
                    )
                    if r:
                        logger.info("IMA keyword '%s' 命中 %d 条", kw, len(r))
                        for chunk in r:
                            if chunk.title not in seen_titles:
                                all_chunks.append(chunk)
                                seen_titles.add(chunk.title)
                    if len(all_chunks) >= 12:
                        break

                # 所有关键词都没命中，用原始 query 最后试一次
                if not all_chunks:
                    all_chunks = await ima_kb.search(
                        q, client_id=ima_cfg["client_id"],
                        api_key=ima_cfg["api_key"],
                        kb_id=ima_cfg.get("kb_id"),
                    )
                    logger.info("IMA 原始 query fallback: %d 条", len(all_chunks))

                return all_chunks

            tasks.append(_safe(_ima_smart_search(query, semantic_keywords), KnowledgeSource.IMA))
        elif ima_enabled and ima_kb.is_configured():
            tasks.append(_safe(ima_kb.search(query), KnowledgeSource.IMA))

        if obsidian_enabled and obsidian_kb.is_configured():
            # Obsidian 用语义关键词检索（同步函数，在事件循环中运行）
            obs_keywords = semantic_keywords or []
            try:
                import jieba.analyse
                obs_keywords = obs_keywords or jieba.analyse.extract_tags(query, topK=8)
            except ImportError:
                pass
            obs_result = await asyncio.to_thread(
                obsidian_kb.search, query, keywords=obs_keywords, top_k=8
            )
            tasks.append(_safe_async(obs_result, KnowledgeSource.OBSIDIAN))
    if use_web:
        # 网页搜索也使用语义关键词，提升搜索精准度
        web_keywords = semantic_keywords or []
        tasks.append(_safe(web_search.search(query, keywords=web_keywords), KnowledgeSource.WEB))

    results = await asyncio.gather(*tasks, return_exceptions=False) if tasks else []
    for r in results:
        if isinstance(r, list):
            chunks.extend(r)

    # 统一打分 + 相关性过滤 + 排序
    chunks = _score_and_filter(query, chunks, semantic_keywords, top_n=10)
    return chunks


def _score_and_filter(
    query: str, chunks: list[KnowledgeChunk], keywords: list[str], top_n: int = 10
) -> list[KnowledgeChunk]:
    """对所有检索结果统一打分、过滤低相关性、按分数排序。

    打分规则：
      - query 中的关键词在 content 中每命中一次 +1
      - 关键词在 title 中命中 +3（标题更相关）
      - 已有 score 的 chunk（如 Obsidian）累加
      - 过滤掉总分为 0 的结果
      - 过滤掉分数低于最高分 1/5 的结果（避免不相关内容）
    """
    if not chunks:
        return []

    # 提取评分用关键词：优先用语义关键词，fallback jieba
    kws = list(keywords) if keywords else []
    if not kws:
        try:
            import jieba.analyse
            kws = jieba.analyse.extract_tags(query, topK=6)
        except ImportError:
            kws = [w for w in re.split(r"[\s,，。、；;！!?？]+", query) if len(w) >= 2]
    if not kws:
        kws = [query]

    kws_lower = [k.lower() for k in kws if isinstance(k, str) and len(k) >= 2]

    scored: list[tuple[float, KnowledgeChunk]] = []
    for chunk in chunks:
        title_lower = chunk.title.lower()
        content_lower = chunk.content.lower() if chunk.content else ""

        score = 0.0
        for kw in kws_lower:
            # 标题命中（加权）
            score += title_lower.count(kw) * 3
            # 正文命中
            score += content_lower.count(kw)

        # 累加已有 score（Obsidian 的关键词命中分）
        if chunk.score:
            score += chunk.score

        scored.append((score, chunk))

    # 过滤 0 分
    scored = [(s, c) for s, c in scored if s > 0]

    if not scored:
        return []

    # 按分数排序
    scored.sort(key=lambda x: x[0], reverse=True)

    # 相关性过滤：过滤掉分数低于最高分 1/5 的结果
    max_score = scored[0][0]
    threshold = max_score / 5
    scored = [(s, c) for s, c in scored if s >= threshold]

    logger.info(
        "检索结果打分过滤: 原始 %d 条 → 过滤后 %d 条，最高分 %.1f，阈值 %.1f",
        len(chunks), len(scored), max_score, threshold,
    )

    return [c for _, c in scored[:top_n]]


async def _safe(coro, source: KnowledgeSource):
    try:
        return await coro
    except Exception as e:
        logger.warning("检索源 %s 失败: %s", source.value, e)
        return []


async def _safe_async(result, source: KnowledgeSource):
    """obsidian_kb.search 是同步函数，包装成兼容形式。"""
    try:
        return result
    except Exception:
        return []


async def _load_history(db: AsyncSession, session_id: str) -> list[dict]:
    result = await db.execute(
        select(ChatMessage)
        .where(ChatMessage.session_id == session_id)
        .order_by(ChatMessage.id.desc())
        .limit(HISTORY_ROUNDS * 2)
    )
    msgs = list(result.scalars().all())
    msgs.reverse()  # 时间正序
    history: list[dict] = []
    for m in msgs:
        if m.role == "system":
            continue
        history.append({"role": m.role, "content": m.content})
    return history


async def _load_file_texts(db: AsyncSession, file_ids: list[str]) -> list[str]:
    if not file_ids:
        return []
    result = await db.execute(
        select(UploadedFile).where(UploadedFile.id.in_(file_ids))
    )
    return [f.parsed_text for f in result.scalars().all() if f.parsed_text]


async def stream_answer(
    db: AsyncSession,
    session_id: str,
    user_content: str,
    *,
    file_ids: list[str] | None = None,
    use_knowledge: bool = True,
    use_web_search: bool = False,
    model: str = "deepseek-v4-flash",
    api_key: str | None = None,
    base_url: str | None = None,
) -> AsyncGenerator[dict, None]:
    """主入口：流式产出事件。

    产出的事件类型：
      {"type": "retrieval", "chunks": [...]}      —— 检索完成（前端可展示来源）
      {"type": "reasoning", "content": "..."}     —— 思考过程（仅思考类模型，前端可灰显）
      {"type": "token", "content": "..."}         —— 正式回答增量 token
      {"type": "done", "message_id": int}         —— 完成
      {"type": "error", "message": "..."}         —— 出错

    model:
      - "deepseek-v4-flash" → 快速思考模型（默认）
      - "deepseek-v4-pro"   → 深度思考模型
    """
    file_ids = file_ids or []

    # 1. 持久化用户消息
    user_msg = ChatMessage(session_id=session_id, role="user", content=user_content, meta={"file_ids": file_ids})
    db.add(user_msg)
    await db.flush()

    try:
        # 1.5 检查知识库来源是否可用（用户开启了知识库但所有来源都被关闭/未配置）
        if use_knowledge and db is not None:
            ima_en, obs_en = await _get_knowledge_source_flags(db)
            ima_cfg_check = None
            from ..routers.settings import get_ima_config as _get_ima
            ima_cfg_check = await _get_ima(db)
            ima_avail = ima_en and ima_cfg_check is not None
            obs_avail = obs_en and obsidian_kb.is_configured()
            if not ima_avail and not obs_avail:
                # 所有知识库来源都不可用，发出提示事件
                yield {
                    "type": "warning",
                    "message": "您已开启知识库检索，但 IMA 和 Obsidian 知识库均未启用或未配置。请在设置中开启至少一个知识库来源。",
                }

        # 2. 检索（传入 DeepSeek 凭证供语义关键词生成使用）
        chunks = await _retrieve(
            user_content,
            use_knowledge=use_knowledge,
            use_web=use_web_search,
            db=db,
            ds_key=api_key,
            ds_base=base_url,
            model=model,
        )
        yield {
            "type": "retrieval",
            "chunks": [
                {"source": c.source.value, "title": c.title, "url": c.url}
                for c in chunks
            ],
        }

        # 3. 加载文件内容 + 历史
        file_texts = await _load_file_texts(db, file_ids)
        history = await _load_history(db, session_id)

        # 4. 拼接消息
        context_block = _build_context_block(chunks, file_texts)
        system_content = SYSTEM_PROMPT + (f"\n\n{context_block}" if context_block else "")
        messages = [{"role": "system", "content": system_content}] + history

        # 5. 流式生成（传入 model 与 api_key）
        full_text_parts: list[str] = []
        async for evt in chat_stream(
            messages,
            model=model,
            api_key=api_key,
            base_url=base_url,
            feature="知识库问答",
        ):
            if evt["type"] == "reasoning":
                # 思考过程：转发给前端（可灰显，让用户知道正在思考）
                yield {"type": "reasoning", "content": evt["content"]}
            elif evt["type"] == "content":
                full_text_parts.append(evt["content"])
                yield {"type": "token", "content": evt["content"]}

        full_text = "".join(full_text_parts)

        # 6. 持久化 assistant 消息（只存正式回答，不存思考过程）
        assistant_msg = ChatMessage(
            session_id=session_id,
            role="assistant",
            content=full_text,
            meta={
                "sources": [{"source": c.source.value, "title": c.title, "url": c.url} for c in chunks],
            },
        )
        db.add(assistant_msg)
        await db.flush()

        # 更新会话标题（首次对话）
        session_result = await db.execute(select(ChatSession).where(ChatSession.id == session_id))
        session = session_result.scalar_one_or_none()
        if session and (session.title == "新对话"):
            session.title = user_content[:24]

        # 关键修复：必须显式 commit，否则 AsyncSessionLocal 上下文关闭时数据丢失
        await db.commit()

        yield {"type": "done", "message_id": assistant_msg.id}

    except Exception as e:
        logger.exception("流式回答失败: %s", e)
        yield {"type": "error", "message": str(e)}
