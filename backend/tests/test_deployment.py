import unittest
from contextlib import ExitStack
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory

from alembic import command
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import URL, inspect, text

from app.config import Settings
from app.database import connect, migrate, migration_config
from app.main import create_app
from app.seed import prepare_database


class DeploymentStartup(unittest.TestCase):
    def test_browser_routes_serve_entry_without_masking_missing_api_or_assets(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            frontend = root / "dist"
            frontend.mkdir()
            (frontend / "index.html").write_text("<main>拾回</main>", encoding="utf-8")
            settings = Settings(database_url=URL.create("sqlite", database=str(root / "web.sqlite3")),
                                frontend_dir=frontend, media_dir=root / "media", web_history=True)
            prepare_database(settings)
            with TestClient(create_app(settings)) as client:
                headers = {"Accept": "text/html"}
                response = client.get("/found?q=耳机", headers=headers)
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.text, "<main>拾回</main>")
                self.assertIn("default-src", response.headers["Content-Security-Policy"])
                self.assertEqual(response.headers["Cache-Control"], "no-cache")
                for path in ("/api/unknown", "/assets/missing", "/photos/missing", "/missing.js"):
                    with self.subTest(path=path):
                        self.assertEqual(client.get(path, headers=headers).status_code, 404)
                self.assertEqual(client.get("/found").status_code, 404)

    def test_empty_database_is_not_initialized_by_the_web_service(self):
        with TemporaryDirectory() as folder:
            settings = Settings(database_url=URL.create("sqlite", database=str(Path(folder) / "unprepared.sqlite3")),
                                media_dir=Path(folder) / "media")
            with TestClient(create_app(settings)) as client:
                self.assertEqual(client.get("/api/health").status_code, 503)
                self.assertEqual(client.get("/api/catalog").status_code, 503)
                self.assertEqual(inspect(client.app.state.engine).get_table_names(), [])
                prepare_database(settings)
                self.assertFalse(client.get("/api/health").json()["demo"])
                self.assertEqual(client.get("/api/items").json()["total"], 0)
                self.assertTrue(client.get("/api/catalog").json()["categories"])

    def test_old_blob_moves_to_disk_and_migration_can_be_repeated(self):
        with TemporaryDirectory() as folder, ExitStack() as cleanups:
            root = Path(folder)
            settings = Settings(database_url=URL.create("sqlite", database=str(root / "legacy.sqlite3")),
                                media_dir=root / "media")
            engine = connect(settings)
            cleanups.callback(engine.dispose)
            config = migration_config()
            image = BytesIO()
            Image.new("RGB", (800, 450), "navy").save(image, "JPEG")
            content = image.getvalue()
            with engine.begin() as connection:
                config.attributes["connection"] = connection
                command.upgrade(config, "c2e7c41a38b9")
                connection.exec_driver_sql("INSERT INTO categories (id, name) VALUES (1, '电子设备')")
                connection.exec_driver_sql("INSERT INTO locations (id, name) VALUES (1, '图书馆')")
                connection.exec_driver_sql(
                    "INSERT INTO users (id, username, name, password_hash, role, active) "
                    "VALUES (1, 'fixture', '测试同学', 'fixture', 'member', 1)"
                )
                connection.exec_driver_sql(
                    "INSERT INTO items (id, owner_id, category_id, location_id, kind, status, title, description, "
                    "occurred_at, created_at) VALUES (1, 1, 1, 1, 'found', 'open', '旧照片测试', '旧版合成测试记录', "
                    "CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)"
                )
                connection.execute(text("INSERT INTO media (item_id, content) VALUES (1, :content)"),
                                   {"content": content})
            migrate(engine, media_dir=settings.media_dir)
            with engine.connect() as connection:
                self.assertNotIn("content", {column["name"] for column in inspect(connection).get_columns("media")})
                row = connection.execute(text("SELECT path, thumbnail_path, size, sha256 FROM media")).one()
            self.assertEqual((row.size, row.sha256), (len(content), sha256(content).hexdigest()))
            self.assertEqual((settings.media_dir / row.path).read_bytes(), content)
            files = {entry: entry.stat().st_mtime_ns for entry in settings.media_dir.rglob("*.jpg")}
            self.assertEqual(len(files), 2)
            migrate(engine, media_dir=settings.media_dir)
            self.assertEqual(files, {entry: entry.stat().st_mtime_ns for entry in settings.media_dir.rglob("*.jpg")})
            with TestClient(create_app(settings)) as client:
                self.assertEqual(client.get("/api/items/1/photo").content, content)
                self.assertEqual(client.get("/api/items/1/photo?size=thumbnail").status_code, 200)
