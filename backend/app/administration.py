from datetime import date, timedelta
from functools import lru_cache
from hashlib import sha256
import re
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import Field
from sqlalchemy import DateTime, case, func, select, text
from sqlalchemy.exc import IntegrityError

from .account_activity import audit
from .board import VOCABULARY
from .config import BACKEND_DIR
from .models import Claim, Department, Item, Notification, OperationLog, User
from .reports import approval_rate, dashboard, user_activity
from .schemas import Payload, UserOutput, Vocabulary
from .security import Admin, Db
from .services import PUBLIC_ITEM, notify
from .timestamps import now

router = APIRouter(prefix="/api/admin", tags=["administration"])
VocabularyKind = Literal["categories", "locations", "departments"]
ProcedureName = Literal["GetDashboardStats", "GetUserActivityReport"]
OPEN_CLAIMS = ("pending", "approved", "handed_over")
TRIGGERS = {
    "trg_lost_match": "新增生效寻物时匹配招领并生成去重通知",
    "trg_found_match": "新增生效招领时匹配寻物并生成去重通知",
    "trg_new_claim": "新增待审核认领时通知审核人员",
    "trg_claim_status": "认领状态变化时通知相关账号",
    "trg_lost_removed": "寻物首次撤回时记录历史并通知匹配方",
    "trg_found_removed": "招领首次撤回时记录历史并通知匹配方",
}
TRIGGER_EXAMPLES = {
    "trg_lost_match": "先登记招领，再发布同类寻物。产生一组匹配，双方各收到一条线索通知。",
    "trg_found_match": "先发布寻物，再登记同类招领。产生一组匹配，双方各收到一条线索通知。",
    "trg_new_claim": "新增一条待审核认领，每位启用的审核人员收到一条提醒。",
    "trg_claim_status": "从待审核改为已通过，申请人收到待交接通知。同一状态更新没有新通知。",
    "trg_lost_removed": "首次撤回有匹配的寻物发布，生成一条撤回事件，并通知匹配方。",
    "trg_found_removed": "首次撤回有匹配的招领发布，生成一条撤回事件，并通知匹配方。",
}
PROCEDURES = {
    "UpdateClaimStatus": "由认领状态接口执行",
    "CompleteHandover": "由申请人确认收回接口执行",
    "MatchLostAndFoundItems": "由发布触发器和编辑、审核入口调用",
    "ArchiveOldItems": "由部署方配置的保管期限任务执行",
    "GetUserActivityReport": "在实验中心按用户编号查询",
    "BulkNotifyUsers": "由工作台的系统通知入口有限授权调用",
    "GetDashboardStats": "在实验中心查询工作台指标",
}
FUNCTIONS = {
    "DaysPassed": "以 UTC 自然日计算登记天数",
    "GetUserFoundItemCount": "统计指定用户的招领发布",
    "GetUserLostItemCount": "统计指定用户的寻物发布",
    "GetClaimApprovalRate": "按已审核认领计算通过率",
}


class VocabularyInput(Payload):
    name: str = Field(min_length=2, max_length=40)


class Affiliation(Payload):
    role: Literal["member", "staff"]
    identity: Literal["student", "teacher"]
    department_id: int | None = Field(default=None, gt=0)


class Broadcast(Payload):
    scope: Literal["all", "member", "staff", "admin"]
    key: UUID
    title: str = Field(min_length=2, max_length=100)
    body: str = Field(min_length=2, max_length=800)


class ReportParameters(Payload):
    user_id: int | None = Field(default=None, gt=0)


@lru_cache(maxsize=1)
def trigger_definitions():
    source = BACKEND_DIR / "sql" / "triggers.sql"
    if not source.is_file():
        source = BACKEND_DIR.parent / "database" / "triggers.sql"
    definitions = {}
    for statement in source.read_text(encoding="utf-8").split("$$"):
        if declaration := re.search(r"CREATE TRIGGER `?(\w+)`?", statement):
            definitions[declaration.group(1)] = statement[declaration.start():].strip()
    return definitions

@router.post("/vocabulary/{kind}", response_model=Vocabulary, status_code=201)
def add_vocabulary(kind: VocabularyKind, payload: VocabularyInput, db: Db, admin: Admin, request: Request):
    row = VOCABULARY[kind](name=payload.name)
    db.add(row)
    audit(db, request, "vocabulary_created", actor=admin, detail=f"{kind} {payload.name}")
    try:
        db.commit()
    except IntegrityError:
        raise HTTPException(409, "该名称已存在") from None
    return row


@router.patch("/vocabulary/{kind}/{entry_id}", response_model=Vocabulary)
def rename_vocabulary(kind: VocabularyKind, entry_id: int, payload: VocabularyInput, db: Db, admin: Admin, request: Request):
    row = db.get(VOCABULARY[kind], entry_id)
    if row is None:
        raise HTTPException(404, "找不到该条目")
    row.name = payload.name
    audit(db, request, "vocabulary_renamed", actor=admin, detail=f"{kind} #{entry_id} {payload.name}")
    try:
        db.commit()
    except IntegrityError:
        raise HTTPException(409, "该名称已存在") from None
    return row


@router.patch("/users/{user_id}/affiliation", response_model=UserOutput)
def affiliation(user_id: int, payload: Affiliation, db: Db, admin: Admin, request: Request):
    user = db.scalar(select(User).where(User.id == user_id).with_for_update())
    if user is None:
        raise HTTPException(404, "找不到该用户")
    if user.role == "admin":
        raise HTTPException(409, "管理员账号由部署人员管理")
    if payload.department_id and db.get(Department, payload.department_id) is None:
        raise HTTPException(422, "请选择有效部门")
    user.role, user.identity, user.department_id = payload.role, payload.identity, payload.department_id
    audit(db, request, "user_affiliation", actor=admin, target=user,
          detail=f"{user.username} {user.role} {user.identity} {user.department_id or '-'}")
    db.commit()
    return user


@router.post("/broadcast")
def broadcast(payload: Broadcast, db: Db, admin: Admin, request: Request):
    root_key = f"system:{admin.id}:{payload.key.hex}"
    key = f"{root_key}:{payload.scope}"
    fingerprint = sha256(f"{payload.title}\0{payload.body}".encode()).hexdigest()[:32]
    marker = f"{key} {fingerprint} "
    # Serializes retries from this administrator without locking other senders.
    db.scalar(select(User.id).where(User.id == admin.id).with_for_update())
    prior = db.scalar(select(OperationLog.detail).where(
        OperationLog.actor_id == admin.id, OperationLog.action == "broadcast_notification",
        OperationLog.detail.startswith(root_key + ":", autoescape=True),
    ).limit(1))
    if prior is not None:
        if not prior.startswith(marker):
            raise HTTPException(409, "发送编号已用于其他消息")
        return {"delivered": int(prior.removeprefix(marker))}
    if db.bind.dialect.name == "mysql":
        db.execute(text("CALL BulkNotifyUsers(:scope, :key, :title, :body)"), {
            "scope": payload.scope, "key": key, "title": payload.title, "body": payload.body,
        }).scalar_one()
    else:
        users = select(User.id).where(User.active.is_(True))
        if payload.scope != "all":
            users = users.where(User.role == payload.scope)
        for user_id in db.scalars(users):
            notify(db, user_id, key, payload.title, payload.body)
        db.flush()
    delivered = db.scalar(select(func.count()).select_from(Notification).where(Notification.event_key == key))
    audit(db, request, "broadcast_notification", actor=admin, detail=f"{marker}{delivered}")
    db.commit()
    return {"delivered": delivered}


@router.get("/db/{section}")
def database_objects(section: Literal["triggers", "procedures", "functions", "privileges"], db: Db, admin: Admin):
    if section == "privileges":
        return {"results": [
            {"name": "迁移维护账号", "description": "创建结构、函数、过程和触发器"},
            {"name": "应用服务账号", "description": "执行业务读写与列出的固定过程"},
            {"name": "只读统计账号", "description": "读取报表所需数据和执行只读统计"},
        ]}
    definitions = {"triggers": TRIGGERS, "procedures": PROCEDURES, "functions": FUNCTIONS}[section]
    if section == "triggers":
        statements = trigger_definitions()
        return {"results": [{"name": name, "description": meaning, "definition": statements.get(name, ""),
                            "example": TRIGGER_EXAMPLES[name], "mysql": db.bind.dialect.name == "mysql"}
                            for name, meaning in definitions.items()]}
    return {"results": [{"name": name, "description": meaning, "mysql": db.bind.dialect.name == "mysql"}
                        for name, meaning in definitions.items()]}


@router.post("/db/procedures/{name}/execute")
def run_report(name: ProcedureName, payload: ReportParameters, db: Db, admin: Admin, request: Request):
    if name == "GetDashboardStats":
        result = dashboard(db, admin)
        result = {key: result[key] for key in ("lost", "found", "returned", "approval_rate")}
    else:
        if payload.user_id is None:
            raise HTTPException(422, "请输入用户编号")
        result = user_activity(payload.user_id, db, admin)
        result.pop("recent_claims")
    audit(db, request, "database_report", actor=admin, detail=f"{name} {payload.user_id or '-'}")
    db.commit()
    return {"results": [result]}


@router.get("/db/functions/sample/value")
def function_values(db: Db, admin: Admin, user_id: int = Query(..., gt=0), registered: date | None = None):
    if db.get(User, user_id) is None:
        raise HTTPException(404, "找不到该用户")
    today = now().date()
    report = user_activity(user_id, db, admin)
    counts = dict(db.execute(select(Claim.status, func.count()).group_by(Claim.status)).all())
    if db.bind.dialect.name == "mysql":
        days, rate = db.execute(text("SELECT DaysPassed(:registered, :today), GetClaimApprovalRate()"),
                               {"registered": registered, "today": today}).one()
    else:
        days = max(0, (today - registered).days) if registered else None
        rate = approval_rate(counts)
    return {"results": [
        {"name": "DaysPassed", "value": days},
        {"name": "GetUserFoundItemCount", "value": report["found_count"]},
        {"name": "GetUserLostItemCount", "value": report["lost_count"]},
        {"name": "GetClaimApprovalRate", "value": float(rate) if rate is not None else None},
    ]}


@router.get("/queries/{name}")
def preset(name: Literal["join", "nested", "aggregate"], db: Db, admin: Admin,
           days: int = Query(30, ge=1, le=3650), limit: int = Query(30, ge=1, le=100)):
    cutoff = now() - timedelta(days=days)
    if name == "join":
        statement = text("SELECT claim_id, title, location, status, last_actor, created_at "
                         "FROM v_claim_activity ORDER BY claim_id DESC LIMIT :limit").columns(created_at=DateTime())
        rows = db.execute(statement, {"limit": limit}).mappings()
    elif name == "nested":
        outstanding = select(Claim.id).where(Claim.item_id == Item.id, Claim.status.in_(OPEN_CLAIMS)).exists()
        rows = db.execute(select(Item.id, Item.title, Item.status, Item.disposition, Item.created_at)
                          .where(Item.kind == "found", Item.status == "open", Item.review_state == "approved",
                                 Item.disposition.in_(("active", "pending_disposal")), ~outstanding,
                                 func.coalesce(Item.retained_from, Item.created_at) <= cutoff)
                          .order_by(Item.created_at, Item.id).limit(limit)).mappings()
    else:
        day = func.date(Item.created_at).label("day")
        rows = db.execute(select(day, func.count().label("published"),
                                func.count(case((Item.status == "returned", 1))).label("returned"))
                          .where(PUBLIC_ITEM, Item.created_at >= cutoff)
                          .group_by(day).order_by(day.desc()).limit(limit)).mappings()
    return {"results": [dict(row) for row in rows]}
