"""Bounded original-page rereading. Never sends suggested corrections to OCR."""
from __future__ import annotations
import asyncio
import re
import tempfile
from pathlib import Path
from . import paddle_ocr
from ..config import settings


def compact(text):
    return ''.join(c for c in text if c.isalnum())


def page_numbers(blocks):
    result = set()
    for block in blocks:
        match = re.search(r'(?:PDF|文件)第(\d+)页', block.get('page', ''))
        if match:
            result.add(int(match[1]))
    return sorted(result)


def render_page(source, number, directory):
    import fitz
    with fitz.open(source) as document:
        if not 1 <= number <= len(document):
            raise ValueError('复识别页码越界')
        page = document[number-1]
        # Render original appearance; no generative restoration or character rewriting.
        scale = min(3.0, 3500 / max(page.rect.width, page.rect.height))
        pix = page.get_pixmap(matrix=fitz.Matrix(scale, scale), alpha=False)
        target = Path(directory) / f'page-{number}.png'
        pix.save(target)
        return str(target)


class PageRechecker:
    def __init__(self, source):
        self.source = source
        self.pages = {}
        self.audit = []

    async def read(self, number):
        if number in self.pages:
            return self.pages[number]
        if len(self.pages) >= settings.ocr_recheck_max_pages:
            return None
        self.pages[number] = None
        try:
            async with paddle_ocr._slots:
                with tempfile.TemporaryDirectory(prefix='ocr-recheck-') as directory:
                    target = await asyncio.to_thread(render_page, self.source, number, directory)
                    text, _ = await paddle_ocr._extract_prepared(
                        target, settings.paddleocr_access_token.strip(), [f'原PDF第{number}页'])
            self.pages[number] = text
            self.audit.append({'page': number, 'status': 'read', 'transcript': text,
                               'method': 'paddleocr_original_page_reread',
                               'independent_engine': False})
        except Exception:
            self.audit.append({'page': number, 'status': 'unavailable'})
        return self.pages[number]

    async def __call__(self, finding, blocks):
        numbers = page_numbers(blocks)
        if not numbers:
            return {'status': 'unavailable', 'reason': '无法定位原页'}
        readings = [await self.read(n) for n in numbers]
        if any(r is None for r in readings):
            return {'status': 'unavailable', 'pages': numbers}
        text = '\n'.join(readings)
        quote = finding['quote']
        # Timeline findings join two verbatim quotes with a separator.
        pieces = quote.split('；') if finding['task'] == 'timeline' else [quote]
        matched = all(compact(p) in compact(text) for p in pieces if compact(p))
        term = finding.get('term', '')
        # Finding a supposedly absent term anywhere on the relevant pages is a
        # conservative conflict; it must not be silently inserted into the transcript.
        missing_conflict = finding.get('kind') == 'missing' and term and compact(term) in compact(text)
        return {'status': 'consistent' if matched and not missing_conflict else 'disagreement',
                'pages': numbers, 'independent_engine': False,
                'missing_term_seen': bool(missing_conflict)}

    async def check_dates(self, transcript):
        from .review_pipeline import make_blocks
        for block in make_blocks(transcript):
            dates = re.findall(r'\d{4}\s*年\s*\d{1,2}\s*月(?:\s*\d{1,2}\s*日)?', block['text'])
            if not dates:
                continue
            for number in page_numbers([block]):
                second = await self.read(number)
                self.audit.append({'page': number, 'status': 'date_comparison',
                    'dates': [{'original': d, 'repeated': None if second is None else compact(d) in compact(second)} for d in dates]})
