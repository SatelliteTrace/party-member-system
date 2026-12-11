"""ORM 数据模型：用户、会话、消息、上传文件。"""
from __future__ import annotations

import uuid
from datetime import date, datetime

from sqlalchemy import JSON, BigInteger, Boolean, Date, DateTime, ForeignKey, Integer, Numeric, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base


def _uuid() -> str:
    return uuid.uuid4().hex


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    # 学号 —— 注册/登录的唯一编码，不可更改
    student_id: Mapped[str] = mapped_column(String(32), unique=True, index=True, nullable=False)
    # username 保留作为显示用途（向后兼容），不再用于登录
    username: Mapped[str] = mapped_column(String(64), default="")
    hashed_password: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(16), default="user")  # admin / user
    is_active: Mapped[bool] = mapped_column(default=True)
    must_change_password: Mapped[bool] = mapped_column(Boolean, default=False)
    # 用户资料扩展
    avatar: Mapped[str] = mapped_column(String(512), default="")  # 头像 URL（相对路径）
    display_name: Mapped[str] = mapped_column(String(64), default="")  # 显示名（可选）
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    sessions: Mapped[list["ChatSession"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    party_member_profile: Mapped["PartyMemberProfile | None"] = relationship(
        back_populates="user", uselist=False, cascade="all, delete-orphan"
    )


class ChatSession(Base):
    __tablename__ = "chat_sessions"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    title: Mapped[str] = mapped_column(String(128), default="新对话")
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )

    user: Mapped["User"] = relationship(back_populates="sessions")
    messages: Mapped[list["ChatMessage"]] = relationship(
        back_populates="session", cascade="all, delete-orphan", order_by="ChatMessage.id"
    )


class ChatMessage(Base):
    __tablename__ = "chat_messages"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_id: Mapped[str] = mapped_column(
        ForeignKey("chat_sessions.id", ondelete="CASCADE"), index=True
    )
    role: Mapped[str] = mapped_column(String(16))  # user / assistant / system
    content: Mapped[str] = mapped_column(Text)
    # 附加信息：引用的知识片段、上传文件 id、图片等
    meta: Mapped[dict | None] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    session: Mapped["ChatSession"] = relationship(back_populates="messages")


class UploadedFile(Base):
    __tablename__ = "uploaded_files"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    original_name: Mapped[str] = mapped_column(String(255))
    stored_path: Mapped[str] = mapped_column(String(512))
    file_type: Mapped[str] = mapped_column(String(32))  # pdf / docx / txt / image / ...
    mime_type: Mapped[str] = mapped_column(String(128), default="")
    size: Mapped[int] = mapped_column(Integer, default=0)
    # 解析后的文本内容（图片则为描述/空）
    parsed_text: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class ApiKey(Base):
    """API 密钥管理表 —— 后端集中管理各服务商 API Key。

    provider 取值：deepseek / ima / obsidian / web_search 等。
    支持同一 provider 配置多个 key（轮换/备份），通过 is_active 控制启用。
    """

    __tablename__ = "api_keys"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    provider: Mapped[str] = mapped_column(String(32), index=True)  # deepseek / ima / ...
    key_name: Mapped[str] = mapped_column(String(64), default="default")
    api_key: Mapped[str] = mapped_column(String(512))
    base_url: Mapped[str] = mapped_column(String(255), default="")
    model: Mapped[str] = mapped_column(String(64), default="")
    is_active: Mapped[bool] = mapped_column(default=True)
    # 额外配置（JSON）：IMA 的 client_id / kb_id 等 provider 特有字段
    extra: Mapped[dict | None] = mapped_column(JSON, default=None)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )


class WorkflowTemplate(Base):
    """工作流模板表"""
    __tablename__ = "workflow_templates"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )

    # 关系
    nodes: Mapped[list["WorkflowNode"]] = relationship(
        back_populates="template", cascade="all, delete-orphan"
    )
    instances: Mapped[list["WorkflowInstance"]] = relationship(
        back_populates="template", cascade="all, delete-orphan"
    )


class WorkflowNode(Base):
    """流程节点配置表"""
    __tablename__ = "workflow_nodes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    template_id: Mapped[int] = mapped_column(ForeignKey("workflow_templates.id", ondelete="CASCADE"), index=True)
    node_code: Mapped[str] = mapped_column(String(64), nullable=False)
    node_name: Mapped[str] = mapped_column(String(128), nullable=False)
    node_order: Mapped[int] = mapped_column(Integer, nullable=False)
    auto_create_task: Mapped[bool] = mapped_column(Boolean, default=True)
    task_template: Mapped[str | None] = mapped_column(Text)  # JSON格式
    warning_days: Mapped[int] = mapped_column(Integer, default=3)
    max_duration: Mapped[int | None] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )

    # 关系
    template: Mapped["WorkflowTemplate"] = relationship(back_populates="nodes")
    instances: Mapped[list["WorkflowInstance"]] = relationship(
        back_populates="current_node"
    )
    tasks: Mapped[list["TaskItem"]] = relationship(
        back_populates="node", cascade="all, delete-orphan"
    )


class PartyMember(Base):
    """党员/发展对象基本信息表"""
    __tablename__ = "party_members"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    name: Mapped[str] = mapped_column(String(64), nullable=False)
    gender: Mapped[str | None] = mapped_column(String(16))
    birth_date: Mapped[datetime | None] = mapped_column(DateTime)
    join_date: Mapped[datetime | None] = mapped_column(DateTime)
    member_type: Mapped[str] = mapped_column(String(32), nullable=False)
    current_stage: Mapped[str | None] = mapped_column(String(64))
    phone: Mapped[str | None] = mapped_column(String(32))
    email: Mapped[str | None] = mapped_column(String(128))
    department: Mapped[str | None] = mapped_column(String(128))
    source_system: Mapped[str] = mapped_column(String(64), default="manual")
    source_data: Mapped[dict | None] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )

    # 关系
    instances: Mapped[list["WorkflowInstance"]] = relationship(
        back_populates="member", cascade="all, delete-orphan"
    )


class WorkflowInstance(Base):
    """工作流程实例表"""
    __tablename__ = "workflow_instances"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    member_id: Mapped[int] = mapped_column(ForeignKey("party_members.id", ondelete="CASCADE"), index=True)
    template_id: Mapped[int] = mapped_column(ForeignKey("workflow_templates.id"))
    current_node_id: Mapped[int] = mapped_column(ForeignKey("workflow_nodes.id"))
    status: Mapped[str] = mapped_column(String(32), default="IN_PROGRESS")
    started_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    completed_at: Mapped[datetime | None] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )

    # 关系
    member: Mapped["PartyMember"] = relationship(back_populates="instances")
    template: Mapped["WorkflowTemplate"] = relationship(back_populates="instances")
    current_node: Mapped["WorkflowNode"] = relationship(back_populates="instances")
    tasks: Mapped[list["TaskItem"]] = relationship(
        back_populates="instance", cascade="all, delete-orphan"
    )


class TaskItem(Base):
    """待办任务表"""
    __tablename__ = "task_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    instance_id: Mapped[int] = mapped_column(ForeignKey("workflow_instances.id", ondelete="CASCADE"), index=True)
    node_id: Mapped[int] = mapped_column(ForeignKey("workflow_nodes.id"))
    task_name: Mapped[str] = mapped_column(String(255), nullable=False)
    task_type: Mapped[str] = mapped_column(String(32), nullable=False)
    assigned_to: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    assigned_role: Mapped[str | None] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(32), default="PENDING")
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime)
    approved_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    rejection_reason: Mapped[str | None] = mapped_column(Text)
    deadline: Mapped[datetime | None] = mapped_column(DateTime)
    is_overdue: Mapped[bool] = mapped_column(Boolean, default=False)
    material_file_id: Mapped[str | None] = mapped_column(ForeignKey("uploaded_files.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )

    # 关系
    instance: Mapped["WorkflowInstance"] = relationship(back_populates="tasks")
    node: Mapped["WorkflowNode"] = relationship(back_populates="tasks")
    assignee: Mapped["User"] = relationship(foreign_keys=[assigned_to])
    approver: Mapped["User"] = relationship(foreign_keys=[approved_by])
    material_file: Mapped["UploadedFile"] = relationship()


class Notification(Base):
    """通知记录表"""
    __tablename__ = "notifications"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    recipient_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    sender_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    type: Mapped[str] = mapped_column(String(32), nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    content: Mapped[str | None] = mapped_column(Text)
    related_type: Mapped[str | None] = mapped_column(String(64))
    related_id: Mapped[int | None] = mapped_column(Integer)
    is_read: Mapped[bool] = mapped_column(Boolean, default=False)
    read_at: Mapped[datetime | None] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    # 关系
    recipient: Mapped["User"] = relationship(foreign_keys=[recipient_id])
    sender: Mapped["User"] = relationship(foreign_keys=[sender_id])


class ApprovalRecord(Base):
    """审批流转记录表"""
    __tablename__ = "approval_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    task_id: Mapped[int] = mapped_column(ForeignKey("task_items.id", ondelete="CASCADE"), index=True)
    approver_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    action: Mapped[str] = mapped_column(String(32), nullable=False)
    comment: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    # 关系
    task: Mapped["TaskItem"] = relationship()
    approver: Mapped["User"] = relationship()


class PartyMemberProfile(Base):
    """党员个人档案表（与 users 一对一）。

    记录学生基本信息、政治面貌、党员发展时间线等。
    用户自填 + 管理员可改。
    """
    __tablename__ = "party_member_profiles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True, index=True)

    # ===== 学生基本信息 =====
    student_id: Mapped[str] = mapped_column(String(32), default="")  # 学号
    department: Mapped[str] = mapped_column(String(64), default="")  # 院系
    major_class: Mapped[str] = mapped_column(String(64), default="")  # 专业班级
    enrollment_date: Mapped[date | None] = mapped_column(Date, nullable=True)  # 入学日期

    # ===== 人口统计 =====
    gender: Mapped[str] = mapped_column(String(8), default="")  # 性别
    ethnicity: Mapped[str] = mapped_column(String(32), default="")  # 民族
    birth_date: Mapped[date | None] = mapped_column(Date, nullable=True)  # 出生日期
    hometown: Mapped[str] = mapped_column(String(64), default="")  # 籍贯
    phone: Mapped[str] = mapped_column(String(32), default="")  # 联系电话
    email: Mapped[str] = mapped_column(String(128), default="")  # 邮箱

    # ===== 政治面貌 =====
    political_status: Mapped[str] = mapped_column(String(32), default="群众")
    # 群众 / 共青团员 / 入党申请人 / 入党积极分子 / 发展对象 / 预备党员 / 正式党员

    # ===== 党员发展时间线 =====
    application_date: Mapped[date | None] = mapped_column(Date, nullable=True)  # 递交入党申请书时间
    tuanya_tuiyou_date: Mapped[date | None] = mapped_column(Date, nullable=True)  # 团委推优时间
    activist_date: Mapped[date | None] = mapped_column(Date, nullable=True)  # 确定为积极分子时间
    activist_training_date: Mapped[date | None] = mapped_column(Date, nullable=True)  # 积极分子党校毕业时间
    development_date: Mapped[date | None] = mapped_column(Date, nullable=True)  # 确定为发展对象时间
    preparatory_date: Mapped[date | None] = mapped_column(Date, nullable=True)  # 确定为预备党员时间
    full_member_date: Mapped[date | None] = mapped_column(Date, nullable=True)  # 预备党员转正时间

    # ===== 组织关系 =====
    party_branch: Mapped[str] = mapped_column(String(64), default="")  # 所属党支部
    introducer: Mapped[str] = mapped_column(String(64), default="")  # 入党介绍人

    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now())

    # 关系
    user: Mapped["User"] = relationship(back_populates="party_member_profile")


class KnowledgeSourceSetting(Base):
    """知识库来源开关设置表。

    控制各知识库来源的启用/禁用状态，全局生效。
    - IMA 和 Obsidian 可独立开关
    - 两个都开启时，Obsidian 优先（为主），IMA 为辅
    - 两个都关闭时，前端"开启知识库"将提示无可用知识库
    """
    __tablename__ = "knowledge_source_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    source: Mapped[str] = mapped_column(String(32), unique=True, index=True)  # ima / obsidian
    is_enabled: Mapped[bool] = mapped_column(default=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now())


class PartyMaterial(Base):
    """党员发展材料台账；文件实体仍由 UploadedFile 统一管理。"""
    __tablename__ = "party_materials"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    member_id: Mapped[int] = mapped_column(ForeignKey("party_members.id", ondelete="CASCADE"), index=True)
    instance_id: Mapped[int | None] = mapped_column(ForeignKey("workflow_instances.id", ondelete="SET NULL"), index=True)
    task_id: Mapped[int | None] = mapped_column(ForeignKey("task_items.id", ondelete="SET NULL"), index=True)
    file_id: Mapped[str] = mapped_column(ForeignKey("uploaded_files.id", ondelete="RESTRICT"), index=True)
    category: Mapped[str] = mapped_column(String(64), index=True)
    title: Mapped[str] = mapped_column(String(255))
    version: Mapped[int] = mapped_column(Integer, default=1)
    status: Mapped[str] = mapped_column(String(32), default="SUBMITTED")
    uploaded_by: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    reviewed_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    review_comment: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime)


class AdminAuditLog(Base):
    """管理员关键操作审计日志。"""
    __tablename__ = "admin_audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    actor_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), index=True)
    action: Mapped[str] = mapped_column(String(64), index=True)
    target_type: Mapped[str] = mapped_column(String(64), index=True)
    target_id: Mapped[str] = mapped_column(String(64), default="")
    detail: Mapped[dict | None] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), index=True)


class DeepSeekUsageRecord(Base):
    """DeepSeek API 调用用量台账；仅保存密钥指纹，不保存密钥明文。"""

    __tablename__ = "deepseek_usage_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    workload: Mapped[str] = mapped_column(String(32), default="interactive", index=True)
    feature: Mapped[str] = mapped_column(String(64), default="其他模型调用", index=True)
    model: Mapped[str] = mapped_column(String(64), default="")
    key_fingerprint: Mapped[str] = mapped_column(String(16), default="", index=True)
    request_id: Mapped[str] = mapped_column(String(128), default="", index=True)
    prompt_tokens: Mapped[int] = mapped_column(Integer, default=0)
    completion_tokens: Mapped[int] = mapped_column(Integer, default=0)
    total_tokens: Mapped[int] = mapped_column(Integer, default=0)
    prompt_cache_hit_tokens: Mapped[int] = mapped_column(Integer, default=0)
    prompt_cache_miss_tokens: Mapped[int] = mapped_column(Integer, default=0)
    duration_ms: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), index=True)


class DeepSeekHistoricalUsage(Base):
    """功能上线前由DeepSeek平台账单/截图补录的月度聚合数据。"""

    __tablename__ = "deepseek_historical_usage"
    __table_args__ = (
        UniqueConstraint("period_start", "period_end", "model", name="uq_ds_history_period_model"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    period_start: Mapped[date] = mapped_column(Date, index=True)
    period_end: Mapped[date] = mapped_column(Date, index=True)
    model: Mapped[str] = mapped_column(String(64), index=True)
    request_count: Mapped[int] = mapped_column(Integer, default=0)
    total_tokens: Mapped[int] = mapped_column(BigInteger, default=0)
    amount_cny: Mapped[float | None] = mapped_column(Numeric(12, 2), nullable=True)
    source_type: Mapped[str] = mapped_column(String(32), default="platform_screenshot")
    source_note: Mapped[str] = mapped_column(String(255), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
