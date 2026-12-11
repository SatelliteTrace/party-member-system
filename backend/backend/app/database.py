"""数据库初始化：SQLAlchemy 异步引擎 + 会话工厂。"""
from __future__ import annotations

from contextlib import asynccontextmanager
from typing import AsyncGenerator

from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase

from .config import settings


class Base(DeclarativeBase):
    pass


_engine_kwargs = {
    "echo": False,
    "future": True,
}
if settings.db_type != "sqlite":
    _engine_kwargs.update(
        pool_size=settings.db_pool_size,
        max_overflow=settings.db_max_overflow,
        pool_timeout=settings.db_pool_timeout_seconds,
        pool_pre_ping=True,
        pool_recycle=3600,
    )

engine = create_async_engine(settings.database_url, **_engine_kwargs)

AsyncSessionLocal = async_sessionmaker(
    engine, class_=AsyncSession, expire_on_commit=False, autoflush=False
)


@asynccontextmanager
async def get_db_context() -> AsyncGenerator[AsyncSession, None]:
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """FastAPI 依赖注入用。"""
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


async def init_db() -> None:
    """创建所有表 + 初始化管理员账号 + 学号字段迁移。"""
    from . import models  # noqa: F401  确保模型已注册

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        # ===== 学号字段迁移 =====
        # 给已存在的 users 表添加 student_id 列（如果还没有）
        # 同时把现有用户的 username 复制到 student_id
        from sqlalchemy import text, inspect as sa_inspect

        def _migrate_users_table(sync_conn):
            inspector = sa_inspect(sync_conn)
            if "users" not in inspector.get_table_names():
                return  # 表还没创建，create_all 会处理
            existing_columns = {c["name"] for c in inspector.get_columns("users")}
            if "student_id" not in existing_columns:
                sync_conn.execute(text("ALTER TABLE users ADD COLUMN student_id VARCHAR(32)"))
                sync_conn.execute(text("CREATE UNIQUE INDEX ix_users_student_id ON users (student_id)"))
                # 把现有 username 复制到 student_id
                sync_conn.execute(text("UPDATE users SET student_id = username WHERE student_id IS NULL OR student_id = ''"))
                print("[migrate] 已为 users 表添加 student_id 字段并迁移现有数据")
            if "must_change_password" not in existing_columns:
                sync_conn.execute(text("ALTER TABLE users ADD COLUMN must_change_password BOOLEAN NOT NULL DEFAULT 0"))
                print("[migrate] 已为 users 表添加首次登录改密标记")

            if "deepseek_usage_records" in inspector.get_table_names():
                usage_columns = {
                    c["name"] for c in inspector.get_columns("deepseek_usage_records")
                }
                if "feature" not in usage_columns:
                    sync_conn.execute(text(
                        "ALTER TABLE deepseek_usage_records "
                        "ADD COLUMN feature VARCHAR(64) NOT NULL DEFAULT '其他模型调用'"
                    ))
                    sync_conn.execute(text(
                        "CREATE INDEX ix_deepseek_usage_records_feature "
                        "ON deepseek_usage_records (feature)"
                    ))
                    print("[migrate] 已为 DeepSeek 用量台账添加功能分类字段")
                if "user_id" not in usage_columns:
                    sync_conn.execute(text(
                        "ALTER TABLE deepseek_usage_records "
                        "ADD COLUMN user_id INTEGER NULL"
                    ))
                    sync_conn.execute(text(
                        "CREATE INDEX ix_deepseek_usage_records_user_id "
                        "ON deepseek_usage_records (user_id)"
                    ))
                    print("[migrate] 已为 DeepSeek 用量台账添加用户归属字段")

        await conn.run_sync(_migrate_users_table)

    # 初始化管理员
    from .security import hash_password
    from sqlalchemy import select

    async with AsyncSessionLocal() as session:
        result = await session.execute(
            select(models.User).where(models.User.student_id == settings.admin_username)
        )
        admin = result.scalar_one_or_none()
        if admin is None:
            admin = models.User(
                student_id=settings.admin_username,  # 兼容统一登录字段；界面对外称“管理员账号”
                username=settings.admin_username,
                hashed_password=hash_password(settings.admin_password),
                role="admin",
                is_active=True,
            )
            session.add(admin)
            await session.commit()
            print(f"[init] 已创建管理员账号: 账号={settings.admin_username}")
