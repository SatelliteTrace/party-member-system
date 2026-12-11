"""
通知管理路由。

提供：
- 通知列表查询
- 标记已读
- 全部标记已读
"""
from __future__ import annotations

import logging
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select, update, func
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Notification, User
from ..schemas.workflow import NotificationResponse, NotificationUpdate

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/notifications", tags=["通知管理"])

# ==================== 通知查询 API ====================


@router.get("/", response_model=List[NotificationResponse])
async def list_notifications(
    is_read: Optional[bool] = None,
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
):
    """
    获取我的通知列表。

    从JWT token中获取当前用户ID。
    这里简化：使用query parameter user_id。
    """
    # TODO: 从JWT token获取用户ID
    # 暂时使用query parameter或在中间件中设置
    user_id = None  # TODO: 从token解析

    query = select(Notification).where(Notification.recipient_id == user_id)

    if is_read is not None:
        query = query.where(Notification.is_read == is_read)

    query = query.order_by(Notification.created_at.desc()).offset(skip).limit(limit)
    result = await db.execute(query)
    notifications = result.scalars().all()

    return [NotificationResponse.from_orm(notif) for notif in notifications]


@router.get("/unread-count")
async def get_unread_count(
    db: Session = Depends(get_db),
):
    """获取未读通知数量"""
    user_id = None  # TODO: 从JWT token获取

    result = await db.execute(
        select(func.count(Notification.id))
        .where(
            and_(
                Notification.recipient_id == user_id,
                Notification.is_read == False,
            )
        )
    )
    count = result.scalar() or 0

    return {"unread_count": count}


@router.get("/{notification_id}", response_model=NotificationResponse)
async def get_notification(
    notification_id: int,
    db: Session = Depends(get_db),
):
    """获取通知详情"""
    notification = await db.get(Notification, notification_id)
    if not notification:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"通知不存在: {notification_id}",
        )

    # 自动标记为已读
    if not notification.is_read:
        notification.is_read = True
        notification.read_at = datetime.now()
        await db.commit()

    return NotificationResponse.from_orm(notification)


# ==================== 通知操作 API ====================


@router.put("/{notification_id}/read", response_model=NotificationResponse)
async def mark_as_read(
    notification_id: int,
    db: Session = Depends(get_db),
):
    """标记通知为已读"""
    notification = await db.get(Notification, notification_id)
    if not notification:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"通知不存在: {notification_id}",
        )

    if not notification.is_read:
        notification.is_read = True
        notification.read_at = datetime.now()
        await db.commit()
        await db.refresh(notification)

    return NotificationResponse.from_orm(notification)


@router.put("/read-all")
async def mark_all_as_read(
    db: Session = Depends(get_db),
):
    """全部标记已读"""
    user_id = None  # TODO: 从JWT token获取

    # 更新所有未读通知
    result = await db.execute(
        update(Notification)
        .where(
            and_(
                Notification.recipient_id == user_id,
                Notification.is_read == False,
            )
        )
        .values(is_read=True, read_at=datetime.now())
    )

    await db.commit()

    return {"message": f"已标记 {result.rowcount} 条通知为已读"}


@router.delete("/{notification_id}")
async def delete_notification(
    notification_id: int,
    db: Session = Depends(get_db),
):
    """删除通知"""
    notification = await db.get(Notification, notification_id)
    if not notification:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"通知不存在: {notification_id}",
        )

    await db.delete(notification)
    await db.commit()

    return {"message": "通知已删除"}
