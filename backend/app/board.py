from datetime import datetime
from re import fullmatch
from typing import Annotated, Literal

from fastapi import APIRouter, File, Form, HTTPException, Query, Request, UploadFile
from pydantic import ValidationError
from sqlalchemy import delete, func, or_, select, text
from sqlalchemy.dialects.mysql import match

from .media_store import Store
from .models import Category, Claim, Department, Favorite, Item, Location, Media
from .schemas import ItemInput, ItemOutput, ItemPage, Kind, Vocabulary
from .security import Db, Member, OptionalUser
from .services import (ITEM_ROW, PUBLIC_ITEM, apply_item_fields, can_view_item, item_details, item_output,
                       item_stats, locked_item, read_photo, refresh_matches, withdraw)
from .timestamps import now, to_db

router = APIRouter(prefix="/api", tags=["board"])
Photo = Annotated[UploadFile | None, File()]


def parse_form(schema, data):
    try:
        return schema.model_validate_json(data)
    except ValidationError:
        raise HTTPException(422, "请检查表单内容和字段长度") from None


@router.get("/catalog")
def catalog(db: Db):
    return {name: vocabulary(db, name) for name in VOCABULARY}


VOCABULARY = {"categories": Category, "locations": Location, "departments": Department}


def vocabulary(db, kind):
    model = VOCABULARY[kind]
    query = select(model).order_by(model.id)
    if model is Location:
        query = query.where(Location.active.is_(True))
    return [Vocabulary.model_validate(row) for row in db.scalars(query)]


@router.get("/categories", response_model=list[Vocabulary])
def categories(db: Db):
    return vocabulary(db, "categories")


@router.get("/locations", response_model=list[Vocabulary])
def locations(db: Db):
    return vocabulary(db, "locations")


@router.get("/departments", response_model=list[Vocabulary])
def departments(db: Db):
    return vocabulary(db, "departments")


@router.get("/board/stats")
def stats(db: Db):
    return item_stats(db)


def search_filter(db, term):
    exact = or_(Item.title.contains(term, autoescape=True), Item.description.contains(term, autoescape=True))
    matching_locations = select(Location.id).where(Location.name.contains(term, autoescape=True))
    if db.bind.dialect.name == "mysql" and fullmatch("[\u4e00-\u9fff]{2,}", term):
        token_size, global_stopwords, session_stopwords = db.execute(text(
            "SELECT @@ngram_token_size, @@global.innodb_ft_server_stopword_table, @@session.innodb_ft_user_stopword_table"
        )).one()
        if len(term) >= token_size and not (global_stopwords or session_stopwords):
            indexed = match(Item.title, Item.description, against=f'"{term}"').in_boolean_mode()
            exact = indexed & exact
    return or_(exact, Item.location_id.in_(matching_locations))


@router.get("/items", response_model=ItemPage)
def items(db: Db, user: OptionalUser, kind: Kind | None = None, mine: bool = False, favorites: bool = False,
          q: str = Query("", max_length=100), category: int | None = None, location: int | None = None,
          page: int = Query(1, ge=1), page_size: int = Query(9, ge=1, le=48),
          order: Literal["newest", "oldest"] = "newest",
          since: datetime | None = None, status: Literal["open", "handover", "returned", "withdrawn"] | None = None):
    if (mine or favorites) and not user:
        raise HTTPException(401, "请先登录")
    filters = [Item.owner_id == user.id] if mine else [PUBLIC_ITEM]
    if favorites:
        filters.append(Item.id.in_(select(Favorite.item_id).where(Favorite.user_id == user.id)))
    if status:
        filters.append(Item.status == status)
    if kind:
        filters.append(Item.kind == kind)
    if category:
        filters.append(Item.category_id == category)
    if location:
        filters.append(Item.location_id == location)
    if term := q.strip():
        filters.append(search_filter(db, term))
    if since is not None:
        if since.tzinfo is None:
            raise HTTPException(422, "时间筛选需要时区")
        filters.append(or_(
            Item.occurred_date >= since.date(),
            Item.occurred_date.is_(None) & (Item.occurred_at >= to_db(since)),
        ))
    total = db.scalar(select(func.count()).select_from(Item).where(*filters))
    sorting = (Item.occurred_at.asc(), Item.id.asc()) if order == "oldest" else (Item.occurred_at.desc(), Item.id.desc())
    rows = db.execute(ITEM_ROW.where(*filters).order_by(*sorting).offset((page - 1) * page_size).limit(page_size))
    return {"results": [item_output(row, user) for row in rows], "total": total, "page": page, "page_size": page_size}


@router.get("/items/{item_id}", response_model=ItemOutput)
def details(item_id: int, db: Db, user: OptionalUser):
    return item_details(db, item_id, user)


@router.post("/items", response_model=ItemOutput, status_code=201)
def publish(db: Db, user: Member, store: Store, request: Request, data: Annotated[str, Form()], photo: Photo = None):
    payload = parse_form(ItemInput, data)
    content = read_photo(photo)
    review = "pending" if request.app.state.settings.require_review else "approved"
    item = Item(kind=payload.kind, status="open", owner_id=user.id, created_at=now(), review_state=review)
    apply_item_fields(db, item, payload)
    db.add(item)
    refresh_matches(db, item)
    if content:
        db.add(Media(item_id=item.id, **store.save(content, item_photo=True)))
    db.commit()
    return item_details(db, item.id, user)


@router.patch("/items/{item_id}", response_model=ItemOutput)
def edit(item_id: int, db: Db, user: Member, store: Store, request: Request, data: Annotated[str, Form()], photo: Photo = None):
    payload = parse_form(ItemInput, data)
    content = read_photo(photo)
    db.execute(select(Category.id).where(Category.id == payload.category_id).with_for_update()).all()
    item = locked_item(db, item_id)
    if item.owner_id != user.id:
        raise HTTPException(403, "只能编辑自己的发布")
    if item.status != "open" or item.disposition != "active" or item.kind != payload.kind or db.scalar(select(Claim.id).where(
        Claim.item_id == item_id, Claim.status == "pending",
    ).limit(1)):
        raise HTTPException(409, "已有待审核认领或当前状态不允许编辑")
    apply_item_fields(db, item, payload)
    if request.app.state.settings.require_review:
        item.review_state = "pending"
    if content:
        media = db.scalar(select(Media).where(Media.item_id == item.id))
        values = store.save(content, item_photo=True)
        if media is None:
            db.add(Media(item_id=item.id, **values))
        else:
            for key, value in values.items():
                setattr(media, key, value)
        item.sample_photo = None
    refresh_matches(db, item)
    db.commit()
    return item_details(db, item_id, user)


@router.delete("/items/{item_id}", status_code=204)
def remove(item_id: int, db: Db, user: Member):
    item = locked_item(db, item_id)
    if item.owner_id != user.id:
        raise HTTPException(403, "只能撤回自己的发布")
    withdraw(db, item, user)
    db.commit()


@router.get("/items/{item_id}/photo")
def photo(item_id: int, db: Db, user: OptionalUser, store: Store, size: Literal["full", "thumbnail"] = "full"):
    item = db.get(Item, item_id)
    if item is None or not can_view_item(item, user):
        raise HTTPException(404, "找不到该图片")
    media = db.scalar(select(Media).where(Media.item_id == item_id))
    return store.response(media, "找不到该图片", thumbnail=size == "thumbnail")


@router.get("/items/{item_id}/favorite")
def favorite(item_id: int, db: Db, user: Member):
    return {"saved": db.get(Favorite, (user.id, item_id)) is not None}


@router.put("/items/{item_id}/favorite", status_code=204)
def save_favorite(item_id: int, db: Db, user: Member):
    item = locked_item(db, item_id)
    if not can_view_item(item, None):
        raise HTTPException(404, "找不到可收藏的物品")
    if db.get(Favorite, (user.id, item_id)) is None:
        db.add(Favorite(user_id=user.id, item_id=item_id, created_at=now()))
    db.commit()


@router.delete("/items/{item_id}/favorite", status_code=204)
def delete_favorite(item_id: int, db: Db, user: Member):
    db.execute(delete(Favorite).where(Favorite.user_id == user.id, Favorite.item_id == item_id))
    db.commit()
