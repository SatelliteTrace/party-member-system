"""网页搜索（v4 - 基于 Tavily API）。

替换之前的 Bing/百度搜索方案，改用 Tavily Search API：
  - 不依赖网页抓取，直接调 API 拿结构化结果（标题/URL/正文片段）
  - 支持 include_domains 限定共产党员网(12371.cn)和人民网(people.com.cn)
  - 支持 advanced depth，返回更详细的内容
  - 支持多 API key 轮换，用完一个换下一个

Tavily API 文档：https://api.tavily.com/search
请求方式：POST https://api.tavily.com/search
  Headers: Content-Type: application/json, Authorization: Bearer <api_key>
  Body: {
    "query": "...",
    "topic": "general",
    "include_domains": ["12371.cn", "people.com.cn"],
    "max_results": 5,
    "search_depth": "advanced",
    "include_answer": false,
    "include_raw_content": false
  }
"""
from __future__ import annotations

import logging
import re
from typing import List

import httpx

from ..config import settings
from .base import KnowledgeChunk, KnowledgeSource

logger = logging.getLogger(__name__)

# Tavily API keys 池（用完一个换下一个）
TAVILY_API_KEYS: list[str] = [k.strip() for k in settings.tavily_api_keys.split(",") if k.strip()]

# 当前使用的 key 索引（用完/失败时自动切换到下一个）
_current_key_idx: int = 0

TAVILY_BASE_URL = "https://api.tavily.com"
TAVILY_SEARCH_ENDPOINT = "/search"
TAVILY_TIMEOUT = 30.0


def _get_next_key() -> str | None:
    """获取当前 API key。如果当前 key 用尽，切换到下一个。

    返回 None 表示所有 key 都用完了。
    """
    global _current_key_idx
    if _current_key_idx >= len(TAVILY_API_KEYS):
        return None
    return TAVILY_API_KEYS[_current_key_idx]


def _rotate_key() -> str | None:
    """切换到下一个 API key。返回新 key 或 None（全部用完）。"""
    global _current_key_idx
    _current_key_idx += 1
    if _current_key_idx >= len(TAVILY_API_KEYS):
        logger.error("所有 Tavily API keys 已用完！")
        return None
    logger.warning("切换到 Tavily API key #%d", _current_key_idx + 1)
    return TAVILY_API_KEYS[_current_key_idx]


async def _tavily_search(
    client: httpx.AsyncClient,
    query: str,
    api_key: str,
    *,
    include_domains: list[str] | None = None,
    max_results: int = 8,
    search_depth: str = "advanced",
) -> dict | None:
    """调用 Tavily Search API。

    Args:
        query: 搜索词
        api_key: Tavily API key
        include_domains: 限定搜索的域名（如 ["12371.cn", "people.com.cn"]）
        max_results: 最大返回结果数
        search_depth: "basic" 或 "advanced"（advanced 返回更详细内容，消耗2 credits）

    Returns:
        Tavily API 返回的 JSON dict，失败返回 None。
    """
    payload = {
        "query": query,
        "topic": "general",
        "max_results": max_results,
        "search_depth": search_depth,
        "include_answer": False,  # 不要 LLM 合成答案，我们用自己的模型
        "include_raw_content": False,  # 不要 raw content，content 字段已经够用
    }
    if include_domains:
        payload["include_domains"] = include_domains

    try:
        resp = await client.post(
            f"{TAVILY_BASE_URL}{TAVILY_SEARCH_ENDPOINT}",
            json=payload,
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {api_key}",
            },
            timeout=TAVILY_TIMEOUT,
        )
        if resp.status_code == 401:
            logger.warning("Tavily API key 无效或已过期")
            return None
        if resp.status_code == 429:
            logger.warning("Tavily API 限流（429）")
            return None
        if resp.status_code != 200:
            logger.warning("Tavily API 返回 %s: %s", resp.status_code, resp.text[:200])
            return None
        return resp.json()
    except Exception as e:
        logger.warning("Tavily API 调用失败: %s", e)
        return None


def _is_homepage(url: str) -> bool:
    """判断是否是网站首页（根路径），首页通常只有导航栏无实质内容。"""
    try:
        from urllib.parse import urlparse
        parsed = urlparse(url)
        path = parsed.path.strip("/")
        if not path or path.lower() in ("index.html", "index.htm", "index.php", "default.html"):
            return True
        return False
    except Exception:
        return False


async def search(
    query: str,
    *,
    top_k: int | None = None,
    keywords: list[str] | None = None,
) -> List[KnowledgeChunk]:
    """使用 Tavily API 在白名单域名内搜索。

    流程：
      1. 构造搜索词（用语义关键词组合，不用整个用户问题）
      2. 调 Tavily Search API，限定 include_domains 为 12371.cn / people.com.cn
      3. 一个 key 失败自动切换到下一个
      4. 过滤首页，只保留具体文章页
      5. 把 Tavily 返回的 content 作为 KnowledgeChunk.content

    Args:
        query: 原始用户问题
        top_k: 最大返回条数
        keywords: 语义关键词（DeepSeek 生成），用于构造更好的搜索词
    """
    max_pages = top_k or settings.web_search_max_pages
    chunks: list[KnowledgeChunk] = []

    # 构造搜索词：用语义关键词组合，不用整个用户问题
    if keywords:
        # 取前 3 个最相关的关键词，用空格组合（Tavily 会做语义匹配）
        search_terms = [kw for kw in keywords[:3] if isinstance(kw, str) and 2 <= len(kw) <= 15]
        combined_query = " ".join(search_terms) if search_terms else query[:20]
    else:
        # fallback: jieba 分词
        try:
            import jieba.analyse
            kws = jieba.analyse.extract_tags(query, topK=3)
            combined_query = " ".join(kws) if kws else query[:20]
        except ImportError:
            combined_query = query[:20]

    logger.info("Tavily 搜索词: %s (原始 query: %s)", combined_query, query[:40])

    # 白名单域名
    include_domains = settings.web_search_domains_list  # ["12371.cn", "people.com.cn"]

    async with httpx.AsyncClient() as client:
        api_key = _get_next_key()
        if not api_key:
            logger.error("没有可用的 Tavily API key")
            return []

        # 尝试所有 key，直到成功或全部用完
        max_retries = len(TAVILY_API_KEYS)
        for attempt in range(max_retries):
            if not api_key:
                break

            logger.info("Tavily 搜索 (key #%d): %s", _current_key_idx + 1, combined_query[:40])
            result = await _tavily_search(
                client,
                combined_query,
                api_key,
                include_domains=include_domains,
                max_results=max_pages * 2,  # 多取一些，过滤首页后可能不够
                search_depth="advanced",
            )

            if result is None:
                # 当前 key 失败，切换到下一个
                api_key = _rotate_key()
                continue

            # 解析结果
            results_list = result.get("results", [])
            logger.info("Tavily 返回 %d 条结果", len(results_list))

            for r in results_list:
                url = r.get("url", "")
                title = r.get("title", "")
                content = r.get("content", "")

                # 跳过首页
                if _is_homepage(url):
                    continue

                # 跳过空内容
                if not content or len(content) < 50:
                    continue

                chunks.append(
                    KnowledgeChunk(
                        source=KnowledgeSource.WEB,
                        title=title,
                        content=content,
                        url=url,
                    )
                )
                logger.info("Tavily 命中: %s (%d 字)", title[:30], len(content))

                if len(chunks) >= max_pages:
                    break

            if chunks:
                break  # 成功获取结果，退出重试循环

            # 没拿到结果但 API 调用成功，可能就是真的没搜到
            # 不切换 key，直接退出
            logger.warning("Tavily 搜索成功但无结果（可能关键词不匹配）")
            break

    logger.info("Tavily 搜索完成: query=%s, 命中 %d 条", query[:30], len(chunks))
    return chunks
