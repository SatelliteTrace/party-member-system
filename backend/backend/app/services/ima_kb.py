"""IMA 知识库检索：通过 IMA OpenAPI 检索知识库内容。

对齐真实 IMA OpenAPI（https://ima.qq.com）：
  - 鉴权：HTTP header X-Client-Id + X-Api-Key
  - 所有请求：HTTP POST + JSON Body
  - Base URL：https://ima.qq.com

核心接口：
  - search_knowledge_base：按名称搜索知识库列表（找 kb_id）
  - search_knowledge：在指定知识库内搜索内容（返回 media_id + highlight_content）
  - get_media_info：按 media_id 获取原文 URL
  - get_knowledge_base：获取知识库详情
  - get_knowledge_list：浏览知识库内容

RAG 检索流程：
  1. search_knowledge 拿到匹配的 media_id 列表（含高亮摘要）
  2. 对 top-N 个结果调 get_media_info 拿到原文 URL
  3. 用 httpx 抓取原文片段（截断到 max_chars）
  4. 拼成 KnowledgeChunk 返回给 RAG 编排器
"""
from __future__ import annotations

import logging
from typing import Any

import httpx

from ..config import settings
from .base import KnowledgeChunk, KnowledgeSource

logger = logging.getLogger(__name__)

IMA_BASE = "https://ima.qq.com"
WIKI_V1 = "/openapi/wiki/v1"


def _headers(client_id: str | None = None, api_key: str | None = None) -> dict[str, str]:
    """构造请求头。优先用传入的凭证，否则用 settings 中的。

    IMA OpenAPI 鉴权 header（来自官方 ima_api.cjs 源码）：
      - ima-openapi-clientid
      - ima-openapi-apikey
      - ima-openapi-ctx (skill_version=1.1.7)
    """
    cid = (client_id or settings.ima_client_id).strip()
    key = (api_key or settings.ima_api_key).strip()
    return {
        "ima-openapi-clientid": cid,
        "ima-openapi-apikey": key,
        "ima-openapi-ctx": "skill_version=1.1.7",
        "Content-Type": "application/json",
    }


def is_configured() -> bool:
    return bool(settings.ima_client_id and settings.ima_api_key)


async def _post(
    path: str,
    payload: dict,
    *,
    client_id: str | None = None,
    api_key: str | None = None,
    timeout: float = 30.0,
) -> dict | None:
    """统一 POST 调用。返回 data 字段（dict）；失败返回 None 并记录日志。"""
    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            resp = await client.post(
                f"{IMA_BASE}{path}",
                headers=_headers(client_id, api_key),
                json=payload,
            )
            if resp.status_code != 200:
                logger.error("IMA %s HTTP %s: %s", path, resp.status_code, resp.text[:200])
                # 尝试解析错误信息
                try:
                    err_data = resp.json()
                    return {"_error": err_data.get("msg", f"HTTP {resp.status_code}"), "_code": err_data.get("code", resp.status_code)}
                except Exception:
                    return {"_error": f"HTTP {resp.status_code}", "_code": resp.status_code}
            data = resp.json()
            if data.get("code") != 0:
                logger.error("IMA %s 业务错误: code=%s msg=%s", path, data.get("code"), data.get("msg"))
                # 把错误信息也带出去，方便上层显示给用户
                return {"_error": data.get("msg", "未知错误"), "_code": data.get("code")}
            return data.get("data", {})
    except Exception as e:
        # HTTP protocol errors can include the secret header value in their text.
        logger.error("IMA %s 调用异常 (%s)", path, type(e).__name__)
        return None


# ===== 知识库列表相关 =====

async def search_knowledge_bases(
    query: str = "",
    *,
    limit: int = 20,
    client_id: str | None = None,
    api_key: str | None = None,
) -> list[dict] | dict:
    """按名称搜索知识库。query 为空时返回用户所有知识库。

    返回：[{"id":..., "name":..., "cover_url":...}, ...]
    若认证失败，返回 {"_error": "...", "_code": ...}
    """
    data = await _post(
        f"{WIKI_V1}/search_knowledge_base",
        {"query": query, "cursor": "", "limit": min(max(limit, 1), 20)},
        client_id=client_id,
        api_key=api_key,
    )
    if not data:
        return []
    if isinstance(data, dict) and data.get("_error"):
        return data
    return data.get("info_list", [])


async def get_knowledge_base_info(
    kb_id: str,
    *,
    client_id: str | None = None,
    api_key: str | None = None,
) -> dict | None:
    """获取知识库详情。"""
    data = await _post(
        f"{WIKI_V1}/get_knowledge_base",
        {"ids": [kb_id]},
        client_id=client_id,
        api_key=api_key,
    )
    if not data:
        return None
    items = data.get("info_list") or data.get("list") or []
    return items[0] if items else None


# ===== 内容搜索 =====

async def search_knowledge(
    query: str,
    kb_id: str,
    *,
    cursor: str = "",
    client_id: str | None = None,
    api_key: str | None = None,
) -> dict:
    """在指定知识库内搜索内容。

    返回原始 data：
      {
        "info_list": [
          {"media_id":..., "title":..., "parent_folder_id":..., "highlight_content":...},
          ...
        ],
        "is_end": bool,
        "next_cursor": str
      }
    """
    return await _post(
        f"{WIKI_V1}/search_knowledge",
        {"query": query, "knowledge_base_id": kb_id, "cursor": cursor},
        client_id=client_id,
        api_key=api_key,
    ) or {"info_list": [], "is_end": True}


async def get_media_info(
    media_id: str,
    *,
    client_id: str | None = None,
    api_key: str | None = None,
) -> dict | None:
    """按 media_id 获取媒体详情（含原文 URL）。

    返回示例：
      {
        "media_type": 1,
        "url_info": {"url": "https://...", "headers": {...}},
        "notebook_ext_info": {"notebook_id": "..."},  # 仅笔记类型
        ...
      }
    """
    return await _post(
        f"{WIKI_V1}/get_media_info",
        {"media_id": media_id},
        client_id=client_id,
        api_key=api_key,
    )


async def _fetch_url_text(
    url: str,
    headers: dict | None = None,
    max_chars: int = 3000,
    filename_hint: str = "",
) -> str:
    """抓取 URL 原文，截断到 max_chars。

    支持文本（HTML/纯文本）和二进制文档（PDF/Word/Excel/PPT）。
    根据实际 Content-Type 选择解析器。
    """
    try:
        async with httpx.AsyncClient(timeout=60, follow_redirects=True) as client:
            resp = await client.get(url, headers=headers or {})
            if resp.status_code != 200:
                logger.warning("IMA 原文抓取失败 %s: HTTP %s", url[:80], resp.status_code)
                return ""

            content_type = resp.headers.get("content-type", "").lower()
            data = resp.content

            # PDF
            if "pdf" in content_type or filename_hint.lower().endswith(".pdf"):
                logger.info("IMA 原文类型: PDF, %d bytes", len(data))
                return _parse_binary_content(data, ".pdf", max_chars)

            # Office XML (xlsx/pptx/docx) - 通过 content-type 或文件名判断
            if "spreadsheet" in content_type or filename_hint.lower().endswith((".xlsx", ".xls")):
                logger.info("IMA 原文类型: Excel, %d bytes", len(data))
                return _parse_binary_content(data, ".xlsx", max_chars)

            if "presentation" in content_type or filename_hint.lower().endswith((".pptx", ".ppt")):
                logger.info("IMA 原文类型: PPT, %d bytes", len(data))
                return _parse_binary_content(data, ".pptx", max_chars)

            if "word" in content_type or "officedocument.wordprocessingml" in content_type or filename_hint.lower().endswith((".docx", ".doc")):
                logger.info("IMA 原文类型: Word, %d bytes", len(data))
                return _parse_binary_content(data, ".docx", max_chars)

            # 纯文本/HTML
            logger.info("IMA 原文类型: text/html, content-type=%s", content_type)
            text = resp.text
            import re
            text = re.sub(r"<script[^>]*>.*?</script>", "", text, flags=re.DOTALL | re.IGNORECASE)
            text = re.sub(r"<style[^>]*>.*?</style>", "", text, flags=re.DOTALL | re.IGNORECASE)
            text = re.sub(r"<[^>]+>", " ", text)
            text = re.sub(r"\s+", " ", text).strip()
            return text[:max_chars]
    except Exception as e:
        logger.warning("抓取 IMA 原文失败 %s: %s", url[:80], e)
        return ""


def _parse_binary_content(data: bytes, ext: str, max_chars: int) -> str:
    """把二进制文件内容（PDF/Word/Excel/PPT）解析为文本。

    根据文件扩展名和实际内容类型选择解析器。
    """
    import tempfile
    import os
    from . import file_parser

    # 用临时文件保存
    try:
        with tempfile.NamedTemporaryFile(suffix=ext, delete=False) as tmp:
            tmp.write(data)
            tmp_path = tmp.name

        text = ""

        if ext == ".pdf":
            text = file_parser.parse_pdf(tmp_path)

        elif ext in (".docx", ".doc"):
            # 可能实际是 xlsx/pptx（IMA 返回的 title 扩展名可能不准）
            # 先尝试 docx，失败则尝试 xlsx/pptx
            try:
                text = file_parser.parse_docx(tmp_path)
            except Exception:
                # 尝试作为 Excel 解析
                text = _parse_office_xml(tmp_path, max_chars)

        elif ext in (".xlsx", ".xls"):
            text = _parse_office_xml(tmp_path, max_chars)

        elif ext in (".pptx", ".ppt"):
            text = _parse_office_xml(tmp_path, max_chars)

        elif ext in (".txt", ".md"):
            text = file_parser.parse_text(tmp_path)

        os.unlink(tmp_path)
        return text[:max_chars] if text else ""

    except Exception as e:
        logger.warning("解析 IMA 二进制文档失败 (%s): %s", ext, e)
        # 清理临时文件
        try:
            if 'tmp_path' in locals() and os.path.exists(tmp_path):
                os.unlink(tmp_path)
        except Exception:
            pass
        return ""


def _parse_office_xml(path: str, max_chars: int) -> str:
    """解析 Office XML 格式（xlsx/pptx/docx）为纯文本。

    Office XML 本质是 zip 包，内部 xml 文件包含文本内容。
    这里用 openpyxl/python-pptx 优先，没有则用 zipfile 粗暴提取。
    """
    import os

    # 判断实际类型
    try:
        import zipfile
        with zipfile.ZipFile(path) as zf:
            names = zf.namelist()
            # PPTX
            if any("ppt/slides/slide" in n for n in names):
                return _extract_pptx_text(path, max_chars)
            # XLSX
            elif any("xl/sharedStrings.xml" in n or "xl/worksheets" in n for n in names):
                return _extract_xlsx_text(path, max_chars)
            # DOCX
            elif any("word/document.xml" in n for n in names):
                return _extract_docx_text(path, max_chars)
    except Exception as e:
        logger.warning("Office XML 解析失败: %s", e)

    return ""


def _extract_pptx_text(path: str, max_chars: int) -> str:
    """提取 PPTX 文本。"""
    try:
        from pptx import Presentation
        prs = Presentation(path)
        texts = []
        for slide in prs.slides:
            for shape in slide.shapes:
                if shape.has_text_frame:
                    for para in shape.text_frame.paragraphs:
                        line = "".join(run.text for run in para.runs if run.text)
                        if line.strip():
                            texts.append(line.strip())
        return "\n".join(texts)[:max_chars]
    except ImportError:
        # 没装 python-pptx，用 zipfile 粗暴提取
        return _extract_xml_raw(path, "ppt/slides/slide", max_chars)
    except Exception as e:
        logger.warning("PPTX 解析失败: %s", e)
        return ""


def _extract_xlsx_text(path: str, max_chars: int) -> str:
    """提取 XLSX 文本。"""
    try:
        from openpyxl import load_workbook
        wb = load_workbook(path, read_only=True, data_only=True)
        texts = []
        for ws in wb.worksheets:
            for row in ws.iter_rows(max_row=100, values_only=True):
                for cell in row:
                    if cell is not None and str(cell).strip():
                        texts.append(str(cell).strip())
                        if len(texts) > 500:
                            break
        wb.close()
        return "\n".join(texts)[:max_chars]
    except ImportError:
        return _extract_xml_raw(path, "xl/sharedStrings.xml", max_chars)
    except Exception as e:
        logger.warning("XLSX 解析失败: %s", e)
        return ""


def _extract_docx_text(path: str, max_chars: int) -> str:
    """提取 DOCX 文本（不依赖 python-docx 的 Document 判断）。"""
    try:
        import zipfile
        import xml.etree.ElementTree as ET
        with zipfile.ZipFile(path) as zf:
            with zf.open("word/document.xml") as f:
                tree = ET.parse(f)
                root = tree.getroot()
                # 提取所有 w:t 标签的文本
                ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
                texts = []
                for t in root.iter("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}t"):
                    if t.text:
                        texts.append(t.text)
                return "".join(texts)[:max_chars]
    except Exception as e:
        logger.warning("DOCX XML 解析失败: %s", e)
        return ""


def _extract_xml_raw(path: str, prefix: str, max_chars: int) -> str:
    """用 zipfile 粗暴提取 Office XML 中的文本。"""
    import zipfile
    import re
    try:
        texts = []
        with zipfile.ZipFile(path) as zf:
            for name in zf.namelist():
                if prefix in name and name.endswith(".xml"):
                    content = zf.read(name).decode("utf-8", errors="ignore")
                    # 去掉 XML 标签，只留文本
                    text = re.sub(r"<[^>]+>", " ", content)
                    text = re.sub(r"\s+", " ", text).strip()
                    if text:
                        texts.append(text)
        return " ".join(texts)[:max_chars]
    except Exception as e:
        logger.warning("XML 粗暴提取失败: %s", e)
        return ""


# ===== RAG 主入口 =====

async def search(
    query: str,
    *,
    top_k: int = 5,
    kb_id: str | None = None,
    client_id: str | None = None,
    api_key: str | None = None,
    fetch_full_text: bool = True,
) -> list[KnowledgeChunk]:
    """在 IMA 知识库中检索，返回 KnowledgeChunk 列表。

    流程：
      1. 用 search_knowledge 拿到匹配的 media_id 列表（含 highlight_content）
      2. 对 top_k 个结果调 get_media_info 拿原文 URL（可选）
      3. 抓取原文片段，拼成 KnowledgeChunk

    若未配置凭证或未指定 kb_id 则返回空列表。
    """
    cid = client_id or settings.ima_client_id
    key = api_key or settings.ima_api_key
    if not (cid and key):
        logger.warning("IMA 未配置凭证，跳过检索")
        return []

    target_kb = kb_id or settings.ima_kb_id
    if not target_kb:
        logger.warning("IMA 未指定知识库 ID，跳过检索")
        return []

    # 1. 搜索
    search_result = await search_knowledge(query, target_kb, client_id=cid, api_key=key)

    # 检查是否返回了错误
    if isinstance(search_result, dict) and search_result.get("_error"):
        logger.error("IMA 搜索失败: %s", search_result["_error"])
        return []

    items = search_result.get("info_list", []) if isinstance(search_result, dict) else []
    if not items:
        logger.info("IMA 搜索无结果: query=%s kb=%s", query[:30], target_kb)
        return []

    # 2. 过滤掉文件夹（media_id 以 folder_ 开头），只取文件
    file_items = [item for item in items if not item.get("media_id", "").startswith("folder_")]
    if not file_items:
        # 如果全是文件夹，用文件夹标题作为上下文
        logger.info("IMA 搜索结果全是文件夹: %s", [i.get("title") for i in items[:3]])
        file_items = items  # 退而求其次用文件夹

    top_items = file_items[:top_k]

    # 3. 对每个结果获取原文
    chunks: list[KnowledgeChunk] = []
    for item in top_items:
        media_id = item.get("media_id", "")
        title = item.get("title", "IMA 文档")
        highlight = item.get("highlight_content", "")

        content = highlight  # 默认用高亮摘要
        url = None

        if fetch_full_text and media_id and not media_id.startswith("folder_"):
            media_info = await get_media_info(media_id, client_id=cid, api_key=key)
            if media_info and not media_info.get("_error"):
                url_info = media_info.get("url_info") or {}
                raw_url = url_info.get("url")
                url_headers = url_info.get("headers")
                if raw_url:
                    url = raw_url
                    # 抓取原文（支持 PDF/Word 等二进制格式）
                    # 增大抓取量到 8000 字符，提升答案覆盖率（IMA 客户端能回答是因为注入全文）
                    full_text = await _fetch_url_text(
                        raw_url, url_headers, max_chars=8000,
                        filename_hint=title,
                    )
                    if full_text and len(full_text) > len(highlight):
                        content = full_text

        # 如果 highlight 和 content 都空，至少用标题
        if not content and not highlight:
            content = f"文档标题：{title}"

        chunks.append(
            KnowledgeChunk(
                source=KnowledgeSource.IMA,
                title=title,
                content=content or highlight or f"文档标题：{title}",
                url=url,
            )
        )

    logger.info("IMA 检索完成: query=%s 命中 %d 条，取 top %d", query[:30], len(items), len(chunks))
    return chunks


# ===== 兼容旧代码 =====

async def list_knowledge_bases(
    *,
    client_id: str | None = None,
    api_key: str | None = None,
) -> list[dict]:
    """列出用户所有知识库（query 传空字符串）。"""
    return await search_knowledge_bases("", client_id=client_id, api_key=api_key)
