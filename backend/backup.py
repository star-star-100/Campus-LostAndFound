import argparse
import shutil
import sqlite3
import subprocess
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

from app.config import Settings


def snapshot_sqlite(database, target):
    source = Path(database).resolve(strict=True).as_uri() + "?mode=ro"
    with closing(sqlite3.connect(source, uri=True)) as current, closing(sqlite3.connect(target)) as snapshot:
        current.backup(snapshot)
        if snapshot.execute("PRAGMA quick_check").fetchone() != ("ok",):
            raise ValueError("SQLite 快照完整性检查失败")


def snapshot_mysql(url, folder, mysqldump, options_file):
    if options_file is None:
        raise ValueError("MySQL 备份需要指定包含凭据的 --mysql-options 文件")
    options_file = options_file.resolve(strict=True)
    with (folder / "database.sql").open("wb") as output:
        subprocess.run([
            mysqldump, f"--defaults-extra-file={options_file}", f"--host={url.host or '127.0.0.1'}",
            f"--port={url.port or 3306}", "--protocol=TCP", "--single-transaction", "--quick", "--hex-blob",
            "--set-gtid-purged=OFF", "--no-tablespaces", "--default-character-set=utf8mb4", "--routines",
            "--", url.database,
        ], stdout=output, check=True)


def backup(settings, destination, *, mysqldump="mysqldump", options_file=None):
    destination = destination.resolve()
    if destination.exists() or destination.is_relative_to(settings.media_dir.resolve()):
        raise ValueError("请选择媒体目录之外的新备份目录")
    destination.parent.mkdir(parents=True, exist_ok=True)
    database = settings.database_url
    with TemporaryDirectory(prefix=".campus-backup-", dir=destination.parent) as working:
        snapshot = Path(working) / "snapshot"
        snapshot.mkdir()
        if database.get_backend_name() == "sqlite":
            snapshot_sqlite(database.database, snapshot / "campus.sqlite3")
        else:
            snapshot_mysql(database, snapshot, mysqldump, options_file)
        if settings.media_dir.is_dir():
            shutil.copytree(settings.media_dir, snapshot / "media")
        snapshot.rename(destination)


def main():
    parser = argparse.ArgumentParser(description="备份校园失物招领数据库和媒体文件")
    parser.add_argument("destination", type=Path, help="待新建的备份目录")
    parser.add_argument("--mysqldump", default="mysqldump", help="mysqldump 可执行文件路径")
    parser.add_argument("--mysql-options", type=Path, help="含 [client] 登录凭据的 MySQL 配置文件")
    args = parser.parse_args()
    try:
        backup(Settings.load(), args.destination, mysqldump=args.mysqldump, options_file=args.mysql_options)
    except (OSError, ValueError, sqlite3.Error, subprocess.CalledProcessError) as error:
        if isinstance(error, subprocess.CalledProcessError):
            parser.error(f"mysqldump 退出码为 {error.returncode}")
        parser.error(str(error))
    print(f"备份已保存到 {args.destination.resolve()}")


if __name__ == "__main__":
    main()
