import asyncio,json
import pytest
from app.services import paddle_ocr, report_review

def payload(*pages):
    return '\n'.join(json.dumps({'result':{'layoutParsingResults':[{'markdown':{'text':text}}]}}) for text in pages)

def test_page_count_and_table_text():
    result,warnings=paddle_ocr.parse_result(payload('<table><tr><td>会议日期2026年6月17日</td><td>起算日期2026年6月11日</td></tr></table>'),1)
    assert '2026年6月17日' in result and '2026年6月11日' in result
    assert '<td>' not in result
    assert len(warnings)==1
    with pytest.raises(ValueError,match='漏页'):
        paddle_ocr.parse_result(payload('text'),2)

def test_names_are_not_silently_corrected():
    text,warnings=paddle_ocr.parse_result(payload('申请人姓名 李明','批准李朋同志为中共预备党员'),2)
    assert '李朋' in text
    assert len(warnings)==2 and 'PDF第2页' in warnings[1]

def test_ocr_conflict_does_not_block_v2_body_review(monkeypatch):
    from app.services import review_pipeline
    monkeypatch.setattr(report_review.settings,'review_multi_prompt_enabled',True)
    monkeypatch.setattr(report_review.settings,'document_ocr_provider','paddleocr')
    async def extract(path):
        return '申请人姓名 李明\n'+'正文。'*50, ['提示','姓名冲突']
    async def review(text,filename,**kwargs):
        assert kwargs['ocr_warnings']==['提示','姓名冲突']
        assert '李明' in text
        return {'extracted':{},'review':{'overall':'待人工复核','checks':[{'name':'正文继续审核'}]}}
    monkeypatch.setattr(paddle_ocr,'extract',extract)
    monkeypatch.setattr(review_pipeline,'review',review)
    result=asyncio.run(report_review.review_report('scan.pdf',ds_cred=('fake','https://example.com')))
    assert result['review']['overall']=='待人工复核'
    assert '李明' in result['transcript']
    assert result['review']['checks']

def test_missing_token_fails_closed(monkeypatch):
    monkeypatch.setattr(paddle_ocr.settings,'paddleocr_access_token','')
    with pytest.raises(ValueError,match='未自动回退'):
        asyncio.run(paddle_ocr.extract('missing.pdf'))

def test_paddle_transcript_is_sent_to_ds_without_rewriting(monkeypatch):
    monkeypatch.setattr(report_review.settings,'review_multi_prompt_enabled',False)
    monkeypatch.setattr(report_review.settings,'document_ocr_provider','paddleocr')
    transcript='标题：测试材料\n'+'学习内容。'*30+'\n2026年6月11日'
    async def extract(path):return transcript,['请人工核对']
    async def dates(text,**kwargs):
        assert transcript in text
        return {'has_date':True,'report_date':'2026-06-11','theory_points':[]}
    async def search(*args,**kwargs):return []
    async def review(**kwargs):
        assert transcript in kwargs['report_text']
        return {'overall':'通过','checks':[]}
    monkeypatch.setattr(paddle_ocr,'extract',extract)
    monkeypatch.setattr(report_review,'_extract_date_and_points',dates)
    monkeypatch.setattr(report_review,'_search_knowledge_for_points',search)
    monkeypatch.setattr(report_review,'_run_five_checks',review)
    result=asyncio.run(report_review.review_report('scan.pdf',ds_cred=('fake','https://example.com')))
    assert result['transcript']==transcript
    assert result['extracted']['source']=='paddleocr'
