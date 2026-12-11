"""用户管理路由：CRUD（创建需要管理员，修改/删除自身或管理员）。

注册/登录使用学号（student_id），username 仅作显示用途。
学号一旦注册不可修改。
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..database import get_db
from ..deps import get_current_user, require_admin
from ..models import User
from ..schemas import GenericResp, UserOut, UserRegister, UserUpdate
from ..security import hash_password

router = APIRouter(prefix="/api/users", tags=["用户管理"])


@router.get("", response_model=list[UserOut])
async def list_users(
    _admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(User).order_by(User.id))
    return result.scalars().all()


@router.post("", response_model=UserOut, status_code=201)
async def create_user(
    body: UserRegister,
    _admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    exists = await db.execute(select(User).where(User.student_id == body.student_id))
    if exists.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="该学号已存在")
    user = User(
        student_id=body.student_id,
        username=body.student_id,
        hashed_password=hash_password(body.password),
        role="user",
        is_active=True,
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return user


@router.put("/{user_id}", response_model=UserOut)
async def update_user(
    user_id: int,
    body: UserUpdate,
    current: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    # 非管理员只能改自己
    if current.role != "admin" and current.id != user_id:
        raise HTTPException(status_code=403, detail="无权修改他人信息")
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail="用户不存在")

    # 注意：student_id 不可修改（学号是唯一编码）
    if body.password:
        user.hashed_password = hash_password(body.password)
    if body.username is not None:
        user.username = body.username
    if body.avatar is not None:
        user.avatar = body.avatar
    if body.display_name is not None:
        user.display_name = body.display_name
    if body.role is not None and current.role == "admin":
        user.role = body.role
    if body.is_active is not None and current.role == "admin":
        user.is_active = body.is_active
    await db.commit()
    await db.refresh(user)
    return user


@router.delete("/{user_id}", response_model=GenericResp)
async def delete_user(
    user_id: int,
    current: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if current.role != "admin" and current.id != user_id:
        raise HTTPException(status_code=403, detail="无权删除他人账号")
    if current.id == user_id and current.role == "admin":
        raise HTTPException(status_code=400, detail="不允许删除当前登录的管理员账号")
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail="用户不存在")
    await db.delete(user)
    await db.commit()
    return GenericResp(detail="用户已删除")
