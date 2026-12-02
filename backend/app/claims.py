from typing import Annotated, Literal

from fastapi import APIRouter, Form, HTTPException, Response
from sqlalchemy import func, or_, select

from .board import Photo, parse_form
from .models import Category, Claim, ClaimEvent, Item, Match, Media, Notification, User
from .schemas import ClaimInput, ClaimStatus, Review
from .security import Db, Member, Staff, now, utc
from .services import (CLAIM_ROW, ITEM_ROW, claim_access, claim_output, item_output, item_stats,
                       locked_item, notify, read_photo, record_claim, update_claim)

router = APIRouter(prefix="/api", tags=["claims and management"])


@router.post("/claims", status_code=201)
def apply(db: Db, user: Member, data: Annotated[str, Form()], photo: Photo = None):
    payload = parse_form(ClaimInput, data)
    content = read_photo(photo)
    item = locked_item(db, payload.item_id)
    if item.kind != "found" or item.status != "open":
        raise HTTPException(409, "当前物品不可认领")
    if item.owner_id == user.id:
        raise HTTPException(409, "不能认领自己发布的物品")
    if db.scalar(select(Claim.id).where(Claim.item_id == item.id, Claim.applicant_id == user.id,
                                       Claim.status.in_(("pending", "approved", "handed_over"))).limit(1)):
        raise HTTPException(409, "您已提交过在处理中的认领")
    claim = Claim(item_id=item.id, applicant_id=user.id, description=payload.description, created_at=now())
    db.add(claim)
    db.flush()
    if content:
        db.add(Media(claim_id=claim.id, content=content))
    record_claim(db, claim, user, "pending")
    reviewers = db.scalars(select(User.id).where(User.active.is_(True), User.role.in_(("staff", "admin"))))
    for reviewer_id in reviewers:
        notify(db, reviewer_id, f"review:{claim.id}", "有新的认领申请",
               f"「{item.title}」等待审核。", item.id, claim.id)
    db.commit()
    return claim_output(db.execute(CLAIM_ROW.where(Claim.id == claim.id)).one())


@router.get("/claims/mine")
def my_claims(db: Db, user: Member):
    rows = db.execute(CLAIM_ROW.where(Claim.applicant_id == user.id).order_by(Claim.id.desc()))
    return [claim_output(row) for row in rows]


@router.get("/admin/claims")
def review_queue(db: Db, user: Staff, status: ClaimStatus | None = None):
    query = CLAIM_ROW.where(Claim.status == status) if status else CLAIM_ROW
    return [claim_output(row) for row in db.execute(query.order_by(Claim.id.desc()).limit(200))]


@router.get("/claims/{claim_id}")
def details(claim_id: int, db: Db, user: Member):
    row = claim_access(db, claim_id, user)
    history = db.execute(select(ClaimEvent, User.name).join(User, User.id == ClaimEvent.actor_id)
                         .where(ClaimEvent.claim_id == claim_id).order_by(ClaimEvent.id))
    return {**claim_output(row), "owned": row[0].applicant_id == user.id, "history": [
        {"status": event.status, "actor": actor, "note": event.note, "created_at": utc(event.created_at)}
        for event, actor in history
    ]}


@router.get("/claims/{claim_id}/evidence")
def evidence(claim_id: int, db: Db, user: Member):
    claim_access(db, claim_id, user)
    content = db.scalar(select(Media.content).where(Media.claim_id == claim_id))
    if not content:
        raise HTTPException(404, "找不到该认领证明")
    return Response(content, media_type="image/jpeg", headers={"Cache-Control": "private, no-store"})


@router.post("/claims/{claim_id}/cancel")
def cancel(claim_id: int, db: Db, user: Member):
    return update_claim(db, claim_id, user, "cancel", "")


@router.post("/claims/{claim_id}/complete")
def confirm_receipt(claim_id: int, db: Db, user: Member):
    return update_claim(db, claim_id, user, "complete", "")


@router.post("/claims/{claim_id}/{action}")
def review(claim_id: int, action: Literal["approve", "reject", "handover"], payload: Review, db: Db, user: Staff):
    return update_claim(db, claim_id, user, action, payload.note)


@router.get("/notifications")
def notifications(db: Db, user: Member):
    query = select(Notification).where(Notification.user_id == user.id)
    unread = db.scalar(select(func.count()).select_from(query.where(Notification.read.is_(False)).subquery()))
    rows = db.scalars(query.order_by(Notification.id.desc()).limit(100))
    return {"unread": unread, "results": [
        {"id": row.id, "title": row.title, "body": row.body, "read": row.read,
         "claim_id": row.claim_id, "item_id": row.item_id, "created_at": utc(row.created_at)}
        for row in rows
    ]}


@router.patch("/notifications/{notice_id}/read", status_code=204)
def mark_read(notice_id: int, db: Db, user: Member):
    notice = db.scalar(select(Notification).where(Notification.id == notice_id, Notification.user_id == user.id))
    if notice is None:
        raise HTTPException(404, "找不到该通知")
    notice.read = True
    db.commit()


@router.get("/matches")
def matches(db: Db, user: Member):
    owned = select(Item.id).where(Item.owner_id == user.id, Item.status == "open")
    active = select(Item.id).where(Item.status == "open")
    rows = db.scalars(select(Match).where(or_(Match.lost_id.in_(owned), Match.found_id.in_(owned)),
                                         Match.lost_id.in_(active), Match.found_id.in_(active))
                      .order_by(Match.score.desc(), Match.id.desc()).limit(100)).all()
    ids = {item_id for row in rows for item_id in (row.lost_id, row.found_id)}
    details_by_id = {row[0].id: item_output(row, user) for row in db.execute(ITEM_ROW.where(Item.id.in_(ids)))}
    return [{"id": row.id, "score": row.score, "lost": details_by_id[row.lost_id],
             "found": details_by_id[row.found_id]} for row in rows
            if row.lost_id in details_by_id and row.found_id in details_by_id]


@router.get("/admin/dashboard")
def dashboard(db: Db, user: Staff):
    counts = dict(db.execute(select(Claim.status, func.count()).group_by(Claim.status)).all())
    categories = db.execute(select(Category.name, func.count(Item.id)).outerjoin(
        Item, (Item.category_id == Category.id) & (Item.status != "withdrawn"),
    ).group_by(Category.id, Category.name).order_by(func.count(Item.id).desc(), Category.id)).all()
    return {**item_stats(db), "claims": counts, "categories": [{"name": name, "count": count} for name, count in categories]}
