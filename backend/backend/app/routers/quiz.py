"""自测题路由。

提供：
- POST /api/quiz/generate  生成自测题（基于知识库+网页搜索）
- POST /api/quiz/report    生成答题报告（Markdown）
"""
from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from ..database import get_db
from ..deps import get_current_user
from ..models import User
from ..routers.settings import get_active_deepseek_key
from ..services.quiz import generate_quiz, generate_report

router = APIRouter(prefix="/api/quiz", tags=["自测题"])
logger = logging.getLogger(__name__)


class QuizGenerateRequest(BaseModel):
    topic: str = Field(..., min_length=1, max_length=100, description="出题主题")
    count: int = Field(default=5, ge=1, le=20, description="题目数量 1-20")
    use_knowledge: bool = Field(default=True, description="是否使用知识库")
    use_web: bool = Field(default=True, description="是否使用网页搜索")
    model: str = Field(default="deepseek-v4-flash", description="DeepSeek 模型")


class QuizReportRequest(BaseModel):
    topic: str
    questions: list[dict]
    user_answers: list[dict]


@router.post("/generate")
async def generate_quiz_api(
    body: QuizGenerateRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """生成自测题。

    返回题目列表（含题干、选项、正确答案、解析、引用来源）。
    """
    # 获取 DeepSeek 凭证
    ds_creds = await get_active_deepseek_key(db)
    ds_key = ds_creds[0] if ds_creds else None
    ds_base = ds_creds[1] if ds_creds else None

    try:
        result = await generate_quiz(
            body.topic,
            body.count,
            db=db,
            api_key=ds_key,
            base_url=ds_base,
            model=body.model,
            use_knowledge=body.use_knowledge,
            use_web=body.use_web,
        )
        logger.info("自测题生成: user=%s, topic=%s, count=%d", user.id, body.topic, result["count"])
        return result
    except Exception as e:
        logger.exception("自测题生成失败: %s", e)
        return {
            "topic": body.topic,
            "count": 0,
            "questions": [],
            "sources": [],
            "error": str(e),
        }


@router.post("/report")
async def generate_report_api(
    body: QuizReportRequest,
    user: User = Depends(get_current_user),
):
    """生成答题报告（Markdown 格式）。"""
    report_md = generate_report(body.topic, body.questions, body.user_answers)
    logger.info("答题报告生成: user=%s, topic=%s", user.id, body.topic)
    return {
        "report": report_md,
        "topic": body.topic,
    }
