import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import dotenv_values
from sqlalchemy import URL, make_url

BACKEND_DIR = Path(__file__).resolve().parents[1]
PROJECT_DIR = BACKEND_DIR.parent


@dataclass(frozen=True)
class Settings:
    database_url: URL
    demo: bool = False
    secure_cookie: bool = False
    desktop_key: str = ""
    frontend_dir: Path = PROJECT_DIR / "frontend" / "dist"
    admin_username: str = ""
    admin_password: str = ""
    media_dir: Path = PROJECT_DIR / "storage" / "runtime" / "media"
    managed_desktop: bool = False
    require_review: bool = False
    lab_database_url: URL | None = None
    web_history: bool = False

    @classmethod
    def load(cls, *, desktop=False):
        data_dir = Path(os.environ.get("CAMPUS_DATA_DIR", PROJECT_DIR / "storage" / "runtime"))
        data_dir.mkdir(parents=True, exist_ok=True)
        config_file = data_dir / ".env" if "CAMPUS_DATA_DIR" in os.environ else BACKEND_DIR / ".env"
        values = {**dotenv_values(config_file), **os.environ}
        url = values.get("CAMPUS_DATABASE_URL")
        managed_desktop = desktop and not url and bool(os.environ.get("CAMPUS_DESKTOP_KEY"))
        database_url = make_url(url) if url else URL.create("sqlite", database=str(data_dir / "campus.sqlite3"))
        if database_url.drivername not in {"sqlite", "mysql+pymysql"}:
            raise ValueError("数据库连接需使用 sqlite 或 mysql+pymysql")
        lab_url = make_url(values["CAMPUS_LAB_DATABASE_URL"]) if values.get("CAMPUS_LAB_DATABASE_URL") else None
        if lab_url and (lab_url.drivername != "mysql+pymysql" or not lab_url.database):
            raise ValueError("实验库需使用单独的 mysql+pymysql 数据库")
        return cls(
            database_url=database_url,
            demo=values.get("CAMPUS_DEMO", "1" if managed_desktop else "0") == "1",
            secure_cookie=values.get("CAMPUS_SECURE_COOKIE", "0") == "1",
            desktop_key=os.environ.get("CAMPUS_DESKTOP_KEY", ""),
            frontend_dir=Path(values.get("CAMPUS_FRONTEND_DIR", PROJECT_DIR / "frontend" / "dist")),
            admin_username=values.get("CAMPUS_ADMIN_USERNAME", ""),
            admin_password=values.get("CAMPUS_ADMIN_PASSWORD", ""),
            media_dir=Path(values.get("CAMPUS_MEDIA_DIR", data_dir / "media")).resolve(),
            managed_desktop=managed_desktop,
            require_review=values.get("CAMPUS_REQUIRE_REVIEW", "0") == "1",
            lab_database_url=lab_url,
            web_history=values.get("CAMPUS_WEB_HISTORY", "0") == "1",
        )
