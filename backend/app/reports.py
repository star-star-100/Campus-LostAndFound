from datetime import timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Annotated

from fastapi import APIRouter, HTTPException, Path
from sqlalchemy import DateTime, case, func, select, text

from .models import Category, Claim, Item, Location, User
from .security import Admin, Db, Staff
from .services import PUBLIC_ITEM, item_stats
from .timestamps import now, to_api

router = APIRouter(prefix="/api/admin", tags=["reports"])


def distribution(db, vocabulary, item_reference):
    amount = func.count(Item.id)
    rows = db.execute(select(vocabulary.name, amount)
                      .outerjoin(Item, (item_reference == vocabulary.id) & PUBLIC_ITEM)
                      .group_by(vocabulary.id, vocabulary.name).order_by(amount.desc(), vocabulary.id))
    return [{"name": name, "count": count} for name, count in rows]


def approval_rate(counts):
    accepted = sum(counts.get(status, 0) for status in ("approved", "handed_over", "completed"))
    reviewed = accepted + counts.get("rejected", 0)
    return percent(accepted, reviewed)


def percent(numerator, denominator):
    if denominator:
        value = (Decimal(numerator * 100) / denominator).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        return float(value)
    return None


def publication_trend(db):
    today = now().date()
    first_day = today - timedelta(days=29)
    day = func.date(Item.created_at)
    totals = {str(key): (published, returned) for key, published, returned in db.execute(select(
        day, func.count(Item.id), func.count(case((Item.status == "returned", 1))),
    ).where(Item.created_at >= first_day, Item.review_state == "approved", Item.status != "withdrawn").group_by(day))}
    trend = []
    for offset in range(30):
        label = (first_day + timedelta(days=offset)).isoformat()
        published, returned = totals.get(label, (0, 0))
        trend.append({"day": label, "published": published, "returned": returned})
    return trend


@router.get("/dashboard")
def dashboard(db: Db, user: Staff):
    counts = dict(db.execute(select(Claim.status, func.count()).group_by(Claim.status)).all())
    if db.bind.dialect.name == "mysql":
        stats = dict(db.execute(text("CALL GetDashboardStats()")).mappings().one())
    else:
        stats = {**item_stats(db), "approval_rate": approval_rate(counts)}
    rate = stats["approval_rate"]
    found_count, returned_count = db.execute(select(
        func.count(Item.id), func.count(case((Item.status == "returned", 1))),
    ).where(Item.kind == "found", Item.review_state == "approved", Item.status != "withdrawn")).one()
    return {
        **stats, "approval_rate": float(rate) if rate is not None else None, "claims": counts,
        "return_rate": percent(returned_count, found_count), "trend": publication_trend(db),
        "categories": distribution(db, Category, Item.category_id),
        "locations": distribution(db, Location, Item.location_id),
    }


def sqlite_activity(db, user_id, as_of):
    first_post, lost, found = db.execute(select(
        func.min(Item.created_at),
        func.count(case((Item.kind == "lost", 1))),
        func.count(case((Item.kind == "found", 1))),
    ).where(Item.owner_id == user_id, Item.status != "withdrawn")).one()
    submitted, completed = db.execute(select(
        func.count(Claim.id), func.count(case((Claim.status == "completed", 1))),
    ).where(Claim.applicant_id == user_id)).one()
    return {
        "lost_count": lost, "found_count": found,
        "days_since_first_post": max(0, (as_of - first_post.date()).days) if first_post else None,
        "claim_count": submitted, "completed_count": completed,
    }


@router.get("/reports/users/{user_id}")
def user_activity(user_id: Annotated[int, Path(gt=0)], db: Db, admin: Admin):
    if db.scalar(select(User.id).where(User.id == user_id)) is None:
        raise HTTPException(404, "找不到该用户")
    as_of = now().date()
    if db.bind.dialect.name == "mysql":
        summary = dict(db.execute(text("CALL GetUserActivityReport(:user_id, :as_of)"),
                                  {"user_id": user_id, "as_of": as_of}).mappings().one())
    else:
        summary = sqlite_activity(db, user_id, as_of)
    recent = text(
        "SELECT claim_id, item_id, title, location, status, created_at, last_event_at, last_actor "
        "FROM v_claim_activity WHERE applicant_id = :user_id ORDER BY claim_id DESC LIMIT 5"
    ).columns(created_at=DateTime(), last_event_at=DateTime())
    return {**summary, "recent_claims": [
        {**row, "created_at": to_api(row["created_at"]),
         "last_event_at": to_api(row["last_event_at"]) if row["last_event_at"] else None}
        for row in db.execute(recent, {"user_id": user_id}).mappings()
    ]}
