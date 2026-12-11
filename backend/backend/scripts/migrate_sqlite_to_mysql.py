"""SQLite → MySQL 数据迁移脚本

将旧的 SQLite 数据库 (data/app.db) 中的所有数据迁移到 MySQL (party_building_qa)。

用法：
    cd backend/backend
    python -m scripts.migrate_sqlite_to_mysql

注意：
    - 迁移前请确保 MySQL 中表已建好（执行过 sql/init_schema.sql 或后端启动过一次）
    - 迁移是"追加"模式，不会清空 MySQL 中已有数据
    - admin 账号如已存在则跳过（避免主键冲突）
"""
from __future__ import annotations

import asyncio
import sys
from pathlib import Path

# 确保能 import app 包
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import aiosqlite
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import create_async_engine

from app.config import settings
from app.models import ApiKey, ChatMessage, ChatSession, UploadedFile, User
from app.security import hash_password

SQLITE_PATH = settings.sqlite_path


async def migrate() -> None:
    if not Path(SQLITE_PATH).exists():
        print(f"[skip] SQLite 文件不存在: {SQLITE_PATH}")
        return

    print(f"[1/5] 连接 SQLite: {SQLITE_PATH}")
    sqlite_conn = await aiosqlite.connect(SQLITE_PATH)
    sqlite_conn.row_factory = aiosqlite.Row

    print(f"[2/5] 连接 MySQL: {settings.mysql_database}")
    mysql_engine = create_async_engine(settings.database_url, echo=False)

    # 统计
    stats = {"users": 0, "sessions": 0, "messages": 0, "files": 0, "api_keys": 0}

    async with mysql_engine.begin() as mysql_conn:
        # ---- 用户 ----
        print("[3/5] 迁移用户...")
        async with sqlite_conn.execute("SELECT * FROM users") as cur:
            rows = await cur.fetchall()
        for row in rows:
            # 检查是否已存在
            exists = await mysql_conn.execute(
                text("SELECT id FROM users WHERE username = :u"),
                {"u": row["username"]},
            )
            if exists.first() is None:
                await mysql_conn.execute(
                    text(
                        "INSERT INTO users (id, username, hashed_password, role, is_active, created_at) "
                        "VALUES (:id, :u, :hp, :r, :ia, :ca)"
                    ),
                    {
                        "id": row["id"],
                        "u": row["username"],
                        "hp": row["hashed_password"],
                        "r": row["role"],
                        "ia": 1 if row["is_active"] else 0,
                        "ca": row["created_at"],
                    },
                )
                stats["users"] += 1

        # ---- 会话 ----
        print("[4/5] 迁移会话与消息...")
        async with sqlite_conn.execute("SELECT * FROM chat_sessions") as cur:
            rows = await cur.fetchall()
        for row in rows:
            exists = await mysql_conn.execute(
                text("SELECT id FROM chat_sessions WHERE id = :id"), {"id": row["id"]}
            )
            if exists.first() is None:
                await mysql_conn.execute(
                    text(
                        "INSERT INTO chat_sessions (id, title, user_id, created_at, updated_at) "
                        "VALUES (:id, :t, :uid, :ca, :ua)"
                    ),
                    {
                        "id": row["id"],
                        "t": row["title"],
                        "uid": row["user_id"],
                        "ca": row["created_at"],
                        "ua": row["updated_at"],
                    },
                )
                stats["sessions"] += 1

        # ---- 消息 ----
        async with sqlite_conn.execute("SELECT * FROM chat_messages") as cur:
            rows = await cur.fetchall()
        for row in rows:
            exists = await mysql_conn.execute(
                text("SELECT id FROM chat_messages WHERE id = :id"), {"id": row["id"]}
            )
            if exists.first() is None:
                import json

                meta_json = (
                    json.dumps(row["meta"], ensure_ascii=False)
                    if row["meta"]
                    else None
                )
                await mysql_conn.execute(
                    text(
                        "INSERT INTO chat_messages (id, session_id, role, content, meta, created_at) "
                        "VALUES (:id, :sid, :r, :c, :m, :ca)"
                    ),
                    {
                        "id": row["id"],
                        "sid": row["session_id"],
                        "r": row["role"],
                        "c": row["content"],
                        "m": meta_json,
                        "ca": row["created_at"],
                    },
                )
                stats["messages"] += 1

        # ---- 上传文件 ----
        print("[5/5] 迁移上传文件...")
        try:
            async with sqlite_conn.execute("SELECT * FROM uploaded_files") as cur:
                rows = await cur.fetchall()
            for row in rows:
                exists = await mysql_conn.execute(
                    text("SELECT id FROM uploaded_files WHERE id = :id"),
                    {"id": row["id"]},
                )
                if exists.first() is None:
                    await mysql_conn.execute(
                        text(
                            "INSERT INTO uploaded_files (id, user_id, original_name, stored_path, "
                            "file_type, mime_type, size, parsed_text, created_at) "
                            "VALUES (:id, :uid, :on, :sp, :ft, :mt, :sz, :pt, :ca)"
                        ),
                        {
                            "id": row["id"],
                            "uid": row["user_id"],
                            "on": row["original_name"],
                            "sp": row["stored_path"],
                            "ft": row["file_type"],
                            "mt": row["mime_type"],
                            "sz": row["size"],
                            "pt": row["parsed_text"] or "",
                            "ca": row["created_at"],
                        },
                    )
                    stats["files"] += 1
        except Exception as e:
            print(f"  [warn] uploaded_files 迁移跳过: {e}")

    await sqlite_conn.close()
    await mysql_engine.dispose()

    print("\n✅ 迁移完成！统计：")
    for k, v in stats.items():
        print(f"   {k}: {v} 条新记录")


if __name__ == "__main__":
    asyncio.run(migrate())
