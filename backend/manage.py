import argparse

from alembic import command
from sqlalchemy import update
from sqlalchemy.orm import Session

from app.config import Settings
from app.database import connect, migration_config
from app.models import Item
from app.lifecycle import mark_due
from app.seed import prepare_database


def main():
    parser = argparse.ArgumentParser(description="校园失物招领数据库迁移")
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--revision", metavar="MESSAGE", help="按当前模型生成下一版迁移")
    action.add_argument("--seed-demo", action="store_true", help="在指定的演示空库载入样例数据")
    action.add_argument("--clear-demo-photos", action="store_true", help="清除正式库里的静态演示照片映射")
    action.add_argument("--archive", type=int, metavar="DAYS", help="标记超过保管期限且可处置的招领物品")
    args = parser.parse_args()
    settings = Settings.load()
    if args.archive is not None:
        if not 1 <= args.archive <= 3650:
            parser.error("--archive days must be between 1 and 3650")
        engine = connect(settings)
        try:
            with Session(engine) as db:
                if engine.dialect.name == "sqlite":
                    db.connection().exec_driver_sql("BEGIN IMMEDIATE")
                count = mark_due(db, args.archive)
                db.commit()
            print(f"Marked {count} items for staff disposition.")
        finally:
            engine.dispose()
        return
    if args.seed_demo and not settings.demo:
        parser.error("--seed-demo requires CAMPUS_DEMO=1")
    if args.clear_demo_photos:
        if settings.demo:
            parser.error("--clear-demo-photos requires CAMPUS_DEMO=0")
        engine = connect(settings)
        try:
            with engine.begin() as connection:
                result = connection.execute(update(Item).where(Item.sample_photo.is_not(None)).values(sample_photo=None))
                print(f"Cleared {result.rowcount} demo photo references.")
        finally:
            engine.dispose()
        return
    if args.revision:
        engine = connect(settings)
        try:
            config = migration_config()
            with engine.connect() as connection:
                config.attributes["connection"] = connection
                command.revision(config, message=args.revision, autogenerate=True)
        finally:
            engine.dispose()
    else:
        prepare_database(settings, demo=args.seed_demo)
        print("Database is ready.")


if __name__ == "__main__":
    main()
