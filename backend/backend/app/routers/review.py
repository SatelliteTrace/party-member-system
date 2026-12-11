"""思想汇报审核路由：接收上传的思想汇报文件，返回结构化审核结果。

端点：
  POST /api/review/report    —— 上传单个 Word/PDF 文件并审核
  POST /api/review/reports   —— 上传多个 Word/PDF 文件并批量审核
"""
from __future__ import annotations

import asyncio
import logging
from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..config import settings
from ..database import get_db
from ..deps import get_current_user
from ..models import PartyMemberProfile, User
from ..services import report_review
from ..services.review_capacity import (
    ReviewCapacityError,
    review_capacity,
)

router = APIRouter(prefix="/api/review", tags=["思想汇报审核"])
logger = logging.getLogger(__name__)

ALLOWED_EXTS = {"pdf", "docx", "doc", "txt", "md", "png", "jpg", "jpeg", "webp", "gif"}


class UploadTooLargeError(ValueError):
    pass


def _copy_upload_to_path(file_obj, target: Path, max_bytes: int) -> int:
    """分块落盘并在写入过程中限制大小，避免整份文件进入内存。"""
    total = 0
    file_obj.seek(0)
    try:
        with target.open("xb") as output:
            while True:
                chunk = file_obj.read(1024 * 1024)
                if not chunk:
                    break
                total += len(chunk)
                if total > max_bytes:
                    raise UploadTooLargeError
                output.write(chunk)
        return total
    except Exception:
        target.unlink(missing_ok=True)
        raise


async def _get_user_profile_timeline(db: AsyncSession, user_id: int) -> dict | None:
    """获取用户的党员档案时间线，用于审核时核查身份与日期冲突。"""
    result = await db.execute(
        select(PartyMemberProfile).where(PartyMemberProfile.user_id == user_id)
    )
    profile = result.scalar_one_or_none()
    if not profile:
        return None

    timeline = {}
    if profile.political_status:
        timeline["political_status"] = profile.political_status
    if profile.application_date:
        timeline["application_date"] = str(profile.application_date)
    if profile.tuanya_tuiyou_date:
        timeline["tuanya_tuiyou_date"] = str(profile.tuanya_tuiyou_date)
    if profile.activist_date:
        timeline["activist_date"] = str(profile.activist_date)
    if profile.activist_training_date:
        timeline["activist_training_date"] = str(profile.activist_training_date)
    if profile.development_date:
        timeline["development_date"] = str(profile.development_date)
    if profile.preparatory_date:
        timeline["preparatory_date"] = str(profile.preparatory_date)
    if profile.full_member_date:
        timeline["full_member_date"] = str(profile.full_member_date)
    if profile.party_branch:
        timeline["party_branch"] = profile.party_branch
    if profile.student_id:
        timeline["student_id"] = profile.student_id
    if profile.department:
        timeline["department"] = profile.department

    return timeline if timeline else None


async def _save_and_review(
    file: UploadFile,
    user: User,
    *,
    user_timeline: dict | None,
    ima_cfg: dict | None,
    ds_cred: tuple[str, str] | None,
    model: str = report_review.REVIEW_MODEL,
) -> dict:
    """保存单个文件并执行审核，返回审核结果 dict。"""
    ext = Path(file.filename or "").suffix.lower().lstrip(".")
    if ext not in ALLOWED_EXTS:
        return {
            "filename": file.filename,
            "success": False,
            "error": f"不支持的文件类型: .{ext}，仅支持 {', '.join(sorted(ALLOWED_EXTS))}",
        }

    max_bytes = settings.max_upload_size_mb * 1024 * 1024

    # 使用 UUID，避免同一用户并发上传同名文件时互相覆盖。
    store_dir = settings.upload_path / "reports"
    store_dir.mkdir(parents=True, exist_ok=True)
    stored_path = store_dir / f"report_{user.id}_{uuid4().hex}.{ext}"
    try:
        size = await asyncio.to_thread(
            _copy_upload_to_path, file.file, stored_path, max_bytes
        )
    except UploadTooLargeError:
        return {
            "filename": file.filename,
            "success": False,
            "error": f"文件超过 {settings.max_upload_size_mb}MB 限制",
        }

    if size == 0:
        stored_path.unlink(missing_ok=True)
        return {
            "filename": file.filename,
            "success": False,
            "error": "文件为空",
        }

    logger.info("思想汇报审核: 用户=%s, 文件=%s, 大小=%d bytes", user.id, file.filename, size)

    try:
        async with review_capacity.slot():
            result = await report_review.review_report(
                str(stored_path),
                model=model,
                original_filename=file.filename,
                user_timeline=user_timeline,
                ima_cfg=ima_cfg,
                ds_cred=ds_cred,
            )
        # 在结果中补充文件名
        result["filename"] = file.filename
        result["success"] = result.get("status") != "error"
        return result
    except ReviewCapacityError:
        raise
    except Exception as e:
        logger.exception("思想汇报审核失败 (%s): %s", file.filename, e)
        return {
            "filename": file.filename,
            "success": False,
            "error": f"审核失败: {e}",
        }
    finally:
        # 审核原文不长期留存在服务器，降低磁盘占用和材料泄露风险。
        stored_path.unlink(missing_ok=True)


async def _load_review_context(
    db: AsyncSession, user_id: int
) -> tuple[dict | None, dict | None, tuple[str, str] | None]:
    """一次性读取审核所需配置，并尽早归还数据库连接。"""
    user_timeline = await _get_user_profile_timeline(db, user_id) if settings.review_identity_check_enabled else None
    ima_cfg, ds_cred = await report_review.get_credentials(db)
    await db.commit()
    return user_timeline, ima_cfg, ds_cred


@router.post("/report")
async def review_report(
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """上传单个思想汇报文件并进行5项核查审核。

    审核维度：
      1. 时间逻辑核查
      2. 内容准确性核查
      3. 政治合规性核查
      4. 行动指南完整性核查
      5. 20项理论要点完整性核查（提及才查，未提及不触发）
    """
    user_timeline, ima_cfg, ds_cred = await _load_review_context(db, user.id)
    try:
        return await _save_and_review(
            file,
            user,
            user_timeline=user_timeline,
            ima_cfg=ima_cfg,
            ds_cred=ds_cred,
        )
    except ReviewCapacityError as exc:
        raise HTTPException(
            status_code=429,
            detail=str(exc),
            headers={"Retry-After": "30"},
        ) from exc


@router.post("/reports")
async def review_reports(
    files: list[UploadFile] = File(...),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """上传多个思想汇报文件并批量审核。

    返回 {"results": [审核结果1, 审核结果2, ...], "total": N, "success_count": M}
    """
    if not files:
        raise HTTPException(status_code=400, detail="未上传任何文件")

    if len(files) > settings.max_batch_uploads:
        raise HTTPException(
            status_code=400,
            detail=f"单次最多审核 {settings.max_batch_uploads} 个文件",
        )

    user_timeline, ima_cfg, ds_cred = await _load_review_context(db, user.id)
    results: list[dict | None] = [None] * len(files)
    next_index = 0

    async def worker() -> None:
        nonlocal next_index
        while next_index < len(files):
            index = next_index
            next_index += 1
            try:
                results[index] = await _save_and_review(
                    files[index],
                    user,
                    user_timeline=user_timeline,
                    ima_cfg=ima_cfg,
                    ds_cred=ds_cred,
                )
            except ReviewCapacityError as exc:
                results[index] = {
                    "filename": files[index].filename,
                    "success": False,
                    "retryable": True,
                    "error": str(exc),
                }

    worker_count = min(
        len(files), max(1, settings.review_batch_concurrency)
    )
    await asyncio.gather(*(worker() for _ in range(worker_count)))
    final_results = [r for r in results if r is not None]

    success_count = sum(1 for r in final_results if r.get("success"))

    return {
        "results": final_results,
        "total": len(final_results),
        "success_count": success_count,
        "fail_count": len(final_results) - success_count,
    }


@router.get("/capacity")
async def get_review_capacity(user: User = Depends(get_current_user)):
    """返回当前审核执行/排队情况，便于前端和运维观测。"""
    result = await review_capacity.snapshot()
    result["document_ocr_provider"] = settings.document_ocr_provider
    result["temporal_rules_version"] = "20261021-2"
    result["pdf_preprocess_version"] = "20261021-split-1"
    result["paddleocr_split_spreads"] = settings.paddleocr_split_spreads
    from app.services.review_prompts import VERSION
    result["review_pipeline_version"] = VERSION if settings.review_multi_prompt_enabled else "legacy"
    return result
