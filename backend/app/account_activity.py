from datetime import timedelta
from math import ceil

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.dialects.mysql import insert as mysql_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert

from .models import LoginThrottle, OperationLog
from .security import token_hash
from .timestamps import now

LOGIN_LIMIT = 5
LOGIN_WINDOW = timedelta(minutes=10)


def client_ip(request):
    return request.client.host[:64] if request.client else ""


def login_bucket(db, request, username):
    time = now()
    key = token_hash(f"{client_ip(request)}\n{username}")
    values = dict(bucket=key, failures=0, expires_at=time + LOGIN_WINDOW)
    if db.bind.dialect.name == "mysql":
        insert = mysql_insert(LoginThrottle).values(**values)
        db.execute(insert.on_duplicate_key_update(bucket=LoginThrottle.bucket))
    else:
        db.execute(sqlite_insert(LoginThrottle).values(**values).on_conflict_do_nothing())
    bucket = db.scalar(select(LoginThrottle).where(LoginThrottle.bucket == key).with_for_update())
    if bucket.expires_at <= time:
        bucket.failures = 0
        bucket.expires_at = time + LOGIN_WINDOW
    if bucket.failures >= LOGIN_LIMIT:
        remaining = ceil((bucket.expires_at - time).total_seconds())
        raise HTTPException(429, "登录尝试过多，请稍后再试", headers={"Retry-After": str(remaining)})
    return bucket


def audit(db, request, action, *, actor=None, target=None, detail=""):
    db.add(OperationLog(actor_id=actor.id if actor else None, action=action, target_type="user",
                        target_id=target.id if target else None, detail=detail,
                        ip=client_ip(request), created_at=now()))
