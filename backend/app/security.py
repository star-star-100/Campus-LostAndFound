import hashlib
import hmac
import secrets
from datetime import timedelta
from typing import Annotated

from fastapi import Depends, HTTPException, Request, Response
from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from .database import get_db
from .models import LoginSession, User
from .timestamps import now

COOKIE = "campus_session"
SESSION_AGE = 7 * 24 * 3600
PASSWORD_ROUNDS = 600_000
Db = Annotated[Session, Depends(get_db)]


def password_digest(password, salt):
    return hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), PASSWORD_ROUNDS).hex()


def hash_password(password):
    salt = secrets.token_hex(16)
    return f"{salt}:{password_digest(password, salt)}"


def verify_password(password, encoded):
    salt, expected = (encoded or ("00" * 16 + ":")).split(":", 1)
    return hmac.compare_digest(password_digest(password, salt), expected)


def token_hash(token):
    return hashlib.sha256(token.encode()).hexdigest()


def revoke_cookie(db, request):
    if token := request.cookies.get(COOKIE):
        db.execute(delete(LoginSession).where(LoginSession.token_hash == token_hash(token)))


def signed_in(db, user, request, response):
    revoke_cookie(db, request)
    db.execute(delete(LoginSession).where(LoginSession.expires_at <= now()))
    token = secrets.token_urlsafe(32)
    db.add(LoginSession(token_hash=token_hash(token), user_id=user.id, expires_at=now() + timedelta(seconds=SESSION_AGE)))
    db.commit()
    set_session_cookie(response, request, token, SESSION_AGE)
    return user


def set_session_cookie(response, request, token, age):
    response.set_cookie(COOKIE, token, max_age=age, httponly=True,
                        secure=request.app.state.settings.secure_cookie, samesite="strict")


def renew_session(db, request, response):
    token = request.cookies[COOKIE]
    digest = token_hash(token)
    time = now()
    cutoff = time + timedelta(days=1)
    expires = db.scalar(select(LoginSession.expires_at).where(LoginSession.token_hash == digest))
    if expires is None or not (time < expires <= cutoff):
        return
    result = db.execute(update(LoginSession).where(
        LoginSession.token_hash == digest, LoginSession.expires_at > time,
        LoginSession.expires_at <= cutoff,
    ).values(expires_at=time + timedelta(seconds=SESSION_AGE)))
    if result.rowcount:
        db.commit()
    expires = db.scalar(select(LoginSession.expires_at).where(LoginSession.token_hash == digest))
    if expires and expires > time:
        set_session_cookie(response, request, token, int((expires - time).total_seconds()))


def optional_user(request: Request, db: Db):
    token = request.cookies.get(COOKIE)
    if not token:
        return None
    return db.scalar(select(User).join(LoginSession, LoginSession.user_id == User.id).where(
        LoginSession.token_hash == token_hash(token), LoginSession.expires_at > now(), User.active.is_(True),
    ))


def required_user(user=Depends(optional_user)):
    if user is None:
        raise HTTPException(401, "请先登录")
    return user


def staff_user(user=Depends(required_user)):
    if user.role not in ("staff", "admin"):
        raise HTTPException(403, "此操作需要工作人员权限")
    return user


def admin_user(user=Depends(required_user)):
    if user.role != "admin":
        raise HTTPException(403, "此操作需要管理员权限")
    return user


OptionalUser = Annotated[User | None, Depends(optional_user)]
Member = Annotated[User, Depends(required_user)]
Staff = Annotated[User, Depends(staff_user)]
Admin = Annotated[User, Depends(admin_user)]
