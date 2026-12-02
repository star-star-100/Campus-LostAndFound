from functools import lru_cache
from typing import Annotated, List

from pydantic import field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    app_name: str = "Campus Lost and Found API"
    app_env: str = "development"
    debug: bool = True
    api_prefix: str = "/api"

    database_url: str = (
        "mysql+pymysql://app_campus:Campus_Dev_2026@127.0.0.1:3306"
        "/campus_lostfound?charset=utf8mb4"
    )
    db_pool_size: int = 5
    db_max_overflow: int = 5
    db_echo: bool = False

    jwt_secret: str = "dev-only-change-me"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 120

    # 用逗号分隔的字符串配置；NoDecode 阻止 pydantic-settings 先按 JSON 解析
    # "null" 用于打包后的 Electron（file:// 页面的 Origin 为 null）
    cors_origins: Annotated[List[str], NoDecode] = [
        "http://127.0.0.1:5173",
        "http://localhost:5173",
        "null",
    ]

    storage_dir: str = "storage"
    max_upload_mb: int = 8

    require_item_review: bool = True
    archive_days: int = 90
    match_threshold: int = 70

    @field_validator("cors_origins", mode="before")
    @classmethod
    def split_origins(cls, v):
        if isinstance(v, str):
            return [item.strip() for item in v.split(",") if item.strip()]
        return v


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
