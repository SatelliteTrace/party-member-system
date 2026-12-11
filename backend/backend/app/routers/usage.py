"""DeepSeek Token 用量台账（管理员可见）。"""
from __future__ import annotations

from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..database import get_db
from ..deps import require_admin
from ..models import DeepSeekHistoricalUsage, DeepSeekUsageRecord, User

router = APIRouter(prefix="/api/admin/usage", tags=["管理员-Token用量"])


@router.get("/deepseek")
async def deepseek_usage(
    limit: int = Query(default=100, ge=1, le=500),
    hours: int = Query(default=168, ge=1, le=24 * 366),
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_admin),
):
    since = datetime.now() - timedelta(hours=hours)
    rows = (await db.execute(
        select(DeepSeekUsageRecord)
        .where(DeepSeekUsageRecord.created_at >= since)
        .order_by(DeepSeekUsageRecord.id.desc())
        .limit(limit)
    )).scalars().all()
    totals = (await db.execute(
        select(
            func.count(DeepSeekUsageRecord.id),
            func.coalesce(func.sum(DeepSeekUsageRecord.prompt_tokens), 0),
            func.coalesce(func.sum(DeepSeekUsageRecord.completion_tokens), 0),
            func.coalesce(func.sum(DeepSeekUsageRecord.total_tokens), 0),
            func.coalesce(func.sum(DeepSeekUsageRecord.prompt_cache_hit_tokens), 0),
            func.coalesce(func.sum(DeepSeekUsageRecord.prompt_cache_miss_tokens), 0),
        ).where(DeepSeekUsageRecord.created_at >= since)
    )).one()
    feature_rows = (await db.execute(
        select(
            DeepSeekUsageRecord.feature,
            func.count(DeepSeekUsageRecord.id),
            func.coalesce(func.sum(DeepSeekUsageRecord.prompt_tokens), 0),
            func.coalesce(func.sum(DeepSeekUsageRecord.completion_tokens), 0),
            func.coalesce(func.sum(DeepSeekUsageRecord.total_tokens), 0),
        )
        .where(DeepSeekUsageRecord.created_at >= since)
        .group_by(DeepSeekUsageRecord.feature)
        .order_by(func.sum(DeepSeekUsageRecord.total_tokens).desc())
    )).all()
    user_rows = (await db.execute(
        select(
            DeepSeekUsageRecord.user_id,
            User.student_id,
            User.display_name,
            User.username,
            func.count(DeepSeekUsageRecord.id),
            func.coalesce(func.sum(DeepSeekUsageRecord.prompt_tokens), 0),
            func.coalesce(func.sum(DeepSeekUsageRecord.completion_tokens), 0),
            func.coalesce(func.sum(DeepSeekUsageRecord.total_tokens), 0),
            func.max(DeepSeekUsageRecord.created_at),
        )
        .outerjoin(User, User.id == DeepSeekUsageRecord.user_id)
        .where(DeepSeekUsageRecord.created_at >= since)
        .group_by(
            DeepSeekUsageRecord.user_id,
            User.student_id,
            User.display_name,
            User.username,
        )
        .order_by(func.sum(DeepSeekUsageRecord.total_tokens).desc())
    )).all()
    historical_rows = (await db.execute(
        select(DeepSeekHistoricalUsage)
        .order_by(DeepSeekHistoricalUsage.period_start, DeepSeekHistoricalUsage.model)
    )).scalars().all()
    historical_total_rows = [item for item in historical_rows if item.model == "ALL"]
    historical_calls = sum(item.request_count for item in historical_total_rows)
    historical_tokens = sum(item.total_tokens for item in historical_total_rows)
    historical_amount = sum(float(item.amount_cny or 0) for item in historical_total_rows)
    invoice_amount = 1470.00
    return {
        "period_hours": hours,
        "summary": {
            "calls": int(totals[0]),
            "prompt_tokens": int(totals[1]),
            "completion_tokens": int(totals[2]),
            "total_tokens": int(totals[3]),
            "cache_hit_tokens": int(totals[4]),
            "cache_miss_tokens": int(totals[5]),
        },
        "by_feature": [
            {
                "feature": item[0] or "其他模型调用",
                "calls": int(item[1]),
                "prompt_tokens": int(item[2]),
                "completion_tokens": int(item[3]),
                "total_tokens": int(item[4]),
            }
            for item in feature_rows
        ],
        "by_user": [
            {
                "user_id": item[0],
                "student_id": item[1] or "",
                "display_name": item[2] or item[3] or "未归属",
                "calls": int(item[4]),
                "prompt_tokens": int(item[5]),
                "completion_tokens": int(item[6]),
                "total_tokens": int(item[7]),
                "last_used_at": item[8].isoformat(sep=" ", timespec="seconds") if item[8] else None,
            }
            for item in user_rows
        ],
        "historical": {
            "summary": {
                "calls": historical_calls,
                "total_tokens": historical_tokens,
                "amount_cny": round(historical_amount, 2),
                "invoice_amount_cny": invoice_amount,
                "unreconciled_amount_cny": round(invoice_amount - historical_amount, 2),
            },
            "months": [
                {
                    "period_start": item.period_start.isoformat(),
                    "period_end": item.period_end.isoformat(),
                    "request_count": item.request_count,
                    "total_tokens": item.total_tokens,
                    "amount_cny": float(item.amount_cny or 0),
                    "source_type": item.source_type,
                    "source_note": item.source_note,
                }
                for item in historical_total_rows
            ],
            "models": [
                {
                    "period_start": item.period_start.isoformat(),
                    "period_end": item.period_end.isoformat(),
                    "model": item.model,
                    "request_count": item.request_count,
                    "total_tokens": item.total_tokens,
                }
                for item in historical_rows if item.model != "ALL"
            ],
            "attribution": "功能上线前平台聚合数据，无法归属到具体用户或功能",
        },
        "records": [
            {
                "id": row.id,
                "created_at": row.created_at.isoformat(sep=" ", timespec="seconds"),
                "workload": row.workload,
                "feature": row.feature,
                "user_id": row.user_id,
                "model": row.model,
                "key_fingerprint": row.key_fingerprint,
                "request_id": row.request_id,
                "prompt_tokens": row.prompt_tokens,
                "completion_tokens": row.completion_tokens,
                "total_tokens": row.total_tokens,
                "cache_hit_tokens": row.prompt_cache_hit_tokens,
                "cache_miss_tokens": row.prompt_cache_miss_tokens,
                "duration_ms": row.duration_ms,
            }
            for row in rows
        ],
    }
