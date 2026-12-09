from fastapi import APIRouter, HTTPException, Query, Request, Response
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError

from .account_activity import audit, login_bucket
from .models import LoginSession, OperationLog, User
from .schemas import Credentials, Profile, Registration, UserOutput, UserPage, UserStatus
from .security import COOKIE, Admin, Db, Member, OptionalUser, hash_password, renew_session, revoke_cookie, signed_in, verify_password
from .timestamps import to_api

router = APIRouter(prefix="/api", tags=["accounts"])


@router.get("/auth/me", response_model=UserOutput | None)
def session(user: OptionalUser, db: Db, request: Request, response: Response):
    if user:
        renew_session(db, request, response)
    return user


@router.post("/auth/register", status_code=201, response_model=UserOutput)
def register(payload: Registration, db: Db, request: Request, response: Response):
    if db.scalar(select(User.id).where(User.username == payload.username)):
        raise HTTPException(409, "该用户名已被注册")
    user = User(username=payload.username, name=payload.name, password_hash=hash_password(payload.password))
    db.add(user)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "该用户名已被注册") from None
    return signed_in(db, user, request, response)


@router.post("/auth/login", response_model=UserOutput)
def login(payload: Credentials, db: Db, request: Request, response: Response):
    bucket = login_bucket(db, request, payload.username)
    user = db.scalar(select(User).where(User.username == payload.username))
    if not verify_password(payload.password, user.password_hash if user else None) or not user.active:
        bucket.failures += 1
        audit(db, request, "login_failed", target=user, detail=payload.username)
        db.commit()
        raise HTTPException(401, "账号或密码有误，或账号已停用")
    db.delete(bucket)
    audit(db, request, "login_succeeded", actor=user, target=user, detail=user.username)
    return signed_in(db, user, request, response)


@router.post("/auth/logout", status_code=204)
def logout(db: Db, request: Request):
    revoke_cookie(db, request)
    db.commit()
    response = Response(status_code=204)
    response.delete_cookie(COOKIE, samesite="strict")
    return response


@router.patch("/users/me", response_model=UserOutput)
def edit_profile(payload: Profile, db: Db, user: Member):
    user.name = payload.name
    db.commit()
    return user


@router.get("/admin/users", response_model=list[UserOutput] | UserPage)
def users(db: Db, admin: Admin, before: int | None = None, limit: int | None = Query(None, ge=1, le=100)):
    query = select(User).order_by(User.id.desc())
    if before is not None:
        query = query.where(User.id < before)
    if limit is None:
        return db.scalars(query.limit(200)).all()
    rows = db.scalars(query.limit(limit + 1)).all()
    return {"results": rows[:limit], "next_cursor": rows[limit - 1].id if len(rows) > limit else None}


@router.patch("/admin/users/{user_id}", response_model=UserOutput)
def update_user(user_id: int, payload: UserStatus, db: Db, admin: Admin, request: Request):
    user = db.scalar(select(User).where(User.id == user_id).with_for_update())
    if user is None:
        raise HTTPException(404, "找不到该用户")
    if user.role == "admin":
        raise HTTPException(409, "管理员账号由部署人员管理")
    if user.active != payload.active:
        audit(db, request, "user_enabled" if payload.active else "user_disabled", actor=admin, target=user,
              detail=user.username)
    user.active = payload.active
    if not user.active:
        db.execute(delete(LoginSession).where(LoginSession.user_id == user.id))
    db.commit()
    return user


@router.get("/admin/audit")
def audit_entries(db: Db, admin: Admin, before: int | None = None, limit: int = Query(40, ge=1, le=100)):
    query = select(OperationLog, User.name).outerjoin(User, User.id == OperationLog.actor_id)
    if before is not None:
        query = query.where(OperationLog.id < before)
    rows = db.execute(query.order_by(OperationLog.id.desc()).limit(limit + 1)).all()
    return {"next_cursor": rows[limit - 1][0].id if len(rows) > limit else None, "results": [
        {"id": log.id, "actor": actor, "action": log.action, "target_id": log.target_id, "detail": log.detail,
         "ip": log.ip, "created_at": to_api(log.created_at)} for log, actor in rows[:limit]
    ]}
