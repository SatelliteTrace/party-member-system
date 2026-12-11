"""
演示数据创建脚本 - 支部工作管理台账系统

运行此脚本将创建：
1. 党员发展流程模板和节点配置
2. 3-5个演示用的党员/发展对象
3. 对应的流程实例和待办任务

使用方法：
    python create_demo_data.py
"""
import asyncio
import sys
from datetime import datetime, timedelta
from typing import List

# 添加项目路径
sys.path.insert(0, "..")

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import async_engine, get_db
from app.models import (
    Base,
    User,
    PartyMember,
    WorkflowTemplate,
    WorkflowNode,
    WorkflowInstance,
    TaskItem,
    Notification,
)


# 演示数据定义
DEMO_WORKFLOW_NODES = [
    {
        "node_code": "SUBMIT_APPLICATION",
        "node_name": "递交入党申请书",
        "node_order": 1,
        "task_template": '[{"name": "提交入党申请书", "type": "MATERIAL_SUBMIT"}]',
        "warning_days": 3,
        "max_duration": 30,
    },
    {
        "node_code": "ACTIVATE_CANDIDATE",
        "node_name": "确定为入党积极分子",
        "node_order": 2,
        "task_template": '[{"name": "填写入党积极分子考察表", "type": "MATERIAL_SUBMIT"}, {"name": "召开支部委员会研究", "type": "OFFLINE_MEETING"}]',
        "warning_days": 3,
        "max_duration": 60,
    },
    {
        "node_code": "DEVELOPMENT_CANDIDATE",
        "node_name": "确定为发展对象",
        "node_order": 3,
        "task_template": '[{"name": "进行政治审查", "type": "MATERIAL_SUBMIT"}, {"name": "开展短期集中培训", "type": "OFFLINE_MEETING"}, {"name": "提交支委会会议记录", "type": "MATERIAL_SUBMIT"}]',
        "warning_days": 3,
        "max_duration": 90,
    },
    {
        "node_code": "PREPARATORY_MEMBER",
        "node_name": "接收为预备党员",
        "node_order": 4,
        "task_template": '[{"name": "填写《中国共产党入党志愿书》", "type": "MATERIAL_SUBMIT"}, {"name": "召开支部大会讨论", "type": "OFFLINE_MEETING"}, {"name": "上级党委派人谈话", "type": "OFFLINE_MEETING"}, {"name": "上级党委审批", "type": "APPROVAL"}]',
        "warning_days": 3,
        "max_duration": 60,
    },
    {
        "node_code": "FULL_MEMBER",
        "node_name": "预备党员转正",
        "node_order": 5,
        "task_template": '[{"name": "提交转正申请", "type": "MATERIAL_SUBMIT"}, {"name": "召开支部大会讨论", "type": "OFFLINE_MEETING"}, {"name": "上级党委审批", "type": "APPROVAL"}]',
        "warning_days": 3,
        "max_duration": 30,
    },
]

DEMO_PARTY_MEMBERS = [
    {
        "name": "张三",
        "gender": "男",
        "birth_date": datetime(2000, 5, 15),
        "department": "会计学院学生第一党支部",
        "member_type": "DEVELOPMENT_CANDIDATE",  # 发展对象
        "current_stage": "DEVELOPMENT_CANDIDATE",
    },
    {
        "name": "李四",
        "gender": "女",
        "birth_date": datetime(1999, 8, 22),
        "department": "会计学院学生第二党支部",
        "member_type": "PREPARATORY",  # 预备党员
        "current_stage": "PREPARATORY_MEMBER",
    },
    {
        "name": "王五",
        "gender": "男",
        "birth_date": datetime(2001, 3, 10),
        "department": "会计学院教工党支部",
        "member_type": "APPLICANT",  # 申请人
        "current_stage": "SUBMIT_APPLICATION",
    },
    {
        "name": "赵六",
        "gender": "女",
        "birth_date": datetime(2000, 11, 5),
        "department": "会计学院学生第一党支部",
        "member_type": "ACTIVE_CANDIDATE",  # 积极分子
        "current_stage": "ACTIVATE_CANDIDATE",
    },
    {
        "name": "孙七",
        "gender": "男",
        "birth_date": datetime(1998, 7, 18),
        "department": "会计学院学生第二党支部",
        "member_type": "FULL_MEMBER",  # 正式党员
        "current_stage": "FULL_MEMBER",
    },
]


async def create_tables():
    """创建所有表"""
    print("📦 创建数据库表...")
    async with async_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    print("✅ 数据库表创建完成")


async def create_workflow_template(db: Session) -> WorkflowTemplate:
    """创建党员发展流程模板"""
    print("\n📋 创建流程模板...")

    # 检查是否已存在
    result = await db.execute(
        select(WorkflowTemplate).where(WorkflowTemplate.name == "党员发展流程")
    )
    existing = result.scalar_one_or_none()

    if existing:
        print(f"  ⚠️  模板已存在 (ID: {existing.id})，跳过创建")
        return existing

    # 创建模板
    template = WorkflowTemplate(
        name="党员发展流程",
        description="标准的党员发展工作流程，包含从递交申请到转正的完整流程",
        is_active=True,
    )
    db.add(template)
    await db.flush()  # 获取ID

    print(f"  ✅ 模板创建成功 (ID: {template.id})")

    # 创建节点
    print("\n📍 创建流程节点...")
    for node_data in DEMO_WORKFLOW_NODES:
        node = WorkflowNode(
            template_id=template.id,
            node_code=node_data["node_code"],
            node_name=node_data["node_name"],
            node_order=node_data["node_order"],
            auto_create_task=True,
            task_template=node_data["task_template"],
            warning_days=node_data["warning_days"],
            max_duration=node_data["max_duration"],
        )
        db.add(node)

    await db.commit()
    print(f"  ✅ 创建了 {len(DEMO_WORKFLOW_NODES)} 个流程节点")

    return template


async def create_party_members(db: Session, template: WorkflowTemplate):
    """创建演示党员数据"""
    print("\n👥 创建演示党员数据...")

    # 获取第一个节点（用于创建流程实例）
    result = await db.execute(
        select(WorkflowNode)
        .where(WorkflowNode.template_id == template.id)
        .order_by(WorkflowNode.node_order)
    )
    nodes = result.scalars().all()
    node_map = {node.node_code: node for node in nodes}

    created_count = 0
    for member_data in DEMO_PARTY_MEMBERS:
        # 检查是否已存在
        result = await db.execute(
            select(PartyMember).where(PartyMember.name == member_data["name"])
        )
        existing = result.scalar_one_or_none()

        if existing:
            print(f"  ⚠️  党员 {member_data['name']} 已存在，跳过")
            continue

        # 创建党员
        member = PartyMember(
            name=member_data["name"],
            gender=member_data["gender"],
            birth_date=member_data["birth_date"],
            department=member_data["department"],
            member_type=member_data["member_type"],
            current_stage=member_data["current_stage"],
            source_system="demo",
        )
        db.add(member)
        await db.flush()  # 获取ID

        # 创建流程实例
        current_node = node_map.get(member_data["current_stage"])
        if current_node:
            instance = WorkflowInstance(
                member_id=member.id,
                template_id=template.id,
                current_node_id=current_node.id,
                status="IN_PROGRESS",
                started_at=datetime.now() - timedelta(days=30),  # 30天前开始
            )
            db.add(instance)
            await db.flush()  # 获取ID

            # 为当前节点创建待办任务
            await create_tasks_for_node(db, instance, current_node)

            print(f"  ✅ 创建党员 {member_data['name']} 的流程实例 (节点: {current_node.node_name})")
            created_count += 1
        else:
            print(f"  ⚠️  未找到节点 {member_data['current_stage']}，跳过流程创建")

    await db.commit()
    print(f"\n✅ 成功创建 {created_count} 个党员数据及流程实例")


async def create_tasks_for_node(db: Session, instance: WorkflowInstance, node: WorkflowNode):
    """为节点创建待办任务"""
    import json

    try:
        task_templates = json.loads(node.task_template)
    except Exception:
        task_templates = [{"name": f"{node.node_name} - 待办任务", "type": "MATERIAL_SUBMIT"}]

    for task_template in task_templates:
        task = TaskItem(
            instance_id=instance.id,
            node_id=node.id,
            task_name=task_template["name"],
            task_type=task_template["type"],
            status="PENDING",
            deadline=datetime.now() + timedelta(days=node.max_duration or 30),
        )
        db.add(task)

    await db.flush()


async def create_notifications(db: Session):
    """创建演示通知数据"""
    print("\n🔔 创建演示通知...")

    # 获取第一个用户
    result = await db.execute(select(User).limit(1))
    user = result.scalar_one_or_none()

    if not user:
        print("  ⚠️  未找到用户，跳过通知创建")
        return

    notifications = [
        Notification(
            recipient_id=user.id,
            type="TASK_ASSIGNED",
            title="新任务待处理",
            content="您有新的待办任务：提交支委会会议记录",
            related_type="task",
            related_id=1,
        ),
        Notification(
            recipient_id=user.id,
            type="DEADLINE_WARNING",
            title="任务即将到期",
            content="任务「进行政治审查」将在3天后到期，请尽快处理",
            related_type="task",
            related_id=2,
        ),
        Notification(
            recipient_id=user.id,
            type="TASK_APPROVED",
            title="任务审批通过",
            content="您的任务「提交入党申请书」已通过审批",
            related_type="task",
            related_id=3,
        ),
    ]

    for notification in notifications:
        db.add(notification)

    await db.commit()
    print(f"  ✅ 创建了 {len(notifications)} 条演示通知")


async def main():
    """主函数"""
    print("=" * 60)
    print("🚀 支部工作管理台账系统 - 演示数据创建脚本")
    print("=" * 60)

    # 1. 创建表
    await create_tables()

    # 2. 创建流程模板和节点
    async with async_engine.begin() as conn:
        # 使用新的session
        from sqlalchemy.orm import sessionmaker
        AsyncSession = sessionmaker(async_engine, class_=Session, expire_on_commit=False)

        async with AsyncSession() as db:
            template = await create_workflow_template(db)

            # 3. 创建党员数据和流程实例
            await create_party_members(db, template)

            # 4. 创建通知
            await create_notifications(db)

    print("\n" + "=" * 60)
    print("✅ 演示数据创建完成！")
    print("=" * 60)
    print("\n下一步：")
    print("  1. 启动后端服务: cd backend && uvicorn backend.app.main:app --reload")
    print("  2. 启动前端服务: cd frontend && npm run dev")
    print("  3. 访问 http://localhost:3000 查看效果")
    print("")


if __name__ == "__main__":
    asyncio.run(main())
