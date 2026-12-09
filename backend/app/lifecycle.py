from datetime import timedelta
from typing import Literal

from fastapi import APIRouter, HTTPException, Query
from sqlalchemy import func, or_, select, text
from sqlalchemy.orm import Session

from .models import Claim, Item, ItemEvent, User
from .schemas import ItemOutput, Review
from .security import Db, Staff
from .services import ITEM_ROW, item_output, locked_item, notify, refresh_matches
from .timestamps import now, to_api

router = APIRouter(prefix="/api/admin/items", tags=["publication and retention"])
ACTIVE_CLAIMS = ("pending", "approved", "handed_over")
DISPOSITIONS = {"retain": "active", "archive": "archived", "dispose": "disposed", "donate": "donated"}
ACTION_LABELS = {"approve": "发布已通过", "reject": "发布未通过", "retain": "继续保管",
                 "archive": "已归档", "dispose": "已处置", "donate": "已登记捐赠"}


def record_item(db, item, action, actor_id=None, note="", created_at=None):
    event = ItemEvent(item_id=item.id, actor_id=actor_id, action=action, note=note, created_at=created_at or now())
    db.add(event)
    return event


def mark_due(db: Session, days: int, batch: int = 100):
    date = now()
    cutoff = date - timedelta(days=days)
    if db.bind.dialect.name == "mysql":
        return db.execute(text("CALL ArchiveOldItems(:cutoff, :time, :batch)"),
                          {"cutoff": cutoff, "time": date, "batch": batch}).scalar_one()
    candidates = db.scalars(select(Item).where(
        Item.kind == "found", Item.status == "open", Item.review_state == "approved", Item.disposition == "active",
        func.coalesce(Item.retained_from, Item.created_at) <= cutoff,
        ~select(Claim.id).where(Claim.item_id == Item.id, Claim.status.in_(ACTIVE_CLAIMS)).exists(),
    ).order_by(Item.id).limit(batch))
    count = 0
    for item in candidates:
        item.disposition = "pending_disposal"
        record_item(db, item, "marked_due", created_at=date)
        count += 1
    return count


@router.get("")
def queue(db: Db, staff: Staff, stage: Literal["review", "disposition"], before: int | None = None,
          limit: int = Query(40, ge=1, le=100)):
    condition = Item.review_state == "pending" if stage == "review" else Item.disposition == "pending_disposal"
    query = ITEM_ROW.where(Item.status == "open", condition)
    if before is not None:
        query = query.where(Item.id < before)
    rows = db.execute(query.order_by(Item.id.desc()).limit(limit + 1)).all()
    return {"results": [item_output(row, staff) for row in rows[:limit]],
            "next_cursor": rows[limit - 1][0].id if len(rows) > limit else None}


@router.get("/{item_id}/history")
def history(item_id: int, db: Db, staff: Staff):
    if db.get(Item, item_id) is None:
        raise HTTPException(404, "找不到该物品")
    rows = db.execute(select(ItemEvent, User.name).outerjoin(User, User.id == ItemEvent.actor_id)
                      .where(ItemEvent.item_id == item_id).order_by(ItemEvent.id))
    return [{"action": event.action, "actor": actor, "note": event.note, "created_at": to_api(event.created_at)}
            for event, actor in rows]


@router.post("/{item_id}/{action}", response_model=ItemOutput)
def decide(item_id: int, action: Literal["approve", "reject", "retain", "archive", "dispose", "donate"],
           payload: Review, db: Db, staff: Staff):
    if action in ("reject", "dispose", "donate") and not payload.note:
        raise HTTPException(422, "请填写处理说明")
    item = locked_item(db, item_id)
    if item.owner_id == staff.id:
        raise HTTPException(403, "请由其他工作人员处理本人发布")
    if item.status != "open":
        raise HTTPException(409, "物品状态已变化")
    if action in ("approve", "reject"):
        if item.disposition != "active" or item.review_state != "pending":
            raise HTTPException(409, "物品当前不在待审核状态")
        item.review_state = "approved" if action == "approve" else "rejected"
    else:
        if item.disposition != "pending_disposal":
            raise HTTPException(409, "物品当前不在待处置状态")
        item.disposition = DISPOSITIONS[action]
        if action == "retain":
            item.retained_from = now()
    refresh_matches(db, item)
    event = record_item(db, item, action, staff.id, payload.note)
    db.flush()
    title = ACTION_LABELS[action]
    notify(db, item.owner_id, f"item-event:{event.id}", title,
           f"「{item.title}」{title}。" + (f" {payload.note}" if payload.note else ""), item.id)
    db.commit()
    return item_output(db.execute(ITEM_ROW.where(Item.id == item.id)).one(), staff)
