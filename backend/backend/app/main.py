"""FastAPI 应用入口。"""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from .config import settings as app_settings
from .database import AsyncSessionLocal, init_db
from .routers import admin_console, agent, apikeys, auth, chat, knowledge, member_admin, profile, quiz, review, settings as settings_router, upload, usage, users
from .routers.workflow import router as workflow_router
from .routers.tasks import router as tasks_router
from .routers.notifications import router as notifications_router

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("启动 %s ...", app_settings.app_name)
    await init_db()
    logger.info("数据库已就绪")
    from .routers.settings import get_active_deepseek_keys

    async with AsyncSessionLocal() as db:
        deepseek_credentials = await get_active_deepseek_keys(db)
    if not deepseek_credentials:
        logger.warning("⚠️ 未配置可用的 DeepSeek API Key，对话与审核功能将不可用")
    else:
        logger.info("DeepSeek 密钥池已加载 %d 条启用密钥", len(deepseek_credentials))
    if not ima_kb_configured():
        logger.warning("⚠️ 未配置 IMA 凭证，IMA 知识库检索将跳过")
    if not app_settings.obsidian_vault_path:
        logger.warning("⚠️ 未配置 OBSIDIAN_VAULT_PATH，Obsidian 检索将跳过")
    try:
        yield
    finally:
        from .services.deepseek import close_client

        await close_client()
        logger.info("应用关闭")


def ima_kb_configured() -> bool:
    return bool(app_settings.ima_client_id and app_settings.ima_api_key)


app = FastAPI(
    title=app_settings.app_name,
    version="1.0.0",
    description="基于知识库与网页爬取的问答机器人后端",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=app_settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(users.router)
app.include_router(chat.router)
app.include_router(agent.router)
app.include_router(member_admin.router)
app.include_router(admin_console.router)
app.include_router(knowledge.router)
app.include_router(upload.router)
app.include_router(apikeys.router)
app.include_router(settings_router.router)
app.include_router(review.router)
app.include_router(profile.router)
app.include_router(quiz.router)
# 注册工作流管理台账系统路由
app.include_router(workflow_router)
app.include_router(tasks_router)
app.include_router(notifications_router)
app.include_router(usage.router)

# 静态文件服务：上传的文件（头像、文档等）
upload_dir = Path(app_settings.upload_dir)
upload_dir.mkdir(parents=True, exist_ok=True)
app.mount("/uploads", StaticFiles(directory=str(upload_dir)), name="uploads")


@app.get("/", tags=["健康"])
async def root():
    return {"status": "ok", "service": app_settings.app_name, "version": "1.0.0"}


@app.get("/health", tags=["健康"])
async def health():
    from .services.review_capacity import review_capacity
    from .services.deepseek import get_pool_status

    deepseek_pool = await get_pool_status()
    return {
        "status": "ok",
        "deepseek": deepseek_pool["configured_keys"] > 0,
        "deepseek_pool": deepseek_pool,
        "ima": ima_kb_configured(),
        "obsidian": bool(app_settings.obsidian_vault_path),
        "review_capacity": await review_capacity.snapshot(),
    }
