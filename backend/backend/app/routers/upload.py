"""文件/图片上传路由。"""
from __future__ import annotations

import logging
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from ..config import settings
from ..database import get_db
from ..deps import get_current_user
from ..models import UploadedFile, User
from ..schemas import UploadOut
from ..services import file_parser

router = APIRouter(prefix="/api/upload", tags=["文件上传"])
logger = logging.getLogger(__name__)

ALLOWED = {
    "pdf", "docx", "doc", "txt", "md", "markdown",
    "png", "jpg", "jpeg", "gif", "webp",
}


@router.post("/file", response_model=UploadOut, status_code=201)
async def upload_file(
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    ext = Path(file.filename or "").suffix.lower().lstrip(".")
    if ext not in ALLOWED:
        raise HTTPException(status_code=400, detail=f"不支持的文件类型: .{ext}")

    data = await file.read()
    if len(data) > settings.max_upload_size_mb * 1024 * 1024:
        raise HTTPException(status_code=413, detail=f"文件超过 {settings.max_upload_size_mb}MB 限制")

    file_type = file_parser.detect_file_type(file.filename or "", file.content_type or "")
    sub = "images" if file_type == "image" else "docs"
    store_dir = settings.upload_path / sub
    store_dir.mkdir(parents=True, exist_ok=True)
    stored_name = f"{user.id}_{file.filename}"
    stored_path = store_dir / stored_name
    stored_path.write_bytes(data)

    try:
        parsed_text = await file_parser.parse_uploaded_document(str(stored_path), file_type)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None

    record = UploadedFile(
        user_id=user.id,
        original_name=file.filename or "unnamed",
        stored_path=str(stored_path),
        file_type=file_type,
        mime_type=file.content_type or "",
        size=len(data),
        parsed_text=parsed_text,
    )
    db.add(record)
    await db.commit()
    await db.refresh(record)
    return record


@router.post("/image", response_model=UploadOut, status_code=201)
async def upload_image(
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    ext = Path(file.filename or "").suffix.lower().lstrip(".")
    if ext not in {"png", "jpg", "jpeg", "gif", "webp"}:
        raise HTTPException(status_code=400, detail="仅支持图片格式 png/jpg/jpeg/gif/webp")

    data = await file.read()
    if len(data) > settings.max_upload_size_mb * 1024 * 1024:
        raise HTTPException(status_code=413, detail=f"文件超过 {settings.max_upload_size_mb}MB 限制")

    store_dir = settings.upload_path / "images"
    store_dir.mkdir(parents=True, exist_ok=True)
    stored_path = store_dir / f"{user.id}_{file.filename}"
    stored_path.write_bytes(data)

    try:
        parsed_text = await file_parser.parse_uploaded_document(str(stored_path), "image")
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None

    record = UploadedFile(
        user_id=user.id,
        original_name=file.filename or "image",
        stored_path=str(stored_path),
        file_type="image",
        mime_type=file.content_type or "",
        size=len(data),
        parsed_text=parsed_text,
    )
    db.add(record)
    await db.commit()
    await db.refresh(record)
    return record


@router.post("/avatar", response_model=UploadOut, status_code=201)
async def upload_avatar(
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """上传用户头像。返回头像的访问 URL。"""
    ext = Path(file.filename or "").suffix.lower().lstrip(".")
    if ext not in {"png", "jpg", "jpeg", "gif", "webp"}:
        raise HTTPException(status_code=400, detail="仅支持图片格式 png/jpg/jpeg/gif/webp")

    data = await file.read()
    if len(data) > 5 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="头像文件不能超过 5MB")

    store_dir = settings.upload_path / "avatars"
    store_dir.mkdir(parents=True, exist_ok=True)
    # 用 user_id + 时间戳 + 扩展名命名，避免中文文件名导致的 URL 编码问题
    import time
    safe_name = f"user_{user.id}_{int(time.time())}.{ext}"
    stored_path = store_dir / safe_name
    stored_path.write_bytes(data)

    # 更新用户 avatar 字段为相对路径
    from sqlalchemy import select
    await db.refresh(user)
    user.avatar = f"/uploads/avatars/{safe_name}"
    await db.commit()

    record = UploadedFile(
        user_id=user.id,
        original_name=file.filename or "avatar",
        stored_path=str(stored_path),
        file_type="image",
        mime_type=file.content_type or "",
        size=len(data),
        parsed_text="",
    )
    db.add(record)
    await db.commit()
    await db.refresh(record)
    return record


@router.get("/files")
async def list_my_files(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    from sqlalchemy import select

    result = await db.execute(
        select(UploadedFile).where(UploadedFile.user_id == user.id).order_by(UploadedFile.created_at.desc())
    )
    return [
        {
            "id": f.id,
            "original_name": f.original_name,
            "file_type": f.file_type,
            "size": f.size,
            "created_at": f.created_at.isoformat(),
        }
        for f in result.scalars().all()
    ]
