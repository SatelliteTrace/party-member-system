"""Bounded PaddleOCR hosted job client; no credentials or signed URLs in logs."""
from __future__ import annotations
import asyncio
import json
import re
import time
import tempfile
from pathlib import Path
from urllib.parse import urlsplit
import httpx
from bs4 import BeautifulSoup
from ..config import settings

ENDPOINT = 'https://paddleocr.aistudio-app.com/api/v2/ocr/jobs'
_slots = asyncio.Semaphore(2)


def parse_result(text: str, expected_pages: int, page_labels: list[str] | None = None) -> tuple[str, list[str]]:
    pages = []
    for line in text.splitlines():
        if not line.strip():
            continue
        for page in json.loads(line)['result']['layoutParsingResults']:
            raw = page['markdown']['text']
            # Preserve table cell boundaries, but never load returned images/scripts.
            soup = BeautifulSoup(raw.replace('\\n', '\n'), 'html.parser')
            for tag in soup(['script', 'style', 'img']):
                tag.decompose()
            # Keep cells in the same row together; don't collapse approval columns.
            for row in soup.find_all('tr'):
                cells = row.find_all(['td', 'th'], recursive=False)
                row.replace_with('\n' + ' | '.join(c.get_text(' ', strip=True) for c in cells) + '\n')
            content = soup.get_text('\n', strip=True)
            pages.append(content)
    if len(pages) != expected_pages:
        raise ValueError(f'OCR返回{len(pages)}页，原文{expected_pages}页；为防止漏页，已停止审核')
    if not any(p.strip() for p in pages):
        raise ValueError('OCR未返回可识别文字')
    if page_labels is not None and len(page_labels) != expected_pages:
        raise ValueError('OCR页码映射数量不匹配')
    labels = page_labels or [f'PDF第{i+1}页' for i in range(expected_pages)]
    transcript = '\n\n'.join(f'--- {labels[i-1]} ---\n{p or "[本页未识别到文字，需核对原图]"}' for i,p in enumerate(pages,1))
    warnings = ['本文字稿由PaddleOCR整页识别；手写内容和印章文字可能存在识别误差。']
    # Strip presentation markup only in a matching copy; preserve the actual transcript verbatim.
    matching_text = re.sub(r'\\(?:underline|text|mathrm|mathbf)\s*', '', transcript)
    matching_text = re.sub(r'[$_{}]', '', matching_text)
    applicant = re.search(r'申请人姓名\s*[:：]?\s*([\u4e00-\u9fff]{2,5})', matching_text)
    if applicant:
        for number, page in enumerate(pages,1):
            for match in re.finditer(r'批准\s*([\u4e00-\u9fff]{2,5})\s*同志', page):
                if match[1] != applicant[1]:
                    warnings.append(f'{labels[number-1]}审批栏OCR姓名“{match[1]}”与申请人姓名OCR“{applicant[1]}”不一致，可能为识别错误；必须核对原图，不据此判定材料错误。')
    return transcript, warnings


async def extract(file_path: str) -> tuple[str, list[str]]:
    token = settings.paddleocr_access_token.strip()
    if not token:
        raise ValueError('未配置 PaddleOCR 访问令牌；未自动回退至其他OCR')
    async with _slots:
        from .pdf_ocr_prepare import prepare_pdf
        with tempfile.TemporaryDirectory(prefix='paddle-ocr-') as directory:
            prepared, labels, notes = await asyncio.to_thread(
                prepare_pdf, file_path, directory,
                enabled=settings.paddleocr_split_spreads,
                min_width_px=settings.paddleocr_split_min_width_px,
                min_ratio=settings.paddleocr_split_min_ratio,
                max_source_pages=settings.pdf_vision_max_pages,
                max_output_pages=settings.paddleocr_max_processed_pages,
            )
            transcript, warnings = await _extract_prepared(prepared, token, labels)
            if notes:
                # This is kept for compatibility if preprocessing is explicitly enabled again.
                warnings[0] += '\nPDF预处理：' + '；'.join(notes) + f'。共提交{len(labels)}页。'
            return transcript, warnings


async def _extract_prepared(file_path: str, token: str, labels: list[str]):
        count = len(labels)
        deadline = time.monotonic() + settings.paddleocr_timeout_seconds
        headers = {'Authorization': 'bearer ' + token}
        try:
            async with httpx.AsyncClient(timeout=60, follow_redirects=False) as client:
                with Path(file_path).open('rb') as source:
                    response = await client.post(ENDPOINT, headers=headers, data={
                        'model': settings.paddleocr_model,
                        'optionalPayload': json.dumps({'useDocOrientationClassify': False, 'useDocUnwarping': False, 'useChartRecognition': False}),
                    }, files={'file': ('document'+Path(file_path).suffix, source)})
                if response.status_code != 200:
                    raise ValueError(f'PaddleOCR提交失败（HTTP {response.status_code}）')
                job = response.json()['data']['jobId']
                if not re.fullmatch(r'[A-Za-z0-9_-]+', job):
                    raise ValueError('PaddleOCR任务编号格式异常')
                while time.monotonic() < deadline:
                    response = await client.get(ENDPOINT+'/'+job, headers=headers)
                    if response.status_code != 200:
                        raise ValueError(f'PaddleOCR查询失败（HTTP {response.status_code}）')
                    data = response.json()['data']
                    if data['state'] == 'failed':
                        raise ValueError('PaddleOCR任务失败，请检查配额或文件格式')
                    if data['state'] == 'done':
                        url = data['resultUrl']['jsonUrl']
                        parsed = urlsplit(url)
                        host = parsed.hostname or ''
                        if parsed.scheme != 'https' or parsed.username or not any(host == d or host.endswith('.'+d) for d in ('bcebos.com','aistudio-app.com','baidu.com')):
                            raise ValueError('PaddleOCR返回了非预期的下载地址')
                        # A separate request without Authorization to the signed result URL.
                        buffer = bytearray()
                        async with client.stream('GET', url) as result:
                            if result.status_code != 200:
                                raise ValueError('PaddleOCR结果下载失败')
                            async for chunk in result.aiter_bytes():
                                buffer.extend(chunk)
                                if len(buffer) > 50*1024*1024:
                                    raise ValueError('OCR结果超过安全大小上限')
                        return parse_result(buffer.decode('utf-8'), count, labels)
                    if data['state'] not in ('pending','running'):
                        raise ValueError('PaddleOCR返回未知任务状态')
                    await asyncio.sleep(5)
                raise ValueError('PaddleOCR识别超时，请稍后重试')
        except httpx.HTTPError:
            raise ValueError('PaddleOCR网络请求失败，请稍后重试') from None
