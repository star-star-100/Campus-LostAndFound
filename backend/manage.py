import argparse

from alembic import command
from alembic.config import Config

from app.config import BACKEND_DIR, Settings
from app.database import connect, migrate
from app.seed import seed


def main():
    parser = argparse.ArgumentParser(description="校园失物招领数据库迁移")
    parser.add_argument("--revision", metavar="MESSAGE", help="按当前模型生成下一版迁移")
    args = parser.parse_args()
    settings = Settings.load()
    engine = connect(settings)
    if args.revision:
        config = Config()
        config.set_main_option("script_location", str(BACKEND_DIR / "migrations").replace("%", "%%"))
        with engine.connect() as connection:
            config.attributes["connection"] = connection
            command.revision(config, message=args.revision, autogenerate=True)
    else:
        migrate(engine)
        seed(engine, settings)
        print("Database is ready.")
    engine.dispose()


if __name__ == "__main__":
    main()
