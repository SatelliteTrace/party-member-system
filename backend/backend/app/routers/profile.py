"""党员个人档案路由。

提供：
- GET  /api/profile/party-member       获取当前用户档案
- PUT  /api/profile/party-member       更新当前用户档案（upsert）
- PUT  /api/profile/party-member/{uid} 管理员更新指定用户档案
- GET  /api/profile/all                管理员获取所有用户档案列表
"""
from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from ..database import get_db
from ..deps import get_current_user, require_admin
from ..models import PartyMemberProfile, User
from ..schemas import PartyMemberProfileOut, PartyMemberProfileUpdate

router = APIRouter(prefix="/api/profile", tags=["党员档案"])
logger = logging.getLogger(__name__)


async def _get_or_create_profile(db: AsyncSession, user_id: int, user: User | None = None) -> PartyMemberProfile:
    """获取用户的党员档案，不存在则创建空档案。

    创建/读取时自动用 users 表的 student_id 同步到 profile.student_id，
    确保 profile 表的学号始终与 users 表一致（以 users 表为准）。
    """
    result = await db.execute(
        select(PartyMemberProfile).where(PartyMemberProfile.user_id == user_id)
    )
    profile = result.scalar_one_or_none()
    if not profile:
        profile = PartyMemberProfile(
            user_id=user_id,
            student_id=user.student_id if user else "",
        )
        db.add(profile)
        await db.flush()
    elif user and profile.student_id != user.student_id:
        # 如果 users 表的学号已变更（如管理员迁移），同步到 profile
        profile.student_id = user.student_id
    return profile


@router.get("/party-member", response_model=PartyMemberProfileOut)
async def get_my_profile(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """获取当前用户的党员个人档案。学号自动从 users 表同步。"""
    profile = await _get_or_create_profile(db, user.id, user=user)
    await db.commit()
    await db.refresh(profile)
    return profile


@router.put("/party-member", response_model=PartyMemberProfileOut)
async def update_my_profile(
    body: PartyMemberProfileUpdate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """更新当前用户的党员个人档案（upsert）。

    注意：student_id 字段不可通过此接口修改，始终以 users 表为准。
    """
    profile = await _get_or_create_profile(db, user.id, user=user)

    # 仅更新非 None 的字段，排除 student_id（学号以 users 表为准，不可改）
    update_data = body.model_dump(exclude_unset=True)
    update_data.pop("student_id", None)
    for field, value in update_data.items():
        setattr(profile, field, value)

    # 确保学号与 users 表一致
    profile.student_id = user.student_id

    await db.commit()
    await db.refresh(profile)
    logger.info("党员档案更新: user=%s, fields=%s", user.id, list(update_data.keys()))
    return profile


@router.put("/party-member/{user_id}", response_model=PartyMemberProfileOut)
async def update_user_profile(
    user_id: int,
    body: PartyMemberProfileUpdate,
    admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """管理员更新指定用户的党员个人档案。

    注意：student_id 字段不可通过此接口修改，始终以 users 表为准。
    """
    result = await db.execute(select(User).where(User.id == user_id))
    target_user = result.scalar_one_or_none()
    if not target_user:
        raise HTTPException(status_code=404, detail="用户不存在")

    profile = await _get_or_create_profile(db, user_id, user=target_user)

    update_data = body.model_dump(exclude_unset=True)
    update_data.pop("student_id", None)
    for field, value in update_data.items():
        setattr(profile, field, value)

    # 确保学号与 users 表一致
    profile.student_id = target_user.student_id

    await db.commit()
    await db.refresh(profile)
    logger.info("管理员 %s 更新用户 %s 的党员档案, fields=%s", admin.id, user_id, list(update_data.keys()))
    return profile


@router.get("/all")
async def list_all_profiles(
    admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """管理员获取所有用户的党员档案列表（含用户基本信息）。

    返回格式：[{ user: {...}, profile: {...} }, ...]
    """
    from sqlalchemy import select as sa_select
    result = await db.execute(
        sa_select(User, PartyMemberProfile)
        .outerjoin(PartyMemberProfile, PartyMemberProfile.user_id == User.id)
        .where(User.role != "admin")
        .order_by(User.id)
    )
    rows = result.all()

    items = []
    for user, profile in rows:
        items.append({
            "user": {
                "id": user.id,
                "student_id": user.student_id,
                "username": user.username,
                "display_name": user.display_name,
                "role": user.role,
                "is_active": user.is_active,
                "avatar": user.avatar,
                "created_at": user.created_at.isoformat() if user.created_at else None,
            },
            "profile": PartyMemberProfileOut.model_validate(profile).model_dump(mode="json") if profile else None,
        })
    return items
