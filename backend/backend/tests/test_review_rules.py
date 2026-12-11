from app.services.report_review import REVIEW_PROMPT


def test_name_only_concepts_do_not_trigger_completeness_failure():
    assert "只出现概念名称、学习主题或并列词语" in REVIEW_PROMPT
    assert "不得记入错误、建议修改或 missing_important" in REVIEW_PROMPT
    assert "已展开阐释但内容不完整或错误" in REVIEW_PROMPT
    assert '"name_only_points"' in REVIEW_PROMPT
