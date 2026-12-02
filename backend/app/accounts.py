from fastapi import APIRouter, HTTPException, Request, Response
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError

from .models import LoginSession, User
from .schemas import Credentials, Profile, Registration, UserOutput, UserStatus
from .security import COOKIE, Admin, Db, Member, OptionalUser, hash_password, revoke_cookie, signed_in, verify_password

router = APIRouter(prefix="/api", tags=["accounts"])


@router.get("/auth/me", response_model=UserOutput | None)
def session(user: OptionalUser):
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
    user = db.scalar(select(User).where(User.username == payload.username))
    if not verify_password(payload.password, user.password_hash if user else None) or not user.active:
        raise HTTPException(401, "账号或密码有误，或账号已停用")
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


@router.get("/admin/users", response_model=list[UserOutput])
def users(db: Db, admin: Admin):
    return db.scalars(select(User).order_by(User.id.desc()).limit(200)).all()


@router.patch("/admin/users/{user_id}", response_model=UserOutput)
def update_user(user_id: int, payload: UserStatus, db: Db, admin: Admin):
    user = db.scalar(select(User).where(User.id == user_id).with_for_update())
    if user is None:
        raise HTTPException(404, "找不到该用户")
    if user.role == "admin":
        raise HTTPException(409, "管理员账号由部署人员管理")
    user.active = payload.active
    if not user.active:
        db.execute(delete(LoginSession).where(LoginSession.user_id == user.id))
    db.commit()
    return user
