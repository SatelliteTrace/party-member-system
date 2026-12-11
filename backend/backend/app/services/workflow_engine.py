"""
工作流引擎服务 - 状态机核心逻辑。

实现：
- 流程实例的创建和推进
- 节点的自动任务创建
- 逾期检查和通知
- 状态流转的副作用处理（创建新任务、发送通知）
"""
from __future__ import annotations

import json
import logging
from datetime import datetime, timedelta
from typing import List, Optional, Dict

from sqlalchemy import select, update, and_
from sqlalchemy.orm import Session, selectinload

from ..models import (
    WorkflowTemplate,
    WorkflowNode,
    PartyMember,
    WorkflowInstance,
    TaskItem,
    Notification,
    User,
)
from ..schemas.workflow import (
    WorkflowInstanceResponse,
    TaskItemResponse,
)

logger = logging.getLogger(__name__)


class WorkflowEngine:
    """工作流引擎：状态流转核心"""

    def __init__(self, db: Session):
        self.db = db

    async def create_instance(
        self,
        member_id: int,
        template_id: int,
        current_node_id: Optional[int] = None,
    ) -> WorkflowInstance:
        """
        创建流程实例。

        Args:
            member_id: 党员/发展对象ID
            template_id: 流程模板ID
            current_node_id: 起始节点ID（如果为None，则使用第一个节点）

        Returns:
            WorkflowInstance: 创建的流程实例
        """
        # 获取模板和第一个节点
        template = await self.db.get(WorkflowTemplate, template_id)
        if not template:
            raise ValueError(f"模板不存在: {template_id}")

        if current_node_id is None:
            # 获取第一个节点
            result = await self.db.execute(
                select(WorkflowNode)
                .where(WorkflowNode.template_id == template_id)
                .order_by(WorkflowNode.node_order)
                .limit(1)
            )
            first_node = result.scalar_one_or_none()
            if not first_node:
                raise ValueError(f"模板没有配置节点: {template_id}")
            current_node_id = first_node.id

        # 创建流程实例
        instance = WorkflowInstance(
            member_id=member_id,
            template_id=template_id,
            current_node_id=current_node_id,
            status="IN_PROGRESS",
        )
        self.db.add(instance)
        await self.db.flush()  # 获取ID

        # 为当前节点创建待办任务
        await self.auto_create_tasks_for_node(instance.id, current_node_id)

        await self.db.commit()
        await self.db.refresh(instance)

        logger.info(f"创建流程实例: {instance.id}")
        return instance

    async def advance_to_next_node(
        self,
        instance_id: int,
        action: str = "APPROVE",
        comment: Optional[str] = None,
        user_id: Optional[int] = None,
    ) -> Dict:
        """
        推进流程到下一节点。

        这是状态机的核心方法。根据当前节点的完成情况和动作，
        决定是否需要推进到下一节点。

        Args:
            instance_id: 流程实例ID
            action: 动作（SUBMIT_MATERIAL/APPROVE/REJECT）
            comment: 备注或驳回理由
            user_id: 操作用户ID

        Returns:
            Dict: 推进结果
        """
        # 获取流程实例
        instance = await self.db.get(WorkflowInstance, instance_id)
        if not instance:
            raise ValueError(f"流程实例不存在: {instance_id}")

        if instance.status == "COMPLETED":
            raise ValueError("流程已完成，无法推进")

        # 获取当前节点
        current_node = await self.db.get(WorkflowNode, instance.current_node_id)
        if not current_node:
            raise ValueError(f"当前节点不存在: {instance.current_node_id}")

        # 检查当前节点的所有任务是否都已完成
        result = await self.db.execute(
            select(TaskItem)
            .where(
                and_(
                    TaskItem.instance_id == instance_id,
                    TaskItem.node_id == instance.current_node_id,
                )
            )
        )
        tasks = result.scalars().all()

        all_approved = all(task.status == "APPROVED" for task in tasks)
        any_rejected = any(task.status == "REJECTED" for task in tasks)

        if action == "REJECT":
            # 驳回：不推进，记录驳回理由
            if comment:
                # 更新最后一个待审批的任务
                for task in tasks:
                    if task.status == "PENDING":
                        task.status = "REJECTED"
                        task.rejection_reason = comment
                        task.updated_at = datetime.now()
                        break
                await self.db.commit()

            return {
                "success": False,
                "message": "流程已驳回",
                "current_node": current_node.node_name,
            }

        if not all_approved:
            # 还有任务未完成，不能推进
            pending_tasks = [t.task_name for t in tasks if t.status != "APPROVED"]
            return {
                "success": False,
                "message": f"当前节点还有未完成的任务: {', '.join(pending_tasks)}",
                "current_node": current_node.node_name,
                "pending_tasks": pending_tasks,
            }

        # 所有任务都已审批通过，可以推进到下一节点
        result = await self.db.execute(
            select(WorkflowNode)
            .where(
                and_(
                    WorkflowNode.template_id == instance.template_id,
                    WorkflowNode.node_order > current_node.node_order,
                )
            )
            .order_by(WorkflowNode.node_order)
            .limit(1)
        )
        next_node = result.scalar_one_or_none()

        if not next_node:
            # 没有下一节点，流程完成
            instance.status = "COMPLETED"
            instance.completed_at = datetime.now()
            await self.db.commit()

            # 发送流程完成通知
            await self.send_notification(
                recipient_id=instance.member_id,
                type="WORKFLOW_COMPLETED",
                title="流程已完成",
                content=f"您的{template.name}流程已全部完成",
            )

            return {
                "success": True,
                "message": "流程已全部完成",
                "is_completed": True,
            }

        # 更新实例的当前节点
        instance.current_node_id = next_node.id
        instance.updated_at = datetime.now()
        await self.db.flush()

        # 为新节点自动创建待办任务
        await self.auto_create_tasks_for_node(instance.id, next_node.id)

        await self.db.commit()

        # 发送通知
        await self.send_notification(
            recipient_id=instance.member_id,
            type="NODE_ADVANCED",
            title="流程推进到下一节点",
            content=f"您的流程已推进到：{next_node.node_name}",
        )

        logger.info(f"流程实例 {instance_id} 推进到节点: {next_node.node_name}")

        return {
            "success": True,
            "message": f"流程已推进到: {next_node.node_name}",
            "current_node": next_node.node_name,
            "next_node_id": next_node.id,
        }

    async def auto_create_tasks_for_node(
        self,
        instance_id: int,
        node_id: int,
    ) -> List[TaskItem]:
        """
        为节点自动创建待办任务。

        根据节点的 task_template 配置，自动创建待办任务。

        Args:
            instance_id: 流程实例ID
            node_id: 节点ID

        Returns:
            List[TaskItem]: 创建的任务列表
        """
        # 获取节点配置
        node = await self.db.get(WorkflowNode, node_id)
        if not node or not node.auto_create_task:
            return []

        # 解析任务模板
        try:
            task_templates = json.loads(node.task_template) if node.task_template else []
        except json.JSONDecodeError:
            task_templates = []

        if not task_templates:
            # 如果没有任务模板，创建一个默认任务
            task_templates = [
                {
                    "name": f"{node.node_name} - 待办任务",
                    "type": "MATERIAL_SUBMIT",
                }
            ]

        created_tasks = []
        for task_template in task_templates:
            task = TaskItem(
                instance_id=instance_id,
                node_id=node_id,
                task_name=task_template.get("name", "待办任务"),
                task_type=task_template.get("type", "MATERIAL_SUBMIT"),
                status="PENDING",
                deadline=datetime.now() + timedelta(days=node.max_duration or 30),
            )
            self.db.add(task)
            created_tasks.append(task)

        await self.db.flush()

        logger.info(f"为节点 {node.node_name} 创建了 {len(created_tasks)} 个待办任务")

        return created_tasks

    async def check_overdue_tasks(self) -> int:
        """
        检查逾期任务。

        查找所有 deadline < now() 且 status != APPROVED 的任务，
        更新 is_overdue = True，并发送逾期通知。

        Returns:
            int: 更新的任务数量
        """
        now = datetime.now()

        # 查找逾期的任务
        result = await self.db.execute(
            select(TaskItem)
            .where(
                and_(
                    TaskItem.deadline < now,
                    TaskItem.status.in_(["PENDING", "SUBMITTED"]),
                    TaskItem.is_overdue == False,
                )
            )
        )
        overdue_tasks = result.scalars().all()

        updated_count = 0
        for task in overdue_tasks:
            task.is_overdue = True
            task.status = "OVERDUE"
            task.updated_at = now

            # 发送逾期通知
            await self.send_notification(
                recipient_id=task.assigned_to,
                type="OVERDUE_ALERT",
                title="任务已逾期",
                content=f"任务「{task.task_name}」已逾期，请立即处理！",
                related_type="task",
                related_id=task.id,
            )

            updated_count += 1

        if updated_count > 0:
            await self.db.commit()
            logger.info(f"更新了 {updated_count} 个逾期任务")

        return updated_count

    async def send_notification(
        self,
        recipient_id: int,
        type: str,
        title: str,
        content: str,
        sender_id: Optional[int] = None,
        related_type: Optional[str] = None,
        related_id: Optional[int] = None,
    ) -> Notification:
        """
        发送通知。

        Args:
            recipient_id: 接收人ID
            type: 通知类型
            title: 通知标题
            content: 通知内容
            sender_id: 发送人ID（系统为None）
            related_type: 关联对象类型
            related_id: 关联对象ID

        Returns:
            Notification: 创建的通知
        """
        notification = Notification(
            recipient_id=recipient_id,
            sender_id=sender_id,
            type=type,
            title=title,
            content=content,
            related_type=related_type,
            related_id=related_id,
        )
        self.db.add(notification)
        await self.db.flush()

        return notification

    async def get_instance_progress(
        self,
        instance_id: int,
    ) -> Dict:
        """
        获取流程实例的进度信息。

        Args:
            instance_id: 流程实例ID

        Returns:
            Dict: 进度信息
        """
        instance = await self.db.get(WorkflowInstance, instance_id)
        if not instance:
            raise ValueError(f"流程实例不存在: {instance_id}")

        # 获取所有节点
        result = await self.db.execute(
            select(WorkflowNode)
            .where(WorkflowNode.template_id == instance.template_id)
            .order_by(WorkflowNode.node_order)
        )
        all_nodes = result.scalars().all()

        # 获取当前节点顺序
        current_node = await self.db.get(WorkflowNode, instance.current_node_id)
        current_order = current_node.node_order if current_node else 0

        # 计算进度百分比
        total_nodes = len(all_nodes)
        completed_nodes = current_order - 1  # 当前节点还没完成
        progress = (completed_nodes / total_nodes * 100) if total_nodes > 0 else 0

        return {
            "instance_id": instance_id,
            "current_node_name": current_node.node_name if current_node else "未知",
            "current_node_order": current_order,
            "total_nodes": total_nodes,
            "completed_nodes": completed_nodes,
            "progress_percentage": round(progress, 2),
            "status": instance.status,
        }
