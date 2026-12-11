import asyncio
import json
from app.services import report_review as service


def test_pdf_transcript_precedes_review_and_keeps_filename(monkeypatch):
    monkeypatch.setattr(service.settings, "review_multi_prompt_enabled", False)
    events = []
    transcript = "标题：思想汇报\n" + "正文学习内容。" * 1000 + "\n落款：2026年10月21日"
    async def vision(*args, **kwargs):
        events.append("transcribe")
        return transcript
    async def extract(text, **kwargs):
        events.append("extract")
        assert "20261021思想汇报.pdf" in text
        assert text.endswith("2026年10月21日")
        return {"has_date": True, "report_date": "2026-10-21", "theory_points": []}
    async def search(*args, **kwargs):
        return []
    async def checks(**kwargs):
        events.append("review")
        assert transcript in kwargs["report_text"]
        return {"overall": "通过", "checks": []}
    monkeypatch.setattr(service, "_extract_scanned_pdf_with_flash", vision)
    monkeypatch.setattr(service, "_extract_date_and_points", extract)
    monkeypatch.setattr(service, "_search_knowledge_for_points", search)
    monkeypatch.setattr(service, "_run_five_checks", checks)
    result = asyncio.run(service.review_report(
        "uuid.pdf", original_filename="20261021思想汇报.pdf",
        ds_cred=("fake", "https://example.com"),
    ))
    assert events == ["transcribe", "extract", "review"]
    assert result["transcript"] == transcript
    assert result["extracted"]["source"] == "deepseek_flash_vision"


def test_identity_disabled_omits_profile_and_keeps_full_text(monkeypatch):
    monkeypatch.setattr(service.settings, "review_identity_check_enabled", False)
    async def fake(messages, **kwargs):
        prompt = messages[1]["content"]
        assert "SECRET_PROFILE" not in prompt
        assert "党员身份错配审核已关闭" in prompt
        assert "TAIL_DATE_20261021" in prompt
        assert kwargs["thinking"] == "disabled"
        return json.dumps({"overall": "通过", "checks": []})
    monkeypatch.setattr(service, "chat_completion", fake)
    asyncio.run(service._run_five_checks(
        "正文" * 4000 + "TAIL_DATE_20261021", "2026-10-21", [], "",
        api_key="fake", base_url="https://example.com",
        user_timeline={"political_status": "SECRET_PROFILE"},
    ))
