import os
from io import BytesIO
from secrets import token_urlsafe

import uvicorn
from PIL import Image
from sqlalchemy import URL, func, select
from sqlalchemy.orm import Session

from app.config import PROJECT_DIR, Settings
from app.database import connect
from app.matching import normalized_title
from app.media_store import MediaStore
from app.models import Category, Item, Location, Media, User
from app.seed import CATEGORIES, LOCATIONS, SAMPLES, prepare_database
from app.timestamps import now


DATA = PROJECT_DIR / "storage" / "public-web-preview"
ADMIN = "preview_admin"
PORT = 8090


def owner_password():
    secret = DATA / "owner-password.txt"
    try:
        with secret.open("x", encoding="utf-8") as handle:
            handle.write(token_urlsafe(24))
    except FileExistsError:
        pass
    return secret.read_text(encoding="utf-8").strip()


def seed_public_examples(settings):
    engine = connect(settings)
    try:
        with Session(engine) as db:
            db.connection().exec_driver_sql("BEGIN IMMEDIATE")
            if db.scalar(select(func.count()).select_from(Item)):
                return
            owner = db.scalar(select(User.id).where(User.username == ADMIN))
            categories = {row.name: row.id for row in db.scalars(select(Category))}
            locations = {row.name: row.id for row in db.scalars(select(Location))}
            store = MediaStore(settings.media_dir)
            for kind, title, category, location, photo, description in SAMPLES[:6]:
                title = f"{title}（演示）"
                item = Item(kind=kind, status="open", review_state="approved", title=title,
                            match_title=normalized_title(title), description=description,
                            owner_id=owner, category_id=categories[CATEGORIES[category]],
                            location_id=locations[LOCATIONS[location]],
                            occurred_date=now().date(), occurred_at=now(), created_at=now())
                db.add(item)
                db.flush()
                with Image.open(settings.frontend_dir / "photos" / f"item-{photo}.webp") as image:
                    buffer = BytesIO()
                    image.convert("RGB").save(buffer, "JPEG", quality=88)
                db.add(Media(item_id=item.id, **store.save(buffer.getvalue(), item_photo=True)))
            db.commit()
    finally:
        engine.dispose()


def main():
    frontend = PROJECT_DIR / "frontend" / "dist-web"
    if not (frontend / "index.html").is_file():
        raise SystemExit("请先运行 npm run build:web。")
    DATA.mkdir(parents=True, exist_ok=True)
    settings = Settings(
        database_url=URL.create("sqlite", database=str(DATA / "campus.sqlite3")),
        media_dir=DATA / "media", frontend_dir=frontend, web_history=True,
        secure_cookie=True, require_review=True,
        admin_username=ADMIN, admin_password=owner_password(),
    )
    prepare_database(settings)
    seed_public_examples(settings)

    # app.main also constructs its default app at import time. Keep its configuration local.
    os.environ.update(CAMPUS_DATA_DIR=str(DATA), CAMPUS_DATABASE_URL="", CAMPUS_LAB_DATABASE_URL="")
    from app.main import create_app

    uvicorn.run(create_app(settings), host="127.0.0.1", port=PORT, ws="websockets-sansio",
                proxy_headers=True, forwarded_allow_ips="127.0.0.1")


if __name__ == "__main__":
    main()
