"""管理员批量建账与党员材料管理。"""
from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..database import get_db
from ..deps import require_admin
from ..models import AdminAuditLog, PartyMaterial, PartyMember, UploadedFile, User
from ..services.member_import import import_members, parse_workbook

router = APIRouter(prefix="/api/admin/members", tags=["管理员-党员管理"])
MAX_IMPORT_BYTES = 10 * 1024 * 1024


async def _read_xlsx(file: UploadFile) -> bytes:
    name = (file.filename or "").lower()
    if not name.endswith(".xlsx"):
        raise HTTPException(400, "仅支持 .xlsx 党员信息表")
    content = await file.read(MAX_IMPORT_BYTES + 1)
    if len(content) > MAX_IMPORT_BYTES:
        raise HTTPException(413, "表格不能超过10MB")
    return content


@router.post("/import/preview")
async def preview_member_import(
    file: UploadFile = File(...),
    _admin: User = Depends(require_admin),
):
    return parse_workbook(await _read_xlsx(file))


@router.post("/import/commit")
async def commit_member_import(
    file: UploadFile = File(...),
    create_workflows: bool = Form(True),
    admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    parsed = parse_workbook(await _read_xlsx(file))
    try:
        return await import_members(
            db, parsed, actor_id=admin.id, create_workflows=create_workflows
        )
    except ValueError as exc:
        await db.rollback()
        raise HTTPException(400, str(exc)) from exc


class MaterialReview(BaseModel):
    action: str
    comment: str = ""


@router.post("/{member_id}/materials")
async def attach_member_material(
    member_id: int,
    file_id: str = Form(...),
    category: str = Form(...),
    title: str = Form(...),
    instance_id: int | None = Form(None),
    task_id: int | None = Form(None),
    admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    member = await db.get(PartyMember, member_id)
    uploaded = await db.get(UploadedFile, file_id)
    if not member or not uploaded:
        raise HTTPException(404, "党员或上传文件不存在")
    version_result = await db.execute(
        select(func.max(PartyMaterial.version)).where(
            PartyMaterial.member_id == member_id, PartyMaterial.category == category
        )
    )
    material = PartyMaterial(
        member_id=member_id, instance_id=instance_id, task_id=task_id,
        file_id=file_id, category=category, title=title,
        version=(version_result.scalar_one_or_none() or 0) + 1,
        status="SUBMITTED", uploaded_by=admin.id,
    )
    db.add(material)
    await db.flush()
    db.add(AdminAuditLog(
        actor_id=admin.id, action="ATTACH_MEMBER_MATERIAL", target_type="party_material",
        target_id=str(material.id), detail={"member_id": member_id, "category": category, "file_id": file_id},
    ))
    await db.commit()
    return {"id": material.id, "version": material.version, "status": material.status}


@router.get("/{member_id}/materials")
async def list_member_materials(
    member_id: int,
    _admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(PartyMaterial).where(PartyMaterial.member_id == member_id)
        .order_by(PartyMaterial.category, PartyMaterial.version.desc())
    )
    return [
        {"id": m.id, "category": m.category, "title": m.title, "version": m.version,
         "status": m.status, "file_id": m.file_id, "created_at": m.created_at}
        for m in result.scalars().all()
    ]


@router.post("/materials/{material_id}/review")
async def review_member_material(
    material_id: int,
    body: MaterialReview,
    admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    material = await db.get(PartyMaterial, material_id)
    if not material:
        raise HTTPException(404, "材料不存在")
    action = body.action.upper()
    if action not in {"APPROVE", "REJECT"}:
        raise HTTPException(400, "action仅支持APPROVE或REJECT")
    material.status = "APPROVED" if action == "APPROVE" else "REJECTED"
    material.reviewed_by = admin.id
    material.review_comment = body.comment
    material.reviewed_at = datetime.now()
    db.add(AdminAuditLog(
        actor_id=admin.id, action=f"{action}_MEMBER_MATERIAL", target_type="party_material",
        target_id=str(material.id), detail={"comment": body.comment},
    ))
    await db.commit()
    return {"id": material.id, "status": material.status}
