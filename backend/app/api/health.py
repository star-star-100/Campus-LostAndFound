"""健康检查：用于确认服务存活与数据库连通。"""

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import settings
from app.database import get_db

router = APIRouter(tags=["health"])


@router.get("/health")
def health(db: Session = Depends(get_db)) -> dict:
    db_ok = True
    db_version = None
    try:
        db_version = db.execute(text("SELECT VERSION()")).scalar_one()
    except Exception as exc:  # noqa: BLE001 - 健康检查需要吞掉异常并如实上报
        db_ok = False
        db_version = str(exc)

    return {
        "status": "ok" if db_ok else "degraded",
        "env": settings.app_env,
        "version": "0.1.0",
        "database": {"connected": db_ok, "version": db_version},
    }
