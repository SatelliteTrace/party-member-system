import asyncio

import fitz

from app.services import report_review


def test_render_pdf_pages_as_data_urls(tmp_path):
    pdf_path = tmp_path / "scan.pdf"
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), "scan page")
    doc.save(pdf_path)
    doc.close()

    pages = report_review._render_pdf_pages_as_data_urls(str(pdf_path))

    assert len(pages) == 1
    assert pages[0][0] == 1
    assert pages[0][1].startswith("data:image/jpeg;base64,")


def test_scanned_pdf_uses_flash_without_thinking(tmp_path, monkeypatch):
    pdf_path = tmp_path / "scan.pdf"
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), "scan page")
    doc.save(pdf_path)
    doc.close()

    captured = {}

    async def fake_chat_completion(messages, **kwargs):
        captured.update(kwargs)
        captured["messages"] = messages
        return "--- 第1页 ---\n2026年10月16日\n思想汇报测试文本"

    monkeypatch.setattr(report_review, "chat_completion", fake_chat_completion)
    text = asyncio.run(
        report_review._extract_scanned_pdf_with_flash(
            str(pdf_path), api_key="test-key", base_url="https://api.example.com"
        )
    )

    assert "思想汇报测试文本" in text
    assert captured["model"] == "deepseek-flash"
    assert captured["thinking"] == "disabled"
    assert captured["workload"] == "review"
    assert captured["messages"][0]["content"][2]["type"] == "image_url"
