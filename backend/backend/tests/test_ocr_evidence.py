import asyncio
import pytest
from app.services import ocr_evidence as e, review_pipeline as p, paddle_ocr


def test_decade_inversion_is_not_exempted():
    text = '支部决议2025年11月27日。审批2005年11月26日。'
    blocks = {b['id']: b for b in p.make_blocks(text)}
    claim = dict(earlier_block_ids=['B0001'], later_block_ids=['B0001'],
        earlier_date='2025年11月27日', earlier_quote='支部决议2025年11月27日。',
        later_date='2005年11月26日', later_quote='审批2005年11月26日。', relation='decision_before_approval')
    finding, _ = p.validate_time(claim, blocks, '入党志愿书', is_ocr=True, today='2026-12-11')
    assert finding and finding['state'] == 'pending'
    assert '晚于' in finding['message']


def test_missing_term_reappears_is_disagreement():
    checker = e.PageRechecker('unused.pdf')
    checker.pages[1] = '原文马克思列宁主义、科学发展观。'
    finding = dict(task='theory',kind='missing',quote='原文马克思列宁主义',term='科学发展观')
    result = asyncio.run(checker(finding,[{'page':'原PDF第1页'}]))
    assert result['status'] == 'disagreement'
    assert result['missing_term_seen']


def test_repeat_is_not_independent_vote():
    checker = e.PageRechecker('unused.pdf')
    checker.pages[1] = '原文理论表述。'
    result = asyncio.run(checker(dict(task='theory',kind='wording',quote='原文理论表述。'),[{'page':'原PDF第1页'}]))
    assert result['status'] == 'consistent'
    assert result['independent_engine'] is False


def test_budget_does_not_claim_verified(monkeypatch):
    monkeypatch.setattr(e.settings,'ocr_recheck_max_pages',0)
    checker=e.PageRechecker('unused.pdf')
    assert asyncio.run(checker.read(1)) is None


def test_table_rows_preserved():
    import json
    payload=json.dumps({'result':{'layoutParsingResults':[{'markdown':{'text':'<table><tr><td>出生日期</td><td>2004年12月</td></tr><tr><td>会议日期</td><td>2025年11月</td></tr></table>'}}]}})
    text,_=paddle_ocr.parse_result(payload,1)
    assert '出生日期 | 2004年12月' in text
    assert '会议日期 | 2025年11月' in text


def test_chat_pdf_uses_ocr(monkeypatch):
    from app.services import file_parser
    monkeypatch.setattr(e.settings,'document_ocr_provider','paddleocr')
    async def extract(path): return '扫描文字',[]
    monkeypatch.setattr(paddle_ocr,'extract',extract)
    assert asyncio.run(file_parser.parse_uploaded_document('scan.pdf','pdf'))=='扫描文字'


def test_confirmed_theory_survives_consistent_reread(monkeypatch):
    from test_review_pipeline import fake_assistant, reference, no_search
    from app.services import report_review
    monkeypatch.setattr(p,'ask',fake_assistant(missing=True,verifier='supported'))
    async def consistent(finding,blocks): return {'status':'consistent','independent_engine':False}
    text=reference()['S03']['text'].replace('科学发展观、','')
    result=asyncio.run(p.review(text,'入党申请书.pdf',api_key='fake',base_url='fake',is_ocr=True,
        ocr_warnings=[],theory_standards=report_review.THEORY_POINTS_20,search=no_search,ocr_recheck=consistent))
    assert result['review']['overall']=='不通过'


def test_conflicting_reread_does_not_confirm_theory(monkeypatch):
    from test_review_pipeline import fake_assistant, reference, no_search
    from app.services import report_review
    monkeypatch.setattr(p,'ask',fake_assistant(missing=True,verifier='supported'))
    async def conflict(finding,blocks): return {'status':'disagreement'}
    text=reference()['S03']['text'].replace('科学发展观、','')
    result=asyncio.run(p.review(text,'入党申请书.pdf',api_key='fake',base_url='fake',is_ocr=True,
        ocr_warnings=[],theory_standards=report_review.THEORY_POINTS_20,search=no_search,ocr_recheck=conflict))
    assert result['review']['overall']=='需修改'
    assert not result['review']['confirmed_findings']
