from app.services.temporal_guard import interval, validate_review
import pytest


def run(a, b, ocr=True):
    qa, qb = '前置环节日期为'+a, '后续环节日期为'+b
    return validate_review({
        'overall': '不通过', 'overall_reason': '2005早于2004',
        'checks': [{'name': '时间逻辑核查', 'status': '不通过', 'detail': '2005早于2004'}],
        'suggestions': ['2005早于2004'],
        'temporal_claims': [{'earlier_date': a, 'later_date': b, 'earlier_quote': qa,
                             'later_quote': qb, 'rule': '前置环节应不晚于后续环节'}],
    }, qa+'；'+qb, ocr=ocr)


def test_2005_is_after_birth_2004():
    r = run('2004年12月', '2005年11月27日')
    assert r['overall'] == '通过'
    assert '2005早于2004' not in str(r)


def test_2005_decision_before_2025_approval_not_inversion():
    r = run('2005年11月27日', '2025年11月26日', ocr=False)
    assert r['overall'] == '通过'


@pytest.mark.parametrize('year', [2005, 2015, 2035, 2045])
def test_decade_ocr_is_uncertain_not_rewritten(year):
    r = run(f'{year}年11月27日', '2025年11月26日')
    assert r['overall'] == '待人工复核'
    assert '整十年' in r['overall_reason']
    assert str(year) in r['overall_reason']


def test_actual_day_inversion_text_vs_ocr():
    assert run('2025年11月27日', '2025年11月26日', False)['overall'] == '不通过'
    assert run('2025年11月27日', '2025年11月26日', True)['overall'] == '待人工复核'


def test_month_precision_not_invented():
    assert run('2025年11月', '2025年11月26日', False)['overall'] == '待人工复核'


def test_unsupported_claim_does_not_fail():
    r = validate_review({'checks': [{'name':'时间逻辑核查','status':'不通过'}]}, '', ocr=True)
    assert r['overall'] == '待人工复核'


def test_invalid_calendar_date():
    with pytest.raises(ValueError):
        interval('2025年2月30日')


def test_other_valid_failures_remain():
    r = validate_review({'checks':[{'name':'内容准确性核查','status':'不通过','detail':'另有内容错误','issues':['另有内容错误']}]}, '', ocr=True)
    assert r['overall'] == '不通过'
