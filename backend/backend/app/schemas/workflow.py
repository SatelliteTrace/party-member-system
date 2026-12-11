"""
Pydantic schemas for 工作流管理台账系统.

包含：
- WorkflowTemplate: 流程模板
- WorkflowNode: 流程节点
- PartyMember: 党员/发展对象
- WorkflowInstance: 流程实例
- TaskItem: 待办任务
- Notification: 通知
"""
from __future__ import annotations

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field


# ==================== WorkflowTemplate ====================

class WorkflowTemplateBase(BaseModel):
    """流程模板基础schema"""
    name: str = Field(..., description="模板名称")
    description: Optional[str] = Field(None, description="模板描述")
    is_active: bool = Field(True, description="是否激活")


class WorkflowTemplateCreate(WorkflowTemplateBase):
    """创建流程模板"""
    nodes: Optional[List["WorkflowNodeCreate"]] = Field(None, description="节点配置")


class WorkflowTemplateUpdate(BaseModel):
    """更新流程模板"""
    name: Optional[str] = Field(None, description="模板名称")
    description: Optional[str] = Field(None, description="模板描述")
    is_active: Optional[bool] = Field(None, description="是否激活")


class WorkflowTemplateResponse(WorkflowTemplateBase):
    """流程模板响应"""
    id: int
    created_at: datetime
    updated_at: datetime
    node_count: int = Field(0, description="节点数量")

    class Config:
        from_attributes = True


# ==================== WorkflowNode ====================

class WorkflowNodeBase(BaseModel):
    """流程节点基础schema"""
    node_code: str = Field(..., description="节点编码")
    node_name: str = Field(..., description="节点名称")
    node_order: int = Field(..., description="节点顺序")
    auto_create_task: bool = Field(True, description="是否自动创建待办")
    task_template: Optional[str] = Field(None, description="待办任务模板JSON")
    warning_days: int = Field(3, description="提前提醒天数")
    max_duration: Optional[int] = Field(None, description="节点最大持续时间（天）")


class WorkflowNodeCreate(WorkflowNodeBase):
    """创建流程节点"""
    pass


class WorkflowNodeUpdate(BaseModel):
    """更新流程节点"""
    node_code: Optional[str] = Field(None, description="节点编码")
    node_name: Optional[str] = Field(None, description="节点名称")
    node_order: Optional[int] = Field(None, description="节点顺序")
    auto_create_task: Optional[bool] = Field(None, description="是否自动创建待办")
    task_template: Optional[str] = Field(None, description="待办任务模板JSON")
    warning_days: Optional[int] = Field(None, description="提前提醒天数")
    max_duration: Optional[int] = Field(None, description="节点最大持续时间（天）")


class WorkflowNodeResponse(WorkflowNodeBase):
    """流程节点响应"""
    id: int
    template_id: int
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


# ==================== PartyMember ====================

class PartyMemberBase(BaseModel):
    """党员基础schema"""
    name: str = Field(..., description="姓名")
    gender: Optional[str] = Field(None, description="性别")
    birth_date: Optional[datetime] = Field(None, description="出生日期")
    join_date: Optional[datetime] = Field(None, description="入党日期")
    member_type: str = Field(..., description="成员类型")
    current_stage: Optional[str] = Field(None, description="当前阶段编码")
    phone: Optional[str] = Field(None, description="联系电话")
    email: Optional[str] = Field(None, description="邮箱")
    department: Optional[str] = Field(None, description="所属支部/部门")
    source_system: str = Field("manual", description="数据来源")


class PartyMemberCreate(PartyMemberBase):
    """创建党员"""
    pass


class PartyMemberUpdate(BaseModel):
    """更新党员"""
    name: Optional[str] = Field(None, description="姓名")
    gender: Optional[str] = Field(None, description="性别")
    birth_date: Optional[datetime] = Field(None, description="出生日期")
    join_date: Optional[datetime] = Field(None, description="入党日期")
    member_type: Optional[str] = Field(None, description="成员类型")
    current_stage: Optional[str] = Field(None, description="当前阶段编码")
    phone: Optional[str] = Field(None, description="联系电话")
    email: Optional[str] = Field(None, description="邮箱")
    department: Optional[str] = Field(None, description="所属支部/部门")
    source_system: Optional[str] = Field(None, description="数据来源")


class PartyMemberResponse(PartyMemberBase):
    """党员响应"""
    id: int
    created_at: datetime
    updated_at: datetime
    active_instance_id: Optional[int] = Field(None, description="进行中的流程实例ID")

    class Config:
        from_attributes = True


# ==================== WorkflowInstance ====================

class WorkflowInstanceBase(BaseModel):
    """流程实例基础schema"""
    member_id: int = Field(..., description="党员/发展对象ID")
    template_id: int = Field(..., description="流程模板ID")
    current_node_id: int = Field(..., description="当前节点ID")


class WorkflowInstanceCreate(WorkflowInstanceBase):
    """创建流程实例"""
    pass


class WorkflowInstanceUpdate(BaseModel):
    """更新流程实例"""
    current_node_id: Optional[int] = Field(None, description="当前节点ID")
    status: Optional[str] = Field(None, description="状态")
    completed_at: Optional[datetime] = Field(None, description="完成时间")


class WorkflowInstanceResponse(WorkflowInstanceBase):
    """流程实例响应"""
    id: int
    status: str
    started_at: datetime
    completed_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime
    # 关联数据
    member_name: Optional[str] = Field(None, description="党员姓名")
    template_name: Optional[str] = Field(None, description="模板名称")
    current_node_name: Optional[str] = Field(None, description="当前节点名称")
    progress_percentage: Optional[float] = Field(None, description="进度百分比")

    class Config:
        from_attributes = True


class WorkflowInstanceDetail(WorkflowInstanceResponse):
    """流程实例详情（包含任务和节点历史）"""
    tasks: List["TaskItemResponse"] = Field(default_factory=list)
    node_history: List[dict] = Field(default_factory=list)

    class Config:
        from_attributes = True


# ==================== TaskItem ====================

class TaskItemBase(BaseModel):
    """任务基础schema"""
    instance_id: int = Field(..., description="流程实例ID")
    node_id: int = Field(..., description="所属节点ID")
    task_name: str = Field(..., description="任务名称")
    task_type: str = Field(..., description="任务类型")
    assigned_to: Optional[int] = Field(None, description="分配给谁（用户ID）")
    assigned_role: Optional[str] = Field(None, description="分配给什么角色")
    deadline: Optional[datetime] = Field(None, description="截止时间")


class TaskItemCreate(TaskItemBase):
    """创建任务"""
    pass


class TaskItemUpdate(BaseModel):
    """更新任务"""
    task_name: Optional[str] = Field(None, description="任务名称")
    task_type: Optional[str] = Field(None, description="任务类型")
    assigned_to: Optional[int] = Field(None, description="分配给谁（用户ID）")
    assigned_role: Optional[str] = Field(None, description="分配给什么角色")
    status: Optional[str] = Field(None, description="状态")
    deadline: Optional[datetime] = Field(None, description="截止时间")
    rejection_reason: Optional[str] = Field(None, description="驳回理由")


class TaskItemSubmit(BaseModel):
    """提交任务"""
    material_file_id: Optional[str] = Field(None, description="材料文件ID")
    comment: Optional[str] = Field(None, description="备注")


class TaskItemApprove(BaseModel):
    """审批通过"""
    comment: Optional[str] = Field(None, description="审批意见")


class TaskItemReject(BaseModel):
    """审批驳回"""
    reason: str = Field(..., description="驳回理由")


class TaskItemResponse(TaskItemBase):
    """任务响应"""
    id: int
    status: str
    submitted_at: Optional[datetime] = None
    approved_at: Optional[datetime] = None
    approved_by: Optional[int] = None
    rejection_reason: Optional[str] = None
    is_overdue: bool = False
    created_at: datetime
    updated_at: datetime
    # 关联数据
    member_name: Optional[str] = Field(None, description="党员姓名")
    node_name: Optional[str] = Field(None, description="节点名称")
    days_until_deadline: Optional[int] = Field(None, description="距离截止日期天数")

    class Config:
        from_attributes = True


# ==================== Notification ====================

class NotificationBase(BaseModel):
    """通知基础schema"""
    recipient_id: int = Field(..., description="接收人ID")
    type: str = Field(..., description="通知类型")
    title: str = Field(..., description="通知标题")
    content: Optional[str] = Field(None, description="通知内容")
    related_type: Optional[str] = Field(None, description="关联对象类型")
    related_id: Optional[int] = Field(None, description="关联对象ID")


class NotificationCreate(NotificationBase):
    """创建通知"""
    sender_id: Optional[int] = Field(None, description="发送人ID")
    pass


class NotificationUpdate(BaseModel):
    """更新通知"""
    is_read: Optional[bool] = Field(None, description="是否已读")


class NotificationResponse(NotificationBase):
    """通知响应"""
    id: int
    sender_id: Optional[int] = None
    is_read: bool = False
    read_at: Optional[datetime] = None
    created_at: datetime

    class Config:
        from_attributes = True


# ==================== 统计和仪表盘 ====================

class DashboardStats(BaseModel):
    """工作台统计数据"""
    pending_tasks: int = Field(0, description="待办任务数")
    pending_approvals: int = Field(0, description="待审批数")
    overdue_tasks: int = Field(0, description="逾期任务数")
    active_instances: int = Field(0, description="进行中的流程实例数")


class WorkflowProgress(BaseModel):
    """流程进度"""
    instance_id: int
    member_name: str
    template_name: str
    current_node_name: str
    progress_percentage: float
    status: str
    upcoming_deadline: Optional[datetime] = None
    overdue_count: int = 0

    class Config:
        from_attributes = True
