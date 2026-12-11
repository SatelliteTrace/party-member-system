from io import BytesIO

from openpyxl import Workbook

from app.services.member_import import parse_workbook
from app.services.standard_workflow import NODES


def _xlsx(headers, rows):
    wb = Workbook()
    ws = wb.active
    ws.append(headers)
    for row in rows:
        ws.append(row)
    buffer = BytesIO()
    wb.save(buffer)
    return buffer.getvalue()


def test_import_requires_student_id():
    parsed = parse_workbook(_xlsx(
        ["姓名", "性别", "所在支部", "申请入党时间"],
        [["张三", "男", "会计学院专硕第一党支部", 20240101]],
    ))
    assert parsed["invalid_count"] == 1
    assert "缺少学号" in parsed["errors"][0]


def test_import_maps_member_fields_and_dates():
    parsed = parse_workbook(_xlsx(
        ["学号", "姓名", "性别", "民族", "所在支部", "申请入党时间", "确定为入党积极分子时间", "党支部讨论确定为发展对象时间"],
        [["2026123456", "张三", "男", "汉族", "会计学院专硕第一党支部", 20240101, "2024.05.01", 20260512]],
    ))
    assert parsed["valid_count"] == 1
    row = parsed["rows"][0]
    assert row["student_id"] == "2026123456"
    assert row["application_date"] == "2024-01-01"
    assert row["activist_date"] == "2024-05-01"
    assert row["development_date"] == "2026-05-12"


def test_standard_workflow_has_twelve_ordered_stages():
    assert len(NODES) == 12
    assert [node[2] for node in NODES] == list(range(1, 13))
    assert NODES[0][0] == "PRECHECK"
    assert NODES[-1][0] == "TRANSFER_PRECHECK"
