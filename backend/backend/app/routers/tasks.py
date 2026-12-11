"""
任务管理路由。

提供：
- 待办任务的查询
- 任务提交（上传材料）
- 任务审批（通过/驳回）
- 任务历史查询
"""
from __future__ import annotations

import logging
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select, and_, func
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import TaskItem, WorkflowInstance, User
from ..schemas.workflow import (
    TaskItemResponse,
    TaskItemSubmit,
    TaskItemApprove,
    TaskItemReject,
)
from ..services.workflow_engine import WorkflowEngine

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/tasks", tags=["任务管理"])

# ==================== 任务查询 API ====================


@router.get("/my-tasks", response_model=List[TaskItemResponse])
async def list_my_tasks(
    status: Optional[str] = None,
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
):
    """
    获取我的待办任务。

    从JWT token中获取当前用户ID。
    这里简化：使用query parameter user_id。
    """
    # TODO: 从JWT token获取用户ID
    # 暂时使用query parameter
    user_id = None  # TODO: 从token解析

    query = select(TaskItem)

    if user_id:
        query = query.where(TaskItem.assigned_to == user_id)
    if status:
        query = query.where(TaskItem.status == status)

    query = query.order_by(TaskItem.deadline.asc()).offset(skip).limit(limit)
    result = await db.execute(query)
    tasks = result.scalars().all()

    # 构建响应
    response = []
    for task in tasks:
        task_data = TaskItemResponse.from_orm(task)

        # 获取关联数据
        instance = await db.get(WorkflowInstance, task.instance_id)
        if instance:
            # 获取党员信息
            from ..models import PartyMember
            member = await db.get(PartyMember, instance.member_id)
            task_data.member_name = member.name if member else None

            # 获取节点信息
            from ..models import WorkflowNode
            node = await db.get(WorkflowNode, task.node_id)
            task_data.node_name = node.node_name if node else None

        # 计算距离截止日期天数
        if task.deadline:
            from datetime import datetime
            now = datetime.now()
            delta = task.deadline - now
            task_data.days_until_deadline = delta.days

        response.append(task_data)

    return response


@router.get("/pending-approval", response_model=List[TaskItemResponse])
async def list_pending_approval(
    user_id: Optional[int] = None,
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
):
    """获取待我审批的任务"""
    query = select(TaskItem).where(TaskItem.status == "SUBMITTED")

    if user_id:
        query = query.where(TaskItem.assigned_to == user_id)

    query = query.order_by(TaskItem.submitted_at.asc()).offset(skip).limit(limit)
    result = await db.execute(query)
    tasks = result.scalars().all()

    # 构建响应（同上）
    response = []
    for task in tasks:
        task_data = TaskItemResponse.from_orm(task)

        instance = await db.get(WorkflowInstance, task.instance_id)
        if instance:
            from ..models import PartyMember
            member = await db.get(PartyMember, instance.member_id)
            task_data.member_name = member.name if member else None

            from ..models import WorkflowNode
            node = await db.get(WorkflowNode, task.node_id)
            task_data.node_name = node.node_name if node else None

        response.append(task_data)

    return response


@router.get("/{task_id}", response_model=TaskItemResponse)
async def get_task(
    task_id: int,
    db: Session = Depends(get_db),
):
    """获取任务详情"""
    task = await db.get(TaskItem, task_id)
    if not task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"任务不存在: {task_id}",
        )

    response = TaskItemResponse.from_orm(task)

    # 获取关联数据
    instance = await db.get(WorkflowInstance, task.instance_id)
    if instance:
        from ..models import PartyMember
        member = await db.get(PartyMember, instance.member_id)
        response.member_name = member.name if member else None

        from ..models import WorkflowNode
        node = await db.get(WorkflowNode, task.node_id)
        response.node_name = node.node_name if node else None

    # 计算距离截止日期天数
    if task.deadline:
        from datetime import datetime
        now = datetime.now()
        delta = task.deadline - now
        response.days_until_deadline = delta.days

    return response


# ==================== 任务操作 API ====================


@router.post("/{task_id}/submit", response_model=TaskItemResponse)
async def submit_task(
    task_id: int,
    submit_data: TaskItemSubmit,
    db: Session = Depends(get_db),
):
    """
    提交任务（上传材料）。

    提交后，任务状态变为 SUBMITTED，等待审批。
    """
    task = await db.get(TaskItem, task_id)
    if not task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"任务不存在: {task_id}",
        )

    if task.status != "PENDING":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"任务状态不允许提交: {task.status}",
        )

    # 更新任务状态
    task.status = "SUBMITTED"
    task.submitted_at = datetime.now()
    if submit_data.material_file_id:
        task.material_file_id = submit_data.material_file_id
    task.updated_at = datetime.now()

    await db.commit()
    await db.refresh(task)

    logger.info(f"任务提交: {task_id}")

    # 检查是否需要推进流程
    # 如果当前节点的所有任务都已提交/审批通过，则推进到下一节点
    instance = await db.get(WorkflowInstance, task.instance_id)
    if instance and instance.status == "IN_PROGRESS":
        engine = WorkflowEngine(db)
        try:
            result = await engine.advance_to_next_node(
                instance_id=instance.id,
                action="SUBMIT_MATERIAL",
            )
            logger.info(f"流程推进结果: {result}")
        except Exception as e:
            logger.error(f"流程推进失败: {e}")

    return TaskItemResponse.from_orm(task)


@router.post("/{task_id}/approve", response_model=TaskItemResponse)
async def approve_task(
    task_id: int,
    approve_data: TaskItemApprove,
    db: Session = Depends(get_db),
):
    """
    审批通过。

    审批后，任务状态变为 APPROVED。
    如果当前节点的所有任务都已审批通过，则自动推进到下一节点。
    """
    task = await db.get(TaskItem, task_id)
    if not task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"任务不存在: {task_id}",
        )

    if task.status != "SUBMITTED":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"任务状态不允许审批: {task.status}",
        )

    # 更新任务状态
    task.status = "APPROVED"
    task.approved_at = datetime.now()
    task.updated_at = datetime.now()

    await db.commit()
    await db.refresh(task)

    logger.info(f"任务审批通过: {task_id}")

    # 检查是否需要推进流程
    instance = await db.get(WorkflowInstance, task.instance_id)
    if instance and instance.status == "IN_PROGRESS":
        engine = WorkflowEngine(db)
        try:
            result = await engine.advance_to_next_node(
                instance_id=instance.id,
                action="APPROVE",
                comment=approve_data.comment,
            )
            logger.info(f"流程推进结果: {result}")
        except Exception as e:
            logger.error(f"流程推进失败: {e}")

    return TaskItemResponse.from_orm(task)


@router.post("/{task_id}/reject", response_model=TaskItemResponse)
async def reject_task(
    task_id: int,
    reject_data: TaskItemReject,
    db: Session = Depends(get_db),
):
    """
    审批驳回。

    驳回后，任务状态变为 REJECTED，并附上驳回理由。
    流程不会推进，需要重新提交。
    """
    task = await db.get(TaskItem, task_id)
    if not task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"任务不存在: {task_id}",
        )

    if task.status != "SUBMITTED":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"任务状态不允许驳回: {task.status}",
        )

    # 更新任务状态
    task.status = "REJECTED"
    task.rejection_reason = reject_data.reason
    task.updated_at = datetime.now()

    await db.commit()
    await db.refresh(task)

    logger.info(f"任务审批驳回: {task_id}, 理由: {reject_data.reason}")

    # 发送驳回通知
    engine = WorkflowEngine(db)
    await engine.send_notification(
        recipient_id=task.assigned_to,
        type="TASK_REJECTED",
        title="任务被驳回",
        content=f"您的任务「{task.task_name}」被驳回，理由：{reject_data.reason}",
        related_type="task",
        related_id=task.id,
    )

    return TaskItemResponse.from_orm(task)


@router.get("/{task_id}/history")
async def get_task_history(
    task_id: int,
    db: Session = Depends(get_db),
):
    """查看任务历史（审批记录）"""
    task = await db.get(TaskItem, task_id)
    if not task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"任务不存在: {task_id}",
        )

    # 获取审批记录
    from ..models import ApprovalRecord
    result = await db.execute(
        select(ApprovalRecord)
        .where(ApprovalRecord.task_id == task_id)
        .order_by(ApprovalRecord.created_at.desc())
    )
    records = result.scalars().all()

    history = []
    for record in records:
        approver = await db.get(User, record.approver_id)
        history.append({
            "action": record.action,
            "approver_name": (approver.display_name or approver.student_id) if approver else None,
            "comment": record.comment,
            "created_at": record.created_at,
        })

    return {
        "task_id": task_id,
        "task_name": task.task_name,
        "status": task.status,
        "history": history,
    }
