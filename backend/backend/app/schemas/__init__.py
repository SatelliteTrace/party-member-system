"""Pydantic 请求/响应模型。

注意：本目录是 schemas 包。原有 schemas.py 已合并到本 __init__.py，
以同时支持 `from ..schemas import X` 和 `from ..schemas.workflow import Y` 两种导入风格。
"""
from __future__ import annotations

from datetime import date, datetime
from typing import Any, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field


# 政治面貌枚举
PoliticalStatus = Literal[
    "群众",
    "共青团员",
    "入党申请人",
    "入党积极分子",
    "发展对象",
    "预备党员",
    "正式党员",
]


# ===== 认证 =====
class UserRegister(BaseModel):
    student_id: str = Field(min_length=3, max_length=32, description="学号，作为唯一登录编码")
    password: str = Field(min_length=6, max_length=128)


class UserLogin(BaseModel):
    student_id: str = Field(description="学号")
    password: str


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    role: str
    student_id: str
    username: str = ""
    must_change_password: bool = False


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    student_id: str
    username: str = ""
    role: str
    is_active: bool
    must_change_password: bool = False
    created_at: datetime
    avatar: str = ""
    display_name: str = ""


class UserUpdate(BaseModel):
    password: Optional[str] = None
    role: Optional[str] = None
    is_active: Optional[bool] = None
    # student_id 不可修改（学号是唯一编码）
    username: Optional[str] = None
    avatar: Optional[str] = None
    display_name: Optional[str] = None


class PasswordChange(BaseModel):
    current_password: str
    new_password: str = Field(min_length=8, max_length=128)


# ===== 对话 =====
class SessionCreate(BaseModel):
    title: Optional[str] = "新对话"


class SessionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    title: str
    created_at: datetime
    updated_at: datetime


class MessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    role: str
    content: str
    meta: Optional[Any] = None
    created_at: datetime


class MessageCreate(BaseModel):
    """前端发送一条消息。"""
    content: str
    # 可选：本次对话引用的文件 id 列表
    file_ids: list[str] = Field(default_factory=list)
    # 可选：是否启用知识库检索（默认 True）
    use_knowledge: bool = True
    # 可选：是否启用网页搜索（默认 False）
    use_web_search: bool = False
    # 可选：模型选择 deepseek-v4-flash / deepseek-v4-pro
    model: str = "deepseek-v4-flash"


# ===== 知识库检索结果 =====
class KnowledgeChunk(BaseModel):
    source: str  # ima / obsidian / web / file
    title: str
    content: str
    url: Optional[str] = None


class KnowledgeSearchResult(BaseModel):
    query: str
    chunks: list[KnowledgeChunk]


# ===== 上传 =====
class UploadOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    original_name: str
    file_type: str
    size: int
    created_at: datetime


# ===== 通用 =====
class GenericResp(BaseModel):
    detail: str


# ===== API 密钥管理 =====
class ApiKeyCreate(BaseModel):
    provider: str = Field(..., description="服务商：deepseek / ima / obsidian")
    key_name: str = Field(default="default", max_length=64)
    api_key: str = Field(..., max_length=512)
    base_url: str = Field(default="", max_length=255)
    model: str = Field(default="", max_length=64)
    is_active: bool = True


class ApiKeyUpdate(BaseModel):
    key_name: Optional[str] = None
    api_key: Optional[str] = None
    base_url: Optional[str] = None
    model: Optional[str] = None
    is_active: Optional[bool] = None


class ApiKeyOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    provider: str
    key_name: str
    # 出于安全考虑，列表接口只返回 key 的掩码
    api_key_masked: str = ""
    base_url: str
    model: str
    is_active: bool
    created_at: datetime
    updated_at: datetime


# ===== 党员个人档案 =====
class PartyMemberProfileOut(BaseModel):
    """党员个人档案响应模型。"""
    model_config = ConfigDict(from_attributes=True)
    id: int
    user_id: int
    # 学生基本信息
    student_id: str = ""
    department: str = ""
    major_class: str = ""
    enrollment_date: Optional[date] = None
    # 人口统计
    gender: str = ""
    ethnicity: str = ""
    birth_date: Optional[date] = None
    hometown: str = ""
    phone: str = ""
    email: str = ""
    # 政治面貌
    political_status: PoliticalStatus = "群众"
    # 党员发展时间线
    application_date: Optional[date] = None
    tuanya_tuiyou_date: Optional[date] = None
    activist_date: Optional[date] = None
    activist_training_date: Optional[date] = None
    development_date: Optional[date] = None
    preparatory_date: Optional[date] = None
    full_member_date: Optional[date] = None
    # 组织关系
    party_branch: str = ""
    introducer: str = ""
    # 时间戳
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


class PartyMemberProfileUpdate(BaseModel):
    """党员个人档案更新模型（全 Optional，支持部分更新）。"""
    # 学生基本信息
    student_id: Optional[str] = None
    department: Optional[str] = None
    major_class: Optional[str] = None
    enrollment_date: Optional[date] = None
    # 人口统计
    gender: Optional[str] = None
    ethnicity: Optional[str] = None
    birth_date: Optional[date] = None
    hometown: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[str] = None
    # 政治面貌
    political_status: Optional[PoliticalStatus] = None
    # 党员发展时间线
    application_date: Optional[date] = None
    tuanya_tuiyou_date: Optional[date] = None
    activist_date: Optional[date] = None
    activist_training_date: Optional[date] = None
    development_date: Optional[date] = None
    preparatory_date: Optional[date] = None
    full_member_date: Optional[date] = None
    # 组织关系
    party_branch: Optional[str] = None
    introducer: Optional[str] = None


class MeOut(UserOut):
    """GET /api/auth/me 的响应模型，在 UserOut 基础上附带党员档案。"""
    party_member_profile: Optional[PartyMemberProfileOut] = None
