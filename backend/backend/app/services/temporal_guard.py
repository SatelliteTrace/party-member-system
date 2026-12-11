"""Validate alleged chronological inversions using source evidence, not LLM arithmetic."""
from __future__ import annotations

import calendar
from datetime import date
import re

RULES = """
【时间核查最终约束，优先于前述时间规则】
2005年晚于2004年；2005年的决议早于2025年的审批，不构成先后倒置。
年龄异常与出生先后是不同问题，不得混称。年份相差10、20等整十年且末位相同，
对于OCR材料优先考虑年份识别错误，只提示核对原图，禁止自动修改年份或据此判材料错误。
不得只比较年份末位：月份、日期以及日期用途仍需核对。
入党志愿书等多环节表单不能把某一页日期当整份文件的汇报截止日期。
只有同一事项且明确要求先后顺序的两个环节才可比较；不同事项不得强行排序。
时间问题只放在时间逻辑核查中，不得混入其他核查项或修改建议。
额外输出 temporal_claims 数组：列出怀疑发生倒置、或同一办理流程中相差整十年疑似OCR误识别的成对日期；不要把历史背景年份与办理日期混比。
每项必须包含 earlier_date、later_date（保留原文日期写法）、earlier_quote、later_quote
（各自包含该日期与事件名称的原文连续引文）、rule（为何前者应不晚于后者）。
系统会按完整年月日比较，若前者实际上不晚于后者，该项不会作为错误。
不能给出完整原文证据、年月日精度不足或疑似OCR误识别时，标记待人工复核，不得判不通过。
"""


def interval(value: str) -> tuple[date, date]:
    match = re.fullmatch(r"\s*(\d{4})(?:年|[-/.])\s*(\d{1,2})(?:(?:月|[-/.])\s*(\d{1,2})日?|月)?\s*", value)
    if not match:
        raise ValueError("日期格式或精度不足")
    year, month = int(match[1]), int(match[2])
    day = int(match[3]) if match[3] else None
    return (date(year, month, day or 1),
            date(year, month, day or calendar.monthrange(year, month)[1]))


def validate_review(review: dict, source: str, *, ocr: bool) -> dict:
    """Keep non-temporal checks; rebuild all aggregate prose to avoid stale false claims."""
    checks = review.get("checks", [])
    checks = [c for c in checks if isinstance(c, dict)] if isinstance(checks, list) else []
    time_checks = [c for c in checks if "时间" in str(c.get("name", "")) or "日期" in str(c.get("name", ""))]
    others = [c for c in checks if c not in time_checks]
    failures, pending, rejected = [], [], []
    claims = review.get("temporal_claims")
    if not isinstance(claims, list):
        claims = []
    for claim in claims:
        try:
            if not isinstance(claim, dict):
                raise ValueError()
            a, b = claim["earlier_date"], claim["later_date"]
            qa, qb, rule = claim["earlier_quote"], claim["later_quote"], claim["rule"]
            if not all(isinstance(v, str) and v.strip() for v in (a, b, qa, qb, rule)):
                raise ValueError()
            if qa not in source or qb not in source or a not in qa or b not in qb or qa == a or qb == b:
                raise ValueError()
            alo, ahi = interval(a)
            blo, bhi = interval(b)
            label = f"原文「{qa}」" if qa == qb else f"原文「{qa}」与「{qb}」"
            decade = abs(alo.year - blo.year) > 0 and (alo.year - blo.year) % 10 == 0
            if ocr and decade:
                pending.append(f"{label}：年份末位相同、相差整十年，优先考虑OCR年份误识别；请核对原图，不自动改写年份，不认定原件错误。")
                continue
            if ahi <= blo:
                rejected.append(f"{a}不晚于{b}，不构成倒置。")
                continue
            if alo <= bhi:
                pending.append(f"{label}：日期精度不足以确定先后，请核对。")
            elif ocr:
                reason = "OCR日期未经人工确认"
                pending.append(f"{label}：{reason}，仅提示核对原图，不认定原件错误。")
            else:
                failures.append(f"{label}：按提取的环节顺序，前者应不晚于后者，但{a}晚于{b}；请核实环节对应关系。")
        except (KeyError, TypeError, ValueError, OverflowError):
            pending.append("有时间判断缺少可验证的原文日期证据，需人工核对。")
    if not claims and any(c.get("status") != "通过" for c in time_checks):
        pending.append("模型提示时间疑点，但未提供可验证的成对日期；不据此判定材料错误。")
    status = "不通过" if failures else "待人工复核" if pending else "通过"
    temporal = {"name": "时间逻辑核查", "status": status,
                "detail": "；".join(failures + pending + rejected) or "未发现可验证的日期倒置；不代表所有时间事项已人工核实。",
                "issues": failures + pending}
    review = dict(review)
    # Raw model claims may themselves contain incorrect arithmetic in the rule prose.
    review.pop("temporal_claims", None)
    review["checks"] = [temporal] + others
    statuses = [c.get("status") for c in review["checks"]]
    review["overall"] = next((s for s in ("不通过", "待人工复核", "建议修改") if s in statuses), "通过")
    review["overall_reason"] = "；".join(
        f"{c.get('name', '核查')}：{c.get('detail', '')}" for c in review["checks"] if c.get("status") != "通过"
    ) or "本次核查未发现已证实的问题。"
    # Old aggregate prose/suggestions may repeat invalid date arithmetic. Use validated checks only.
    review["suggestions"] = list(dict.fromkeys(failures + pending + [
        str(issue) for c in others if c.get("status") != "通过" for issue in (c.get("issues") or [])
    ]))
    review["temporal_validation"] = {"version": "20261021-2", "ocr": ocr, "rejected_comparisons": rejected}
    return review
