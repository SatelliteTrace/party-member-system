"""首批只读党建工具。所有结果都按当前用户进行隔离。"""
from __future__ import annotations

from sqlalchemy import select

from ..models import PartyMember, PartyMemberProfile, TaskItem, UploadedFile, WorkflowInstance
from ..services.rag import _retrieve
from ..services.quiz import generate_quiz
from .contracts import AgentContext, AgentTool
from .registry import ToolRegistry


async def search_party_knowledge(args: dict, ctx: AgentContext) -> dict:
    query = str(args.get("query", "")).strip()
    if not query:
        return {"error": "query 不能为空"}
    chunks = await _retrieve(
        query,
        use_knowledge=True,
        use_web=bool(args.get("include_web", False)),
        db=ctx.db,
    )
    return {
        "query": query,
        "results": [
            {
                "source": c.source.value,
                "title": c.title,
                "content": c.content[:1800],
                "url": c.url,
            }
            for c in chunks[:8]
        ],
    }


async def get_my_party_profile(_args: dict, ctx: AgentContext) -> dict:
    result = await ctx.db.execute(
        select(PartyMemberProfile).where(PartyMemberProfile.user_id == ctx.user.id)
    )
    profile = result.scalar_one_or_none()
    if profile is None:
        return {"found": False, "message": "当前用户尚未建立党员档案"}
    fields = (
        "student_id", "department", "major_class", "political_status",
        "application_date", "activist_date", "development_date",
        "preparatory_date", "full_member_date", "party_branch",
    )
    return {
        "found": True,
        "profile": {name: str(getattr(profile, name) or "") for name in fields},
    }


async def list_my_tasks(args: dict, ctx: AgentContext) -> dict:
    limit = min(max(int(args.get("limit", 10)), 1), 30)
    stmt = (
        select(TaskItem)
        .where(TaskItem.assigned_to == ctx.user.id)
        .order_by(TaskItem.created_at.desc())
        .limit(limit)
    )
    if args.get("status"):
        stmt = stmt.where(TaskItem.status == str(args["status"]).upper())
    result = await ctx.db.execute(stmt)
    return {
        "tasks": [
            {
                "id": task.id,
                "name": task.task_name,
                "type": task.task_type,
                "status": task.status,
                "deadline": task.deadline.isoformat() if task.deadline else None,
            }
            for task in result.scalars().all()
        ]
    }


async def get_workflow_status(args: dict, ctx: AgentContext) -> dict:
    instance_id = int(args.get("instance_id", 0))
    result = await ctx.db.execute(
        select(WorkflowInstance, PartyMember.user_id)
        .join(PartyMember, WorkflowInstance.member_id == PartyMember.id)
        .where(WorkflowInstance.id == instance_id)
    )
    row = result.one_or_none()
    if row is None:
        return {"found": False}
    instance, owner_user_id = row
    # 普通用户只能查看关联到自己档案的流程；管理员可查看全部。
    if ctx.user.role != "admin" and owner_user_id != ctx.user.id:
        return {"found": False}
    return {
        "found": True,
        "instance_id": instance.id,
        "status": instance.status,
        "current_node": instance.current_node.node_name,
        "started_at": instance.started_at.isoformat() if instance.started_at else None,
    }


async def read_uploaded_files(_args: dict, ctx: AgentContext) -> dict:
    if not ctx.file_ids:
        return {"files": []}
    result = await ctx.db.execute(
        select(UploadedFile).where(
            UploadedFile.id.in_(ctx.file_ids), UploadedFile.user_id == ctx.user.id
        )
    )
    return {
        "files": [
            {"id": f.id, "name": f.original_name, "content": (f.parsed_text or "")[:6000]}
            for f in result.scalars().all()
        ]
    }


async def generate_party_quiz(args: dict, ctx: AgentContext) -> dict:
    topic = str(args.get("topic", "")).strip()
    if not topic:
        return {"error": "出题主题不能为空"}
    count = min(max(int(args.get("count", 5)), 1), 20)
    return await generate_quiz(
        topic,
        count,
        db=ctx.db,
        api_key=ctx.api_key,
        base_url=ctx.base_url,
        model=ctx.model,
        use_knowledge=True,
        use_web=bool(args.get("use_web", False)),
    )


def build_registry() -> ToolRegistry:
    registry = ToolRegistry()
    registry.register(AgentTool(
        name="search_party_knowledge",
        description="检索可信党建知识库；回答政策、理论、党史、组织生活和发展党员问题前优先调用。",
        parameters={
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "适合知识库检索的简明问题"},
                "include_web": {"type": "boolean", "description": "是否同时检索白名单党建网站"},
            },
            "required": ["query"],
            "additionalProperties": False,
        },
        handler=search_party_knowledge,
    ))
    registry.register(AgentTool(
        name="get_my_party_profile",
        description="读取当前用户自己的党员发展档案与关键时间线。",
        parameters={"type": "object", "properties": {}, "additionalProperties": False},
        handler=get_my_party_profile,
    ))
    registry.register(AgentTool(
        name="list_my_tasks",
        description="查询当前用户的党建待办任务。",
        parameters={
            "type": "object",
            "properties": {
                "status": {"type": "string", "description": "可选任务状态"},
                "limit": {"type": "integer", "minimum": 1, "maximum": 30},
            },
            "additionalProperties": False,
        },
        handler=list_my_tasks,
    ))
    registry.register(AgentTool(
        name="get_workflow_status",
        description="查询一个党员发展工作流实例当前所处节点。",
        parameters={
            "type": "object",
            "properties": {"instance_id": {"type": "integer"}},
            "required": ["instance_id"],
            "additionalProperties": False,
        },
        handler=get_workflow_status,
    ))
    registry.register(AgentTool(
        name="generate_party_quiz",
        description="当用户表达出题、测验、练习、考考我等意图时，生成可交互的党建四选一测验。不要只返回文本题目。",
        parameters={
            "type": "object",
            "properties": {
                "topic": {"type": "string", "description": "从用户表达中提取的出题主题"},
                "count": {"type": "integer", "minimum": 1, "maximum": 20, "default": 5},
                "use_web": {"type": "boolean", "default": False},
            },
            "required": ["topic"],
            "additionalProperties": False,
        },
        handler=generate_party_quiz,
    ))
    registry.register(AgentTool(
        name="read_uploaded_files",
        description="读取用户随本次请求附带的文件文本。",
        parameters={"type": "object", "properties": {}, "additionalProperties": False},
        handler=read_uploaded_files,
    ))
    return registry
