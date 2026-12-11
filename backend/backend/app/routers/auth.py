"""认证路由：注册、登录、当前用户。

注册/登录使用学号（student_id）作为唯一编码，不再使用 username。
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..database import get_db
from ..deps import get_current_user
from ..models import PartyMemberProfile, User
from ..schemas import MeOut, PasswordChange, Token, UserLogin, UserOut, UserRegister
from ..security import create_access_token, hash_password, verify_password

router = APIRouter(prefix="/api/auth", tags=["认证"])


@router.post("/register", response_model=UserOut, status_code=201)
async def register(body: UserRegister, db: AsyncSession = Depends(get_db)):
    # 校验学号唯一
    exists = await db.execute(select(User).where(User.student_id == body.student_id))
    if exists.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="该学号已注册")
    user = User(
        student_id=body.student_id,
        username=body.student_id,  # 默认用学号作为显示名
        hashed_password=hash_password(body.password),
        role="user",
        is_active=True,
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return user


@router.post("/login", response_model=Token)
async def login(body: UserLogin, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(User).where(User.student_id == body.student_id))
    user = result.scalar_one_or_none()
    if not user or not verify_password(body.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="学号或密码错误"
        )
    if not user.is_active:
        raise HTTPException(status_code=403, detail="账号已被禁用")
    token = create_access_token(
        user.id,
        extra={"role": user.role, "student_id": user.student_id, "username": user.username},
    )
    return Token(
        access_token=token,
        role=user.role,
        student_id=user.student_id,
        username=user.username,
        must_change_password=user.must_change_password,
    )


@router.post("/change-password")
async def change_password(
    body: PasswordChange,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if not verify_password(body.current_password, user.hashed_password):
        raise HTTPException(400, "当前密码错误")
    if body.new_password == user.student_id:
        raise HTTPException(400, "新密码不能与学号相同")
    user.hashed_password = hash_password(body.new_password)
    user.must_change_password = False
    await db.commit()
    return {"detail": "密码修改成功", "must_change_password": False}


@router.post("/admin/login", response_model=Token)
async def admin_login(body: UserLogin, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(User).where(User.student_id == body.student_id))
    user = result.scalar_one_or_none()
    if not user or not verify_password(body.password, user.hashed_password):
        raise HTTPException(401, "管理员账号或密码错误")
    if user.role != "admin" or not user.is_active:
        raise HTTPException(403, "该账号没有管理后台访问权限")
    return await login(body, db)


@router.get("/me", response_model=MeOut)
async def me(user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    """返回当前用户信息，附带党员个人档案。"""
    from sqlalchemy import select as sa_select
    result = await db.execute(
        sa_select(PartyMemberProfile).where(PartyMemberProfile.user_id == user.id)
    )
    profile = result.scalar_one_or_none()

    user_dict = {
        "id": user.id,
        "student_id": user.student_id,
        "username": user.username,
        "role": user.role,
        "is_active": user.is_active,
        "must_change_password": user.must_change_password,
        "created_at": user.created_at,
        "avatar": user.avatar,
        "display_name": user.display_name,
        "party_member_profile": profile,
    }
    return MeOut(**user_dict)
