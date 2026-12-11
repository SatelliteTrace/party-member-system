"""应用配置：从环境变量 / .env 读取所有可配置项。"""
from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    # 应用
    app_name: str = "知识库问答机器人"
    app_env: str = "development"
    secret_key: str = "change-me-to-a-long-random-string-in-production"
    access_token_expire_minutes: int = 10080  # 7 天
    admin_username: str = "admin"
    admin_password: str = "admin123456"

    # CORS
    cors_origins: str = "http://localhost:5173,http://localhost:3000"

    # DeepSeek
    deepseek_api_key: str = ""
    deepseek_base_url: str = "https://api.deepseek.com"
    deepseek_model: str = "deepseek-v4-flash"

    # IMA 知识库
    ima_client_id: str = ""
    ima_api_key: str = ""
    ima_kb_id: str = ""

    # Obsidian
    obsidian_vault_path: str = ""
    obsidian_index_path: str = "./data/obsidian_fts.db"
    obsidian_auto_index: bool = True
    # 逗号分隔；大型 Vault 建议只索引最终知识目录，避免 raw/plain_text/wiki 重复
    obsidian_include_dirs: str = "wiki"

    @property
    def obsidian_include_dirs_list(self) -> List[str]:
        return [d.strip().strip("/\\") for d in self.obsidian_include_dirs.split(",") if d.strip()]

    # 网页搜索
    web_search_domains: str = "12371.cn,people.com.cn"
    web_search_max_pages: int = 5
    tavily_api_keys: str = ""

    # ===== 数据库（MySQL）=====
    # 数据库类型：mysql / sqlite（默认 mysql）
    db_type: str = "mysql"
    # MySQL 连接配置
    mysql_host: str = "127.0.0.1"
    mysql_port: int = 3306
    mysql_user: str = "root"
    mysql_password: str = ""
    mysql_database: str = "party_building_qa"
    db_pool_size: int = 20
    db_max_overflow: int = 20
    db_pool_timeout_seconds: int = 30
    # SQLite（仅用于旧数据迁移，正常使用 MySQL）
    sqlite_path: str = "./data/app.db"

    # 上传
    upload_dir: str = "uploads"
    max_upload_size_mb: int = 20
    max_batch_uploads: int = 100
    review_identity_check_enabled: bool = False
    review_multi_prompt_enabled: bool = True
    review_max_text_chars: int = 200000
    pdf_vision_max_pages: int = 50
    pdf_vision_batch_pages: int = 3
    pdf_vision_max_edge: int = 1600
    pdf_vision_jpeg_quality: int = 78
    document_ocr_provider: str = "paddleocr"
    ocr_recheck_enabled: bool = True
    ocr_recheck_max_pages: int = 8
    paddleocr_access_token: str = ""
    paddleocr_model: str = "PaddleOCR-VL-1.6"
    paddleocr_timeout_seconds: int = 600
    paddleocr_split_spreads: bool = False
    paddleocr_split_min_width_px: int = 2400
    paddleocr_split_min_ratio: float = 1.25
    paddleocr_max_processed_pages: int = 100

    # 并发保护（单进程内）。生产环境默认运行 1 个 Uvicorn worker；横向扩容时
    # 需改用 Redis 等共享队列，详见 PRODUCTION_CAPACITY.md。
    review_concurrency: int = 4
    review_batch_concurrency: int = 2
    review_queue_size: int = 100
    review_queue_timeout_seconds: int = 600
    deepseek_max_concurrency: int = 8
    deepseek_interactive_concurrency: int = 6
    deepseek_review_concurrency: int = 4
    deepseek_per_key_concurrency: int = 4
    deepseek_queue_timeout_seconds: int = 120
    deepseek_key_cooldown_seconds: int = 30
    deepseek_key_auth_cooldown_seconds: int = 300
    http_max_connections: int = 50

    @property
    def cors_origins_list(self) -> List[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def web_search_domains_list(self) -> List[str]:
        return [d.strip() for d in self.web_search_domains.split(",") if d.strip()]

    @property
    def upload_path(self) -> Path:
        p = Path(self.upload_dir)
        p.mkdir(parents=True, exist_ok=True)
        (p / "images").mkdir(exist_ok=True)
        (p / "docs").mkdir(exist_ok=True)
        return p

    @property
    def database_url(self) -> str:
        """返回 SQLAlchemy 异步数据库连接 URL。"""
        if self.db_type == "sqlite":
            return f"sqlite+aiosqlite:///{self.sqlite_path}"
        # MySQL (aiomysql 驱动)
        return (
            f"mysql+aiomysql://{self.mysql_user}:{self.mysql_password}"
            f"@{self.mysql_host}:{self.mysql_port}/{self.mysql_database}"
            f"?charset=utf8mb4"
        )

    # 兼容旧代码
    @property
    def sqlite_url(self) -> str:
        return self.database_url


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
