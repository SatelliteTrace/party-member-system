"""管理员工作台真实数据接口。"""
from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..database import get_db
from ..deps import require_admin
from ..models import (
    AdminAuditLog, Notification, PartyMember, TaskItem, User,
    WorkflowInstance, WorkflowNode, WorkflowTemplate,
)
from ..services.workflow_engine import WorkflowEngine

router = APIRouter(prefix="/api/admin/console", tags=["管理员-工作台"])


def _iso(value):
    return value.isoformat() if value else None


@router.get("/snapshot")
async def snapshot(
    db: AsyncSession = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    templates = (await db.execute(select(WorkflowTemplate))).scalars().all()
    nodes = (await db.execute(select(WorkflowNode).order_by(WorkflowNode.node_order))).scalars().all()
    members = (await db.execute(select(PartyMember).order_by(PartyMember.created_at.desc()))).scalars().all()
    instances = (await db.execute(select(WorkflowInstance).order_by(WorkflowInstance.created_at.desc()))).scalars().all()
    tasks = (await db.execute(select(TaskItem).order_by(TaskItem.deadline.asc()))).scalars().all()
    notifications = (await db.execute(select(Notification).order_by(Notification.created_at.desc()).limit(200))).scalars().all()

    node_by_id = {x.id: x for x in nodes}
    member_by_id = {x.id: x for x in members}
    template_by_id = {x.id: x for x in templates}
    instance_by_id = {x.id: x for x in instances}
    active_by_member = {x.member_id: x.id for x in instances if x.status == "IN_PROGRESS"}
    node_counts = {}
    for node in nodes:
        node_counts[node.template_id] = node_counts.get(node.template_id, 0) + 1
    now = datetime.now()

    return {
        "templates": [{
            "id": x.id, "name": x.name, "description": x.description,
            "is_active": x.is_active, "created_at": _iso(x.created_at),
            "updated_at": _iso(x.updated_at), "node_count": node_counts.get(x.id, 0),
        } for x in templates],
        "nodes": [{
            "id": x.id, "template_id": x.template_id, "node_code": x.node_code,
            "node_name": x.node_name, "node_order": x.node_order,
            "auto_create_task": x.auto_create_task, "task_template": x.task_template,
            "warning_days": x.warning_days, "max_duration": x.max_duration,
            "created_at": _iso(x.created_at), "updated_at": _iso(x.updated_at),
        } for x in nodes],
        "members": [{
            "id": x.id, "name": x.name, "gender": x.gender,
            "birth_date": _iso(x.birth_date), "join_date": _iso(x.join_date),
            "member_type": x.member_type, "current_stage": x.current_stage,
            "phone": x.phone, "email": x.email, "department": x.department,
            "source_system": x.source_system, "created_at": _iso(x.created_at),
            "updated_at": _iso(x.updated_at), "active_instance_id": active_by_member.get(x.id),
        } for x in members],
        "instances": [{
            "id": x.id, "member_id": x.member_id, "template_id": x.template_id,
            "current_node_id": x.current_node_id, "status": x.status,
            "started_at": _iso(x.started_at), "completed_at": _iso(x.completed_at),
            "created_at": _iso(x.created_at), "updated_at": _iso(x.updated_at),
            "member_name": member_by_id.get(x.member_id).name if member_by_id.get(x.member_id) else None,
            "template_name": template_by_id.get(x.template_id).name if template_by_id.get(x.template_id) else None,
            "current_node_name": node_by_id.get(x.current_node_id).node_name if node_by_id.get(x.current_node_id) else None,
            "progress_percentage": round((node_by_id.get(x.current_node_id).node_order / max(node_counts.get(x.template_id, 1), 1)) * 100) if node_by_id.get(x.current_node_id) else 0,
        } for x in instances],
        "tasks": [{
            "id": x.id, "instance_id": x.instance_id, "node_id": x.node_id,
            "task_name": x.task_name, "task_type": x.task_type,
            "assigned_to": x.assigned_to, "assigned_role": x.assigned_role,
            "status": x.status, "submitted_at": _iso(x.submitted_at),
            "approved_at": _iso(x.approved_at), "approved_by": x.approved_by,
            "rejection_reason": x.rejection_reason, "deadline": _iso(x.deadline),
            "is_overdue": bool(x.deadline and x.deadline < now and x.status not in ("APPROVED",)),
            "material_file_id": x.material_file_id, "created_at": _iso(x.created_at),
            "updated_at": _iso(x.updated_at),
            "member_name": member_by_id.get(instance_by_id[x.instance_id].member_id).name if x.instance_id in instance_by_id and member_by_id.get(instance_by_id[x.instance_id].member_id) else None,
            "node_name": node_by_id.get(x.node_id).node_name if node_by_id.get(x.node_id) else None,
            "days_until_deadline": (x.deadline - now).days if x.deadline else None,
        } for x in tasks],
        "notifications": [{
            "id": x.id, "recipient_id": x.recipient_id, "sender_id": x.sender_id,
            "type": x.type, "title": x.title, "content": x.content,
            "related_type": x.related_type, "related_id": x.related_id,
            "is_read": x.is_read, "read_at": _iso(x.read_at), "created_at": _iso(x.created_at),
        } for x in notifications],
    }


@router.post("/tasks/{task_id}/{action}")
async def act_on_task(
    task_id: int,
    action: str,
    payload: dict | None = None,
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(require_admin),
):
    task = await db.get(TaskItem, task_id)
    if not task:
        raise HTTPException(404, "任务不存在")
    payload = payload or {}
    now = datetime.now()
    if action == "submit" and task.status in ("PENDING", "REJECTED"):
        task.status, task.submitted_at, task.rejection_reason = "SUBMITTED", now, None
    elif action == "approve" and task.status == "SUBMITTED":
        task.status, task.approved_at, task.approved_by = "APPROVED", now, admin.id
    elif action == "reject" and task.status == "SUBMITTED":
        reason = str(payload.get("reason", "")).strip()
        if not reason:
            raise HTTPException(400, "请填写驳回理由")
        task.status, task.rejection_reason = "REJECTED", reason
    else:
        raise HTTPException(400, f"当前状态 {task.status} 不允许执行 {action}")
    db.add(AdminAuditLog(actor_id=admin.id, action=f"TASK_{action.upper()}", target_type="task", target_id=str(task.id), detail=payload))
    await db.commit()
    if action == "approve":
        try:
            await WorkflowEngine(db).advance_to_next_node(task.instance_id, action="APPROVE", user_id=admin.id)
        except ValueError:
            pass
    return {"detail": "操作成功"}


@router.put("/notifications/read-all")
async def read_all_notifications(db: AsyncSession = Depends(get_db), _admin: User = Depends(require_admin)):
    rows = (await db.execute(select(Notification).where(Notification.is_read == False))).scalars().all()
    for row in rows:
        row.is_read, row.read_at = True, datetime.now()
    await db.commit()
    return {"updated": len(rows)}


@router.put("/notifications/{notification_id}/read")
async def read_notification(notification_id: int, db: AsyncSession = Depends(get_db), _admin: User = Depends(require_admin)):
    row = await db.get(Notification, notification_id)
    if not row:
        raise HTTPException(404, "通知不存在")
    row.is_read, row.read_at = True, datetime.now()
    await db.commit()
    return {"detail": "已读"}
