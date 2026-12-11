"""党员信息表解析、校验和批量建账。"""
from __future__ import annotations

import io
import re
from datetime import date, datetime
from typing import Any

from openpyxl import load_workbook
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..models import AdminAuditLog, PartyMember, PartyMemberProfile, User
from ..security import hash_password
from .standard_workflow import create_standard_instance, ensure_standard_template

ALIASES = {
    "student_id": ["学号", "学生学号", "账号"],
    "name": ["姓名", "名字"],
    "gender": ["性别"],
    "ethnicity": ["民族"],
    "birth_date": ["出生日期", "出生年月"],
    "position": ["职务", "班级及身份", "班级"],
    "party_branch": ["所在支部", "党支部", "所属党支部"],
    "application_date": ["申请入党时间", "递交入党申请书时间"],
    "talk_date": ["申请人谈话时间", "谈话时间"],
    "recommend_date": ["推优时间（党员推荐时间）", "推优时间", "党员推荐时间"],
    "activist_date": ["确定为入党积极分子时间", "积极分子时间"],
    "training_date": ["党校结业时间", "积极分子党校结业时间"],
    "opinion_date": ["确定为发展对象前征求意见时间", "征求意见时间"],
    "development_date": ["党支部讨论确定为发展对象时间", "确定为发展对象时间"],
    "introducer": ["入党介绍人", "介绍人"],
    "phone": ["联系电话", "手机号码", "手机号"],
    "address": ["发展对象家庭住址（到门牌号）", "家庭住址", "地址"],
}


def _normal(value: Any) -> str:
    return re.sub(r"\s+", "", str(value or "")).replace("\n", "")


def _date(value: Any) -> date | None:
    if value in (None, ""):
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    digits = re.sub(r"\D", "", str(value))
    if len(digits) == 8:
        return datetime.strptime(digits, "%Y%m%d").date()
    raise ValueError(f"无法识别日期: {value}")


def parse_workbook(content: bytes) -> dict[str, Any]:
    wb = load_workbook(io.BytesIO(content), data_only=True, read_only=True)
    ws = wb.active
    header_row = None
    mapping: dict[str, int] = {}
    for row_no, row in enumerate(ws.iter_rows(min_row=1, max_row=min(ws.max_row, 20), values_only=True), 1):
        labels = {_normal(value): idx for idx, value in enumerate(row) if value not in (None, "")}
        candidate: dict[str, int] = {}
        for field, aliases in ALIASES.items():
            for alias in aliases:
                normalized = _normal(alias)
                if normalized in labels:
                    candidate[field] = labels[normalized]
                    break
        if "name" in candidate and len(candidate) >= 4:
            header_row, mapping = row_no, candidate
            break
    if header_row is None:
        return {"sheet": ws.title, "header_row": None, "mapping": {}, "rows": [], "errors": ["未识别到党员信息表头"]}

    rows: list[dict[str, Any]] = []
    errors: list[str] = []
    seen: set[str] = set()
    for row_no, values in enumerate(ws.iter_rows(min_row=header_row + 1, values_only=True), header_row + 1):
        name = str(values[mapping["name"]] or "").strip()
        if not name or name == "李雷" or str(values[0] or "").strip() == "例":
            continue
        raw = {field: values[col] if col < len(values) else None for field, col in mapping.items()}
        student_id = str(raw.get("student_id") or "").strip()
        row_errors: list[str] = []
        if not student_id:
            row_errors.append("缺少学号")
        elif not re.fullmatch(r"[A-Za-z0-9_-]{4,32}", student_id):
            row_errors.append("学号格式不合法")
        elif student_id in seen:
            row_errors.append("表内学号重复")
        seen.add(student_id)
        parsed_dates: dict[str, date | None] = {}
        for field in ("birth_date", "application_date", "talk_date", "recommend_date", "activist_date", "training_date", "opinion_date", "development_date"):
            try:
                parsed_dates[field] = _date(raw.get(field))
            except ValueError as exc:
                row_errors.append(f"{field}: {exc}")
        record = {
            "row": row_no,
            "student_id": student_id,
            "name": name,
            "gender": str(raw.get("gender") or "").strip(),
            "ethnicity": str(raw.get("ethnicity") or "").strip(),
            "position": str(raw.get("position") or "").strip(),
            "party_branch": str(raw.get("party_branch") or "").strip(),
            "introducer": str(raw.get("introducer") or "").strip(),
            "phone": str(raw.get("phone") or "").replace(".0", "").strip(),
            "address": str(raw.get("address") or "").strip(),
            **{key: value.isoformat() if value else None for key, value in parsed_dates.items()},
            "errors": row_errors,
        }
        rows.append(record)
        errors.extend([f"第{row_no}行 {name}: {message}" for message in row_errors])
    return {
        "sheet": ws.title,
        "header_row": header_row,
        "mapping": mapping,
        "rows": rows,
        "valid_count": sum(not row["errors"] for row in rows),
        "invalid_count": sum(bool(row["errors"]) for row in rows),
        "errors": errors,
    }


async def import_members(
    db: AsyncSession,
    parsed: dict[str, Any],
    *,
    actor_id: int,
    create_workflows: bool,
) -> dict[str, Any]:
    if parsed["errors"]:
        raise ValueError("表格存在校验错误，请修正后重新上传")
    student_ids = [row["student_id"] for row in parsed["rows"]]
    existing_result = await db.execute(select(User.student_id).where(User.student_id.in_(student_ids)))
    existing = set(existing_result.scalars().all())
    if existing:
        raise ValueError(f"以下学号已存在，未执行导入: {', '.join(sorted(existing))}")
    template = await ensure_standard_template(db) if create_workflows else None
    created: list[dict[str, Any]] = []
    for row in parsed["rows"]:
        sid = row["student_id"]
        user = User(
            student_id=sid,
            username=row["name"],
            display_name=row["name"],
            hashed_password=hash_password(sid),
            role="user",
            is_active=True,
            must_change_password=True,
        )
        db.add(user)
        await db.flush()
        profile = PartyMemberProfile(
            user_id=user.id,
            student_id=sid,
            department="会计学院",
            major_class=row["position"],
            gender=row["gender"], ethnicity=row["ethnicity"],
            birth_date=date.fromisoformat(row["birth_date"]) if row["birth_date"] else None,
            phone=row["phone"], political_status="发展对象",
            application_date=date.fromisoformat(row["application_date"]) if row["application_date"] else None,
            activist_date=date.fromisoformat(row["activist_date"]) if row["activist_date"] else None,
            activist_training_date=date.fromisoformat(row["training_date"]) if row["training_date"] else None,
            development_date=date.fromisoformat(row["development_date"]) if row["development_date"] else None,
            party_branch=row["party_branch"], introducer=row["introducer"],
        )
        db.add(profile)
        member = PartyMember(
            user_id=user.id, name=row["name"], gender=row["gender"],
            birth_date=datetime.fromisoformat(row["birth_date"]) if row["birth_date"] else None,
            member_type="DEVELOPMENT_OBJECT", current_stage="PRECHECK",
            phone=row["phone"], department=row["party_branch"], source_system="xlsx_import",
            source_data={key: value for key, value in row.items() if key not in {"errors"}},
        )
        db.add(member)
        await db.flush()
        instance = None
        if template:
            instance = await create_standard_instance(db, member_id=member.id, user_id=user.id, template=template)
        created.append({"user_id": user.id, "member_id": member.id, "student_id": sid, "workflow_instance_id": instance.id if instance else None})
    db.add(AdminAuditLog(
        actor_id=actor_id, action="BULK_IMPORT_MEMBERS", target_type="party_member",
        target_id="bulk", detail={"count": len(created), "student_ids": student_ids, "create_workflows": create_workflows},
    ))
    await db.commit()
    return {"created_count": len(created), "created": created}
