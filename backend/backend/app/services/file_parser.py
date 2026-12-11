"""文件解析：把上传的 PDF / Word / TXT / 图片 解析为文本。

图片当前返回占位描述（如需 OCR 可接入 paddleocr / 腾讯云 OCR）。
"""
from __future__ import annotations

import logging
from pathlib import Path

logger = logging.getLogger(__name__)


def detect_file_type(filename: str, mime: str = "") -> str:
    ext = Path(filename).suffix.lower()
    mapping = {
        ".pdf": "pdf",
        ".docx": "docx",
        ".doc": "doc",
        ".txt": "txt",
        ".md": "markdown",
        ".png": "image",
        ".jpg": "image",
        ".jpeg": "image",
        ".gif": "image",
        ".webp": "image",
    }
    return mapping.get(ext, "unknown")


def parse_pdf(path: str) -> str:
    try:
        from pypdf import PdfReader
    except ImportError:
        return "[pypdf 未安装，无法解析 PDF]"
    try:
        reader = PdfReader(path)
        texts = []
        for page in reader.pages:
            texts.append(page.extract_text() or "")
        return "\n".join(texts).strip()
    except Exception as e:
        logger.exception("PDF 解析失败: %s", e)
        return f"[PDF 解析失败: {e}]"


def parse_docx(path: str) -> str:
    try:
        from docx import Document
    except ImportError:
        return "[python-docx 未安装，无法解析 Word]"
    try:
        doc = Document(path)
        return "\n".join(p.text for p in doc.paragraphs if p.text.strip())
    except Exception as e:
        logger.exception("Word 解析失败: %s", e)
        return f"[Word 解析失败: {e}]"


def parse_text(path: str) -> str:
    for enc in ("utf-8", "gbk", "gb2312", "latin-1"):
        try:
            return Path(path).read_text(encoding=enc)
        except UnicodeDecodeError:
            continue
    return "[文本编码无法识别]"


def parse_image(path: str) -> str:
    """图片解析：返回占位说明。

    接入 OCR 示例（需安装 paddleocr）：
        from paddleocr import PaddleOCR
        ocr = PaddleOCR(use_angle_cls=True, lang='ch')
        result = ocr.ocr(path, cls=True)
        return "\n".join(line[1][0] for block in result for line in block)
    """
    return "[用户上传的图片，如需分析图片内容请在对话中说明]"


def parse_file(path: str, file_type: str) -> str:
    """统一入口。"""
    try:
        if file_type == "pdf":
            return parse_pdf(path)
        if file_type in ("docx", "doc"):
            return parse_docx(path)
        if file_type in ("txt", "markdown"):
            return parse_text(path)
        if file_type == "image":
            return parse_image(path)
        return f"[不支持的文件类型: {file_type}]"
    except Exception as e:
        logger.exception("文件解析异常: %s", e)
        return f"[文件解析异常: {e}]"


async def parse_uploaded_document(path: str, file_type: str) -> str:
    """Shared OCR route for chat attachments; don't pretend scanned PDFs are empty text."""
    import asyncio
    from ..config import settings
    if file_type in {'pdf', 'image'}:
        if settings.document_ocr_provider != 'paddleocr':
            # Legacy chat attachment handling; review has its own Flash vision path.
            return '' if file_type == 'image' else await asyncio.to_thread(parse_file, path, file_type)
        from .paddle_ocr import extract
        text, _ = await extract(path)
        return text
    return await asyncio.to_thread(parse_file, path, file_type)
