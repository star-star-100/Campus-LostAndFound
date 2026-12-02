from datetime import date, datetime, time, timedelta
from io import BytesIO

from fastapi import HTTPException, UploadFile
from PIL import Image, ImageOps, UnidentifiedImageError
from sqlalchemy import delete, func, or_, select

from .matching import match_score, matching_weights
from .models import Category, Claim, ClaimEvent, Item, Location, Match, Media, Notification, User
from .timestamps import now, to_api, to_db

ITEM_ROW = (
    select(Item, Category, Location, User.name, Media.id.label("media_id"))
    .join(Category, Category.id == Item.category_id)
    .join(Location, Location.id == Item.location_id)
    .join(User, User.id == Item.owner_id)
    .outerjoin(Media, Media.item_id == Item.id)
)
CLAIM_ROW = (
    select(Claim, Item.title, User.name, Media.id.label("media_id"))
    .join(Item, Item.id == Claim.item_id)
    .join(User, User.id == Claim.applicant_id)
    .outerjoin(Media, Media.claim_id == Claim.id)
)
CLAIM_LABELS = {"pending": "待审核", "approved": "待交接", "handed_over": "待确认收回", "rejected": "已驳回",
                "cancelled": "已取消", "completed": "已完成"}
CLAIM_TRANSITIONS = {
    "approve": ("pending", "open", "approved"),
    "reject": ("pending", "open", "rejected"),
    "cancel": ("pending", "open", "cancelled"),
    "handover": ("approved", "handover", "handed_over"),
    "complete": ("handed_over", "handover", "completed"),
}
MAX_UPLOAD = 3 * 1024 * 1024


def item_output(row, user):
    item, category, location, publisher, media_id = row
    return {
        "id": item.id, "kind": item.kind, "status": item.status, "title": item.title,
        "description": item.description, "occurred_at": to_api(item.occurred_at) if item.occurred_date is None else None,
        "occurred_date": item.occurred_date, "created_at": to_api(item.created_at),
        "category": category, "location": location, "publisher": publisher,
        "owned": bool(user and item.owner_id == user.id),
        "photo": f"/api/items/{item.id}/photo" if media_id else None,
        "thumbnail": f"/api/items/{item.id}/photo?size=thumbnail" if media_id else None,
        "sample_photo": item.sample_photo,
    }


def can_view_item(item, user):
    return item.status != "withdrawn" or bool(user and (user.id == item.owner_id or user.role in ("staff", "admin")))


def item_details(db, item_id, user):
    row = db.execute(ITEM_ROW.where(Item.id == item_id)).one_or_none()
    if row is None or not can_view_item(row[0], user):
        raise HTTPException(404, "找不到该物品")
    return item_output(row, user)


def locked_item(db, item_id):
    item = db.scalar(select(Item).where(Item.id == item_id).with_for_update())
    if item is None:
        raise HTTPException(404, "找不到该物品")
    return item


def claim_output(row):
    claim, title, applicant, media_id = row
    return {"id": claim.id, "item_id": claim.item_id, "title": title, "applicant": applicant,
            "description": claim.description, "status": claim.status, "created_at": to_api(claim.created_at),
            "photo": f"/api/claims/{claim.id}/evidence" if media_id else None}


def claim_access(db, claim_id, user):
    row = db.execute(CLAIM_ROW.where(Claim.id == claim_id)).one_or_none()
    if row is None or (row[0].applicant_id != user.id and user.role not in ("staff", "admin")):
        raise HTTPException(404, "找不到该认领申请")
    return row


def read_photo(upload: UploadFile | None):
    if upload is None:
        return None
    with upload.file as file:
        raw = file.read(MAX_UPLOAD + 1)
    if len(raw) > MAX_UPLOAD:
        raise HTTPException(413, "图片大小不能超过 3 MB")
    try:
        with Image.open(BytesIO(raw), formats=("JPEG", "PNG", "WEBP")) as image:
            if image.width * image.height > 20_000_000:
                raise HTTPException(422, "图片分辨率过高")
            image = ImageOps.exif_transpose(image)
            image.thumbnail((1400, 1400))
            output = BytesIO()
            image.convert("RGB").save(output, "JPEG", quality=84, optimize=True)
            return output.getvalue()
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError):
        raise HTTPException(422, "请上传有效的 JPG、PNG 或 WebP 图片") from None


def notify(db, user_id, key, title, body, item_id=None, claim_id=None):
    db.add(Notification(user_id=user_id, event_key=key, title=title, body=body,
                        item_id=item_id, claim_id=claim_id, created_at=now()))


def record_claim(db, claim, actor, status, note=""):
    claim.status = status
    db.add(ClaimEvent(claim_id=claim.id, actor_id=actor.id, status=status, note=note, created_at=now()))


def notify_claim(db, item, claim, note=""):
    label = CLAIM_LABELS[claim.status]
    notify(db, claim.applicant_id, f"claim:{claim.id}:{claim.status}", f"认领进度 · {label}",
           f"「{item.title}」的认领申请{label}。" + (f" 备注：{note}" if note else ""), item.id, claim.id)


def withdraw(db, item, user):
    if item.status != "open":
        raise HTTPException(409, "当前状态无法撤回")
    claims = db.scalars(select(Claim).where(Claim.item_id == item.id, Claim.status == "pending").with_for_update())
    for claim in claims:
        note = "发布者已撤回该物品"
        record_claim(db, claim, user, "rejected", note)
        notify_claim(db, item, claim, note)
    item.status = "withdrawn"


def update_claim(db, claim_id, actor, action, note):
    applicant_action = action in ("cancel", "complete")
    lookup = select(Claim.item_id).where(Claim.id == claim_id)
    if applicant_action:
        lookup = lookup.where(Claim.applicant_id == actor.id)
    item_id = db.scalar(lookup)
    if item_id is None:
        if action == "complete":
            raise HTTPException(403, "仅认领申请人可以确认收回")
        raise HTTPException(404, "找不到该认领申请")
    item = locked_item(db, item_id)
    claim = db.scalar(select(Claim).where(Claim.id == claim_id).with_for_update())
    if not applicant_action and claim.applicant_id == actor.id:
        raise HTTPException(403, "不能处理自己的认领申请")
    claim_status, item_status, next_status = CLAIM_TRANSITIONS[action]
    if (claim.status, item.status) != (claim_status, item_status):
        raise HTTPException(409, "状态已变化，请刷新页面后再处理")
    if action == "approve":
        item.status = "handover"
        others = db.scalars(select(Claim).where(
            Claim.item_id == item.id, Claim.id != claim.id, Claim.status == "pending",
        ).with_for_update())
        for other in others:
            closing = "该物品已有获批的认领申请"
            record_claim(db, other, actor, "rejected", closing)
            notify_claim(db, item, other, closing)
    if action == "complete":
        item.status = "returned"
    record_claim(db, claim, actor, next_status, note)
    notify_claim(db, item, claim, note)
    if action in ("approve", "handover", "complete") and item.owner_id != claim.applicant_id:
        label = CLAIM_LABELS[next_status]
        notify(db, item.owner_id, f"owner-claim:{claim.id}:{next_status}", f"招领进度 · {label}",
               f"您发布的「{item.title}」{label}。", item.id)
    db.commit()
    return {"status": next_status}


def apply_item_fields(db, item, payload):
    category = db.scalar(select(Category).where(Category.id == payload.category_id).with_for_update())
    if category is None or db.get(Location, payload.location_id) is None:
        raise HTTPException(422, "请选择有效的分类和地点")
    if payload.occurred_date is not None:
        if payload.occurred_date > date.today():
            raise HTTPException(422, "发生日期不能晚于今天")
        occurred_at = datetime.combine(payload.occurred_date, time.min)
    else:
        occurred_at = to_db(payload.occurred_at)
        if occurred_at > now() + timedelta(minutes=10):
            raise HTTPException(422, "发生时间不能晚于现在")
    for field in ("title", "description", "category_id", "location_id"):
        setattr(item, field, getattr(payload, field))
    item.occurred_at = occurred_at
    item.occurred_date = payload.occurred_date


def refresh_matches(db, item):
    db.flush()
    db.execute(delete(Match).where(or_(Match.lost_id == item.id, Match.found_id == item.id)))
    weights = matching_weights(db)
    candidates = db.scalars(select(Item).where(
        Item.kind != item.kind, Item.status == "open", Item.category_id == item.category_id,
        Item.owner_id != item.owner_id, Item.occurred_at.between(item.occurred_at - timedelta(days=14),
                                                               item.occurred_at + timedelta(days=14)),
    ))
    for candidate in candidates:
        lost, found = (item, candidate) if item.kind == "lost" else (candidate, item)
        if found.occurred_at < lost.occurred_at - timedelta(days=1):
            continue
        score = match_score(lost, found, weights)
        if score < weights["threshold"]:
            continue
        db.add(Match(lost_id=lost.id, found_id=found.id, score=score))
        key = f"match:{lost.id}:{found.id}"
        for target, related in ((lost, found), (found, lost)):
            if not db.scalar(select(Notification.id).where(
                Notification.user_id == target.owner_id, Notification.event_key == key,
            )):
                notify(db, target.owner_id, key, "发现相似物品",
                       f"「{target.title}」有新线索，可以查看「{related.title}」。", related.id)


def item_stats(db):
    return {
        "lost": db.scalar(select(func.count()).select_from(Item).where(Item.kind == "lost", Item.status == "open")),
        "found": db.scalar(select(func.count()).select_from(Item).where(Item.kind == "found", Item.status == "open")),
        "returned": db.scalar(select(func.count()).select_from(Item).where(Item.status == "returned")),
    }
