from pathlib import Path

from alembic import command
from alembic.config import Config
from fastapi import Request
from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from .config import BACKEND_DIR, Settings


def connect(settings: Settings) -> Engine:
    sqlite = settings.database_url.get_backend_name() == "sqlite"
    engine = create_engine(
        settings.database_url,
        pool_pre_ping=True,
        connect_args={"timeout": 15, "check_same_thread": False} if sqlite else {"connect_timeout": 5},
        isolation_level="SERIALIZABLE" if sqlite else "READ COMMITTED",
        hide_parameters=True,
    )
    if sqlite:
        @event.listens_for(engine, "connect")
        def configure_sqlite(connection, record):
            cursor = connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.execute("PRAGMA journal_mode=WAL")
            cursor.close()
    return engine


def migrate(engine: Engine, directory: Path = BACKEND_DIR / "migrations"):
    config = Config()
    config.set_main_option("script_location", str(directory).replace("%", "%%"))
    with engine.connect() as connection:
        sqlite = connection.dialect.name == "sqlite"
        config.attributes["connection"] = connection
        if sqlite:
            # A batch migration can replace a table referenced by other tables.
            connection.exec_driver_sql("PRAGMA foreign_keys=OFF")
            connection.commit()
        try:
            with connection.begin():
                if sqlite:
                    connection.exec_driver_sql("BEGIN IMMEDIATE")
                command.upgrade(config, "head")
                if sqlite and connection.exec_driver_sql("PRAGMA foreign_key_check").first():
                    raise RuntimeError("SQLite migration violated a foreign-key constraint")
        finally:
            if sqlite:
                connection.exec_driver_sql("PRAGMA foreign_keys=ON")
                connection.commit()


def get_db(request: Request):
    with Session(request.app.state.engine, expire_on_commit=False) as db:
        if request.method in {"POST", "PATCH", "PUT", "DELETE"} and db.bind.dialect.name == "sqlite":
            db.connection().exec_driver_sql("BEGIN IMMEDIATE")
        yield db
