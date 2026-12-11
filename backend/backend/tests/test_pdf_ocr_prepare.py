import asyncio
import hashlib
from io import BytesIO
from pathlib import Path

import fitz
import pytest
from PIL import Image
from app.services.pdf_ocr_prepare import prepare_pdf
from app.services import paddle_ocr


def make_scan(path, *, width=3000, height=2100, rotation=0):
    image = Image.new('RGB', (width, height), 'white')
    image.paste('red', (0, 0, width//2, height))
    image.paste('blue', (width//2, 0, width, height))
    buffer = BytesIO(); image.save(buffer, format='PNG')
    with fitz.open() as doc:
        page = doc.new_page(width=width/4, height=height/4)
        page.insert_image(page.rect, stream=buffer.getvalue())
        page.set_rotation(rotation)
        doc.save(path)


def test_split_preserves_source_resolution_and_order(tmp_path):
    source = tmp_path/'source.pdf'; make_scan(source)
    before = hashlib.sha256(source.read_bytes()).digest()
    target, labels, notes = prepare_pdf(str(source), str(tmp_path))
    assert labels == ['原PDF第1页左半页', '原PDF第1页右半页']
    assert len(notes) == 1
    assert hashlib.sha256(source.read_bytes()).digest() == before
    with fitz.open(target) as out:
        assert len(out) == 2
        for index, expected in enumerate([(255,0,0), (0,0,255)]):
            pix = out[index].get_pixmap()
            assert pix.pixel(pix.width//2, pix.height//2) == expected
            assert out[index].get_images()[0][2:4] == (3000,2100)


@pytest.mark.parametrize('width,height,enabled', [(1800,1200,True),(3000,4200,True),(3000,2100,False)])
def test_small_portrait_or_disabled_not_split(tmp_path,width,height,enabled):
    source = tmp_path/'source.pdf'; make_scan(source,width=width,height=height)
    target,labels,notes = prepare_pdf(str(source),str(tmp_path),enabled=enabled)
    assert target == str(source) and len(labels) == 1 and not notes


def test_rotation_uses_display_left_right(tmp_path):
    source = tmp_path/'source.pdf'; make_scan(source,width=2100,height=3000,rotation=90)
    target,labels,notes = prepare_pdf(str(source),str(tmp_path))
    assert len(labels) == 2
    with fitz.open(source) as original, fitz.open(target) as result:
        pix = original[0].get_pixmap()
        for i,page in enumerate(result):
            actual = page.get_pixmap()
            for y in [.25,.75]:
                assert actual.pixel(actual.width//2,int(actual.height*y)) == pix.pixel(int(pix.width*(.25+i*.5)),int(pix.height*y))


def test_processed_limit_fails_without_truncation(tmp_path):
    source=tmp_path/'source.pdf';make_scan(source)
    with pytest.raises(ValueError,match='不会截断'):
        prepare_pdf(str(source),str(tmp_path),max_output_pages=1)


def test_mapping_and_warning_does_not_trigger_name_gate(tmp_path,monkeypatch):
    source=tmp_path/'source.pdf';make_scan(source)
    monkeypatch.setattr(paddle_ocr.settings,'paddleocr_access_token','fake')
    monkeypatch.setattr(paddle_ocr.settings,'paddleocr_split_spreads',True)
    captured=[]
    async def fake(path,token,labels):
        assert labels == ['原PDF第1页左半页','原PDF第1页右半页']
        assert Path(path).exists()
        captured.append(path)
        return '已识别全文', ['OCR需核对']
    monkeypatch.setattr(paddle_ocr,'_extract_prepared',fake)
    text,warnings=asyncio.run(paddle_ocr.extract(str(source)))
    assert len(warnings)==1 and '共提交2页' in warnings[0]
    assert not Path(captured[0]).exists()


def test_temp_copy_cleaned_on_api_failure(tmp_path,monkeypatch):
    source=tmp_path/'source.pdf';make_scan(source)
    monkeypatch.setattr(paddle_ocr.settings,'paddleocr_access_token','fake')
    monkeypatch.setattr(paddle_ocr.settings,'paddleocr_split_spreads',True)
    captured=[]
    async def fail(path,*args):
        captured.append(path)
        raise ValueError('模拟远程失败')
    monkeypatch.setattr(paddle_ocr,'_extract_prepared',fail)
    with pytest.raises(ValueError,match='模拟远程失败'):
        asyncio.run(paddle_ocr.extract(str(source)))
    assert not Path(captured[0]).exists()
