"""2026年接收预备党员及转正标准流程模板。"""
from __future__ import annotations

import json
from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..models import TaskItem, WorkflowInstance, WorkflowNode, WorkflowTemplate

TEMPLATE_NAME = "发展对象接收预备党员及转正流程（2026）"

NODES = [
    ("PRECHECK", "预审公示结束与领取材料", 1, 3, [
        ("确认预审公示期无异议", "CHECK"),
        ("领取《入党志愿书》《预备党员教育考察登记表》", "MATERIAL_RECEIVE"),
        ("领取盖章表决票及票决汇总", "MATERIAL_RECEIVE"),
    ]),
    ("VOLUNTEER_DRAFT", "填写并审核入党志愿书草稿", 2, 7, [
        ("发展对象填写入党志愿书电子草稿", "MATERIAL_SUBMIT"),
        ("组织委员及入党介绍人审核草稿", "APPROVAL"),
    ]),
    ("MEMBER_MEETING", "召开接收预备党员大会", 3, 14, [
        ("提前预约组织员列席", "APPOINTMENT"),
        ("核验正式党员到会及表决人数", "CHECK"),
        ("上传党员大会记录、表决票和票决汇总", "MATERIAL_SUBMIT"),
    ]),
    ("ORGANIZER_TALK", "组织员发展谈话", 4, 7, [
        ("预约发展谈话时间", "APPOINTMENT"),
        ("携带志愿书、考察登记表及电子草稿参加谈话", "CHECK"),
    ]),
    ("ARCHIVE_FORM", "书记填写材料并归档", 5, 5, [
        ("填写《入党志愿书》", "MATERIAL_SUBMIT"),
        ("填写《预备党员教育考察登记表》自然情况", "MATERIAL_SUBMIT"),
        ("材料交组织员放入党员档案", "ARCHIVE"),
    ]),
    ("PARTY_COMMITTEE", "报学院党委审批及学校备案", 6, 7, [
        ("提交《党员大会记录》", "MATERIAL_SUBMIT"),
        ("提交《关于提请审批接收预备党员的汇报》", "MATERIAL_SUBMIT"),
        ("记录学院党委审批及学校备案结果", "APPROVAL"),
    ]),
    ("E_SYSTEM", "党员E系统材料上传", 7, 7, [
        ("党员大会后一周内上传全部材料", "MATERIAL_SUBMIT"),
        ("在党员E系统提请党委审批", "APPROVAL"),
    ]),
    ("PREPARATORY_EDU", "预备党员教育培养考察", 8, 365, [
        ("通知本人及支部全体党员", "NOTICE"),
        ("每三个月检查思想汇报", "RECURRING_CHECK"),
        ("每半年填写教育考察登记表", "RECURRING_CHECK"),
    ]),
    ("OATH", "预备党员入党宣誓", 9, 30, [
        ("参加入党宣誓仪式", "EVENT"),
        ("上传宣誓照片至党员E先锋系统", "MATERIAL_SUBMIT"),
    ]),
    ("PREPARATORY_TRAINING", "预备党员党校培训", 10, 365, [
        ("参加预备党员党校培训", "TRAINING"),
        ("上传结业证书并归档", "MATERIAL_SUBMIT"),
    ]),
    ("TRANSFER_APPLICATION", "提交转正申请", 11, 358, [
        ("预备期结束前七天提交手写转正申请书", "MATERIAL_SUBMIT"),
    ]),
    ("TRANSFER_PRECHECK", "转正预审", 12, 14, [
        ("征集党员群众意见", "OPINION"),
        ("征求入党介绍人意见并召开支委会", "MEETING"),
        ("汇总全部党员档案材料", "ARCHIVE"),
        ("提交《党员档案移交清单》", "MATERIAL_SUBMIT"),
        ("提交《预备党员转正公示书》并申请预审", "MATERIAL_SUBMIT"),
    ]),
]


async def ensure_standard_template(db: AsyncSession) -> WorkflowTemplate:
    result = await db.execute(select(WorkflowTemplate).where(WorkflowTemplate.name == TEMPLATE_NAME))
    template = result.scalar_one_or_none()
    if template:
        return template
    template = WorkflowTemplate(
        name=TEMPLATE_NAME,
        description="依据2026年度接收预备党员及后续程序提示配置；节点推进必须由管理员审核。",
        is_active=True,
    )
    db.add(template)
    await db.flush()
    for code, name, order, days, tasks in NODES:
        db.add(WorkflowNode(
            template_id=template.id,
            node_code=code,
            node_name=name,
            node_order=order,
            auto_create_task=True,
            max_duration=days,
            warning_days=min(3, days),
            task_template=json.dumps(
                [{"name": task_name, "type": task_type} for task_name, task_type in tasks],
                ensure_ascii=False,
            ),
        ))
    await db.flush()
    return template


async def create_standard_instance(
    db: AsyncSession, *, member_id: int, user_id: int, template: WorkflowTemplate
) -> WorkflowInstance:
    node_result = await db.execute(
        select(WorkflowNode)
        .where(WorkflowNode.template_id == template.id)
        .order_by(WorkflowNode.node_order)
        .limit(1)
    )
    first = node_result.scalar_one()
    instance = WorkflowInstance(
        member_id=member_id,
        template_id=template.id,
        current_node_id=first.id,
        status="IN_PROGRESS",
    )
    db.add(instance)
    await db.flush()
    tasks = json.loads(first.task_template or "[]")
    for item in tasks:
        db.add(TaskItem(
            instance_id=instance.id,
            node_id=first.id,
            task_name=item["name"],
            task_type=item["type"],
            assigned_to=user_id,
            assigned_role="member",
            status="PENDING",
            deadline=datetime.now() + timedelta(days=first.max_duration or 30),
        ))
    await db.flush()
    return instance
