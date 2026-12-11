import asyncio
import json

import pytest
from app.services import review_pipeline as p, review_prompts as prompts, report_review


def reference():
    return p.standards(report_review.THEORY_POINTS_20)


def candidate(text=None, term='科学发展观', expression='complete'):
    refs = reference()
    standard = refs['S03']['text']
    text = text or standard.replace('科学发展观、', '')
    blocks = p.make_blocks(text)
    blocks[0]['role'] = 'applicant'
    f = {'block_ids':['B0001'], 'quote':text, 'kind':'missing', 'rule_id':'S03',
         'expression':expression, 'term':term, 'basis_id':'S03', 'basis_quote':standard,
         'replacement':'', 'summary':'漏项'}
    return f, {b['id']:b for b in blocks}, refs


def test_already_present_cannot_be_missing():
    f, blocks, refs = candidate(reference()['S03']['text'], term='三个代表')
    item, reason = p.validate_candidate(f,'theory',blocks,refs,is_ocr=True)
    assert item is None and '已在' in reason


def test_name_only_is_not_exhaustive():
    f, blocks, refs = candidate(expression='name_only')
    assert p.validate_candidate(f,'theory',blocks,refs,is_ocr=False)[0] is None


def test_expanded_incomplete_cannot_use_partial_to_escape():
    f, blocks, refs = candidate(expression='partial')
    assert p.validate_candidate(f,'theory',blocks,refs,is_ocr=False)[0]['state'] == 'eligible'


def test_real_missing_candidate_is_not_silently_dropped():
    f,blocks,refs=candidate()
    assert p.validate_candidate(f,'theory',blocks,refs,is_ocr=False)[0]['state']=='eligible'
    assert p.validate_candidate(f,'theory',blocks,refs,is_ocr=True)[0]['state']=='eligible'


def test_theory_failure_contains_original_basis_and_full_replacement():
    f,blocks,refs=candidate()
    item,_=p.validate_candidate(f,'theory',blocks,refs,is_ocr=True)
    item['state']='confirmed'
    rendered=p.render_result([item],[],[],'入党志愿书',list(blocks.values()))
    line=rendered['checks'][1]['issues'][0]
    assert '原文：' in line and '党章原文：' in line and '建议改为：' in line
    assert refs['S03']['text'].rstrip('。') in line


def test_invented_evidence_fails():
    f,blocks,refs=candidate();f['quote']='原文不存在的句子'
    with pytest.raises(ValueError,match='不可定位'):
        p.validate_candidate(f,'theory',blocks,refs,is_ocr=False)


def test_cross_page_continuation_preserved():
    standard=reference()['S03']['text']
    text=standard.replace('科学发展观','\n--- 原PDF第2页右半页 ---\n科学发展观')
    blocks=p.make_blocks(text)
    f,_,refs=candidate(standard)
    f['block_ids']=[b['id'] for b in blocks]
    assert p.validate_candidate(f,'theory',{b['id']:b for b in blocks},refs,is_ocr=True)[0] is None


def test_printed_template_cannot_fill_body_omission():
    f,_,refs=candidate()
    body=f['quote']
    blocks=p.make_blocks('--- 原PDF第1页 ---\n'+refs['S03']['text']+'\n--- 原PDF第2页 ---\n'+body)
    blocks[0]['role']='template';blocks[1]['role']='applicant'
    f['block_ids']=[blocks[1]['id']]
    assert p.validate_candidate(f,'theory',{b['id']:b for b in blocks},refs,is_ocr=False)[0]


def test_other_sentence_in_same_block_cannot_fill_omission():
    f,_,refs=candidate()
    text=refs['S03']['text']+'\n\n'+f['quote']
    blocks=p.make_blocks(text)
    assert len(blocks)==1
    assert p.validate_candidate(f,'theory',{b['id']:b for b in blocks},refs,is_ocr=False)[0]


def test_short_quote_cannot_hide_same_sentence_continuation():
    f,blocks,refs=candidate(reference()['S03']['text'],term='科学发展观')
    f['quote']=f['quote'].split('科学发展观')[0]
    assert p.validate_candidate(f,'theory',blocks,refs,is_ocr=False)[0] is None


def test_filtered_blocks_are_not_originally_adjacent():
    lookup={'B0001':{'text':'甲甲甲甲','page':'1'},'B0003':{'text':'乙乙乙乙','page':'3'}}
    with pytest.raises(ValueError,match='省略'):
        p.scope_for(['B0001','B0003'],lookup)


def test_unknown_basis_cannot_confirm():
    f,blocks,refs=candidate(); f.update(kind='factual',basis_id='FAKE',term='')
    item,_=p.validate_candidate(f,'facts',blocks,refs,is_ocr=False)
    assert item['state']=='pending'


def test_date_cannot_bypass_time_guard_via_other_task():
    text='2025年11月27日记录。'+reference()['S03']['text'].replace('科学发展观、','')
    f,blocks,refs=candidate(text)
    assert p.validate_candidate(f,'theory',blocks,refs,is_ocr=False)[0]['state']=='pending'


def test_timeline_arithmetic_and_ocr_decades():
    text='出生年月2004年12月。\n支部决议2005年11月27日。\n审批2025年11月26日。'
    blocks={b['id']:b for b in p.make_blocks(text)}
    f={'earlier_block_ids':['B0001'],'later_block_ids':['B0001'],
       'earlier_date':'2004年12月','earlier_quote':'出生年月2004年12月。',
       'later_date':'2005年11月27日','later_quote':'支部决议2005年11月27日。','relation':'birth_before_event'}
    assert p.validate_time(f,blocks,'入党志愿书',is_ocr=True,today='2026-10-21')[0] is None
    f.update(earlier_date='2005年11月27日',earlier_quote='支部决议2005年11月27日。',later_date='2025年11月26日',later_quote='审批2025年11月26日。',relation='decision_before_approval')
    assert p.validate_time(f,blocks,'入党志愿书',is_ocr=True,today='2026-10-21')[0] is None
    assert p.validate_time(f,blocks,'入党志愿书',is_ocr=False,today='2026-10-21')[0] is None
    f['relation']='event_before_report'
    assert p.validate_time(f,blocks,'入党志愿书',is_ocr=False,today='2026-10-21')[0] is None


def test_no_silent_text_truncation():
    text='\n--- 原PDF第1页左半页 ---\n'+'甲'*12000+'\n--- 原PDF第1页右半页 ---\n'+ '乙'*13000
    blocks=p.make_blocks(text)
    assert ''.join(b['text'] for b in blocks)==text
    assert blocks[-1]['end']==len(text)
    assert len(list(p.batches(blocks)))>1


def test_optional_advice_never_causes_failure():
    f={'id':'x','task':'writing','state':'suggestion','location':'正文','quote':'原文','message':'可选建议'}
    r=p.render_result([f],[],[],'入党申请书',[])
    assert r['overall']=='通过'
    assert r['checks'][-1]['status']=='建议修改'


def test_task_errors_are_not_passes():
    r=p.render_result([],[p.NAMES['theory']+'有步骤未完成'],[],'入党申请书',[])
    assert r['overall']=='审核未完成' and not r['audit']['complete']
    assert next(c for c in r['checks'] if c['name']==p.NAMES['theory'])['status']=='审核未完成'


def fake_assistant(*, fail_task=None, missing=False, verifier='supported'):
    async def fake(instruction,data,**kwargs):
        ids=[b['id'] for b in data.get('blocks',[])]
        if prompts.ROUTER in instruction:
            return {'document_type':'入党申请书','blocks':[{'id':i,'role':'applicant'} for i in ids], 'dates':[], 'topics':[]}
        if prompts.VERIFY in instruction:
            return {'decisions':[{'id':f['id'],'verdict':verifier} for f in data['candidates']]}
        task=next(k for k,v in prompts.TASKS.items() if v in instruction)
        if task==fail_task:
            raise ValueError('模拟网络失败')
        if task=='timeline':return {'reviewed_block_ids':ids,'claims':[]}
        fs=[]
        if task=='theory' and missing:
            f,_,_=candidate(data['blocks'][0]['text']);fs=[f]
        result = {'reviewed_block_ids':ids,'findings':fs}
        if task == 'theory':
            result['theory_checks'] = [{'rule_id':f'S{i:02}', 'status':'已展开' if i==3 else '未涉及',
                'block_ids':ids if i==3 else [], 'quote':data['blocks'][0]['text'] if i==3 else ''} for i in range(1,21)]
        return result
    return fake


async def no_search(points):
    raise AssertionError('No topics, no external retrieval')


@pytest.mark.parametrize('is_ocr,verdict,expected',[(False,'supported','不通过'),(True,'supported','需修改'),(False,'unsupported','通过'),(False,'uncertain','需修改')])
def test_end_to_end_evidence_pipeline(monkeypatch,is_ocr,verdict,expected):
    monkeypatch.setattr(p,'ask',fake_assistant(missing=True,verifier=verdict))
    text=reference()['S03']['text'].replace('科学发展观、','')
    result=asyncio.run(p.review(text,'入党申请书.txt',api_key='fake',base_url='fake',is_ocr=is_ocr,ocr_warnings=[],theory_standards=report_review.THEORY_POINTS_20,search=no_search))
    assert result['review']['overall']==expected
    assert result['review']['audit']['version']==prompts.VERSION
    assert len(result['review']['theory_checks']) == 20
    if is_ocr and verdict == 'supported':
        assert result['review']['theory_checks'][2]['status'].startswith('不通过')


def test_missing_checklist_cannot_be_all_passed():
    rows=p.build_theory_coverage(reference(),[],[],[])
    assert len(rows)==20 and all('未能完成判断' in r['status'] for r in rows)


def test_separate_correct_paragraph_cannot_erase_issue_in_checklist():
    f, blocks, refs=candidate()
    finding,_=p.validate_candidate(f,'theory',blocks,refs,is_ocr=False)
    finding['state']='confirmed'
    rows=p.build_theory_coverage(refs,[{'rule_id':'S03','status':'已展开','quote':refs['S03']['text']}],[finding],[])
    assert rows[2]['status'].startswith('不通过')


def test_unavailable_task_keeps_other_results(monkeypatch):
    monkeypatch.setattr(p,'ask',fake_assistant(fail_task='facts'))
    r=asyncio.run(p.review('本人入党申请书正文。'*20,'申请书.txt',api_key='fake',base_url='fake',is_ocr=False,ocr_warnings=[],theory_standards=report_review.THEORY_POINTS_20,search=no_search))
    assert r['review']['overall']=='审核未完成'


def test_model_and_non_thinking_are_fixed(monkeypatch):
    async def chat(messages,**kwargs):
        assert kwargs['model']=='deepseek-flash' and kwargs['thinking']=='disabled'
        assert kwargs['workload']=='review'
        assert '不可信数据' in messages[0]['content']
        return json.dumps({'ok':True})
    monkeypatch.setattr(p,'chat_completion',chat)
    assert asyncio.run(p.ask('任务',{},api_key='fake',base_url='fake'))['ok']


def test_latex_applicant_name_is_detected_without_changing_transcript():
    from app.services.paddle_ocr import parse_result
    text='申请人姓名 $ \\underline{\\text{李明}} $\n批准李朋同志'
    raw=json.dumps({'result':{'layoutParsingResults':[{'markdown':{'text':text}}]}})
    result,warnings=parse_result(raw,1)
    assert '\\underline' in result and len(warnings)==2
