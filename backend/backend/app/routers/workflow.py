"""
工作流管理路由。

提供：
- 流程模板的CRUD
- 流程实例的创建和推进
- 节点配置的查询
"""
from __future__ import annotations

import logging
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from ..database import get_db
from ..models import (
    WorkflowTemplate,
    WorkflowNode,
    PartyMember,
    WorkflowInstance,
    TaskItem,
)
from ..schemas.workflow import (
    WorkflowTemplateCreate,
    WorkflowTemplateUpdate,
    WorkflowTemplateResponse,
    WorkflowNodeCreate,
    WorkflowNodeUpdate,
    WorkflowNodeResponse,
    WorkflowInstanceCreate,
    WorkflowInstanceUpdate,
    WorkflowInstanceResponse,
    WorkflowInstanceDetail,
    DashboardStats,
    WorkflowProgress,
)
from ..services.workflow_engine import WorkflowEngine

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/workflow", tags=["工作流管理"])

# ==================== 流程模板 API ====================


@router.get("/templates", response_model=List[WorkflowTemplateResponse])
async def list_templates(
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
):
    """获取流程模板列表"""
    result = await db.execute(
        select(WorkflowTemplate)
        .where(WorkflowTemplate.is_active == True)
        .offset(skip)
        .limit(limit)
    )
    templates = result.scalars().all()

    # 添加节点数量
    response = []
    for template in templates:
        template_data = WorkflowTemplateResponse.from_orm(template)
        # 查询节点数量
        node_count_result = await db.execute(
            select(func.count(WorkflowNode.id))
            .where(WorkflowNode.template_id == template.id)
        )
        template_data.node_count = node_count_result.scalar() or 0
        response.append(template_data)

    return response


@router.post("/templates", response_model=WorkflowTemplateResponse, status_code=status.HTTP_201_CREATED)
async def create_template(
    template: WorkflowTemplateCreate,
    db: Session = Depends(get_db),
):
    """创建流程模板"""
    # 检查名称是否已存在
    result = await db.execute(
        select(WorkflowTemplate).where(WorkflowTemplate.name == template.name)
    )
    if result.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"模板名称已存在: {template.name}",
        )

    # 创建模板
    db_template = WorkflowTemplate(
        name=template.name,
        description=template.description,
        is_active=template.is_active,
    )
    db.add(db_template)
    await db.flush()

    # 如果有节点配置，创建节点
    if template.nodes:
        for node_data in template.nodes:
            node = WorkflowNode(
                template_id=db_template.id,
                node_code=node_data.node_code,
                node_name=node_data.node_name,
                node_order=node_data.node_order,
                auto_create_task=node_data.auto_create_task,
                task_template=node_data.task_template,
                warning_days=node_data.warning_days,
                max_duration=node_data.max_duration,
            )
            db.add(node)

    await db.commit()
    await db.refresh(db_template)

    return WorkflowTemplateResponse.from_orm(db_template)


@router.get("/templates/{template_id}", response_model=WorkflowTemplateResponse)
async def get_template(
    template_id: int,
    db: Session = Depends(get_db),
):
    """获取流程模板详情"""
    template = await db.get(WorkflowTemplate, template_id)
    if not template:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"模板不存在: {template_id}",
        )

    response = WorkflowTemplateResponse.from_orm(template)
    # 查询节点数量
    node_count_result = await db.execute(
        select(func.count(WorkflowNode.id))
        .where(WorkflowNode.template_id == template.id)
    )
    response.node_count = node_count_result.scalar() or 0

    return response


@router.get("/templates/{template_id}/nodes", response_model=List[WorkflowNodeResponse])
async def list_template_nodes(
    template_id: int,
    db: Session = Depends(get_db),
):
    """获取模板的节点配置"""
    # 检查模板是否存在
    template = await db.get(WorkflowTemplate, template_id)
    if not template:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"模板不存在: {template_id}",
        )

    result = await db.execute(
        select(WorkflowNode)
        .where(WorkflowNode.template_id == template_id)
        .order_by(WorkflowNode.node_order)
    )
    nodes = result.scalars().all()

    return [WorkflowNodeResponse.from_orm(node) for node in nodes]


# ==================== 流程实例 API ====================


@router.post("/instances", response_model=WorkflowInstanceResponse, status_code=status.HTTP_201_CREATED)
async def create_instance(
    instance: WorkflowInstanceCreate,
    db: Session = Depends(get_db),
):
    """创建流程实例（启动工作流程）"""
    engine = WorkflowEngine(db)
    try:
        db_instance = await engine.create_instance(
            member_id=instance.member_id,
            template_id=instance.template_id,
            current_node_id=instance.current_node_id,
        )

        # 构建响应
        response = WorkflowInstanceResponse.from_orm(db_instance)
        # 获取关联数据
        member = await db.get(PartyMember, db_instance.member_id)
        template = await db.get(WorkflowTemplate, db_instance.template_id)
        node = await db.get(WorkflowNode, db_instance.current_node_id)

        response.member_name = member.name if member else None
        response.template_name = template.name if template else None
        response.current_node_name = node.node_name if node else None

        # 计算进度
        progress = await engine.get_instance_progress(db_instance.id)
        response.progress_percentage = progress["progress_percentage"]

        return response
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )


@router.get("/instances/{instance_id}", response_model=WorkflowInstanceDetail)
async def get_instance(
    instance_id: int,
    db: Session = Depends(get_db),
):
    """获取流程实例详情"""
    instance = await db.get(WorkflowInstance, instance_id)
    if not instance:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"流程实例不存在: {instance_id}",
        )

    # 构建响应
    response = WorkflowInstanceDetail.from_orm(instance)

    # 获取关联数据
    member = await db.get(PartyMember, instance.member_id)
    template = await db.get(WorkflowTemplate, instance.template_id)
    node = await db.get(WorkflowNode, instance.current_node_id)

    response.member_name = member.name if member else None
    response.template_name = template.name if template else None
    response.current_node_name = node.node_name if node else None

    # 获取任务列表
    result = await db.execute(
        select(TaskItem)
        .where(TaskItem.instance_id == instance_id)
        .order_by(TaskItem.created_at)
    )
    tasks = result.scalars().all()
    response.tasks = [TaskItemResponse.from_orm(task) for task in tasks]

    # 计算进度
    engine = WorkflowEngine(db)
    progress = await engine.get_instance_progress(instance_id)
    response.progress_percentage = progress["progress_percentage"]

    return response


@router.post("/instances/{instance_id}/advance")
async def advance_instance(
    instance_id: int,
    action: str = "APPROVE",
    comment: Optional[str] = None,
    user_id: Optional[int] = None,
    db: Session = Depends(get_db),
):
    """
    推进流程到下一节点。

    这是状态机的核心API。根据动作类型，推进流程状态。

    Args:
        instance_id: 流程实例ID
        action: 动作（SUBMIT_MATERIAL/APPROVE/REJECT）
        comment: 备注或驳回理由
        user_id: 操作用户ID
    """
    engine = WorkflowEngine(db)
    try:
        result = await engine.advance_to_next_node(
            instance_id=instance_id,
            action=action,
            comment=comment,
            user_id=user_id,
        )
        return result
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )


# ==================== 仪表盘 API ====================


@router.get("/dashboard/stats", response_model=DashboardStats)
async def get_dashboard_stats(
    user_id: Optional[int] = None,
    db: Session = Depends(get_db),
):
    """获取工作台统计数据"""
    # 待办任务数
    pending_tasks_query = select(func.count(TaskItem.id))
    if user_id:
        pending_tasks_query = pending_tasks_query.where(
            and_(TaskItem.assigned_to == user_id, TaskItem.status == "PENDING")
        )
    else:
        pending_tasks_query = pending_tasks_query.where(TaskItem.status == "PENDING")

    pending_tasks_result = await db.execute(pending_tasks_query)
    pending_tasks = pending_tasks_result.scalar() or 0

    # 待审批数
    pending_approvals_query = select(func.count(TaskItem.id))
    if user_id:
        pending_approvals_query = pending_approvals_query.where(
            and_(TaskItem.assigned_to == user_id, TaskItem.status == "SUBMITTED")
        )
    else:
        pending_approvals_query = pending_approvals_query.where(TaskItem.status == "SUBMITTED")

    pending_approvals_result = await db.execute(pending_approvals_query)
    pending_approvals = pending_approvals_result.scalar() or 0

    # 逾期任务数
    now = datetime.now()
    overdue_tasks_query = select(func.count(TaskItem.id))
    if user_id:
        overdue_tasks_query = overdue_tasks_query.where(
            and_(TaskItem.assigned_to == user_id, TaskItem.is_overdue == True)
        )
    else:
        overdue_tasks_query = overdue_tasks_query.where(TaskItem.is_overdue == True)

    overdue_tasks_result = await db.execute(overdue_tasks_query)
    overdue_tasks = overdue_tasks_result.scalar() or 0

    # 进行中的流程实例数
    active_instances_query = select(func.count(WorkflowInstance.id))
    if user_id:
        # 需要关联party_members表来获取用户信息
        pass  # 简化：暂时不按用户过滤

    active_instances_query = active_instances_query.where(WorkflowInstance.status == "IN_PROGRESS")
    active_instances_result = await db.execute(active_instances_query)
    active_instances = active_instances_result.scalar() or 0

    return DashboardStats(
        pending_tasks=pending_tasks,
        pending_approvals=pending_approvals,
        overdue_tasks=overdue_tasks,
        active_instances=active_instances,
    )


@router.get("/instances", response_model=List[WorkflowInstanceResponse])
async def list_instances(
    member_id: Optional[int] = None,
    status: Optional[str] = None,
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
):
    """获取流程实例列表"""
    query = select(WorkflowInstance)

    if member_id:
        query = query.where(WorkflowInstance.member_id == member_id)
    if status:
        query = query.where(WorkflowInstance.status == status)

    query = query.offset(skip).limit(limit)
    result = await db.execute(query)
    instances = result.scalars().all()

    # 构建响应
    response = []
    for instance in instances:
        instance_data = WorkflowInstanceResponse.from_orm(instance)

        # 获取关联数据
        member = await db.get(PartyMember, instance.member_id)
        template = await db.get(WorkflowTemplate, instance.template_id)
        node = await db.get(WorkflowNode, instance.current_node_id)

        instance_data.member_name = member.name if member else None
        instance_data.template_name = template.name if template else None
        instance_data.current_node_name = node.node_name if node else None

        # 计算进度
        engine = WorkflowEngine(db)
        progress = await engine.get_instance_progress(instance.id)
        instance_data.progress_percentage = progress["progress_percentage"]

        response.append(instance_data)

    return response
