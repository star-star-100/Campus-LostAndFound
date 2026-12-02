"""Database access shared by both HTTP hosts. All demo identities are fictional."""
import hashlib
import hmac
import os
import secrets
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import unquote, urlsplit


class Problem(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def password_hash(password, salt):
    return hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 180000).hex()


class Database:
    def __init__(self, url=None, seed=None):
        self.url = url or os.getenv("CAMPUS_DATABASE_URL", "")
        self.mysql = self.url.startswith("mysql+pymysql://")
        self.seed = seed if seed is not None else os.getenv("CAMPUS_DEMO_SEED", "0" if self.url else "1") == "1"
        if self.mysql:
            self.path = None
        elif self.url.startswith("sqlite:///"):
            self.path = Path(self.url[len("sqlite:///"):]).resolve()
        elif not self.url:
            self.path = Path(os.getenv("LOCALAPPDATA") or Path.home()) / "CampusLostFound" / "demo-v1.sqlite3"
        else:
            raise ValueError("Use sqlite:///path or mysql+pymysql://user:password@host/database")

    @contextmanager
    def connection(self, write=False):
        if self.mysql:
            import pymysql
            u = urlsplit(self.url)
            conn = pymysql.connect(host=u.hostname, port=u.port or 3306,
                user=unquote(u.username or ""), password=unquote(u.password or ""),
                database=unquote(u.path.lstrip("/")), charset="utf8mb4",
                cursorclass=pymysql.cursors.DictCursor, connect_timeout=6)
        else:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            conn = sqlite3.connect(self.path, timeout=10)
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA foreign_keys=ON")
            conn.execute("BEGIN IMMEDIATE" if write else "BEGIN")
        try:
            yield Session(conn, self.mysql)
            conn.commit()
        except BaseException:
            conn.rollback()
            raise
        finally:
            conn.close()

    def initialize(self):
        auto = "INTEGER PRIMARY KEY AUTO_INCREMENT" if self.mysql else "INTEGER PRIMARY KEY"
        end = " ENGINE=InnoDB DEFAULT CHARSET=utf8mb4" if self.mysql else ""
        tables = {
            "campus_users": f"id {auto}, login VARCHAR(80) UNIQUE NOT NULL, name VARCHAR(80) NOT NULL, role VARCHAR(20) NOT NULL, salt VARCHAR(64) NOT NULL, digest VARCHAR(128) NOT NULL",
            "campus_items": f"id {auto}, kind VARCHAR(10) NOT NULL, title VARCHAR(100) NOT NULL, category VARCHAR(40) NOT NULL, place VARCHAR(100) NOT NULL, detail TEXT NOT NULL, status VARCHAR(20) NOT NULL, author INTEGER NOT NULL, created VARCHAR(40) NOT NULL, FOREIGN KEY(author) REFERENCES campus_users(id)",
            "campus_claims": f"id {auto}, item INTEGER NOT NULL, owner INTEGER NOT NULL, proof TEXT NOT NULL, status VARCHAR(20) NOT NULL, note VARCHAR(300) NOT NULL, updated VARCHAR(40) NOT NULL, FOREIGN KEY(item) REFERENCES campus_items(id), FOREIGN KEY(owner) REFERENCES campus_users(id)",
            "campus_events": f"id {auto}, item INTEGER NOT NULL, actor INTEGER NOT NULL, action VARCHAR(80) NOT NULL, created VARCHAR(40) NOT NULL, FOREIGN KEY(item) REFERENCES campus_items(id), FOREIGN KEY(actor) REFERENCES campus_users(id)",
        }
        with self.connection(True) as s:
            for name, fields in tables.items():
                s.run(f"CREATE TABLE IF NOT EXISTS {name} ({fields}){end}")
        if self.seed:
            with self.connection(True) as s:
                if not s.one("SELECT id FROM campus_users LIMIT 1"):
                    seed_demo(s)


class Session:
    def __init__(self, conn, mysql):
        self.conn, self.mysql = conn, mysql

    def run(self, sql, args=()):
        cur = self.conn.cursor()
        cur.execute(sql.replace("?", "%s") if self.mysql else sql, args)
        return cur

    def one(self, sql, args=(), lock=False):
        row = self.run(sql + (" FOR UPDATE" if self.mysql and lock else ""), args).fetchone()
        return dict(row) if row else None

    def all(self, sql, args=()):
        return [dict(row) for row in self.run(sql, args).fetchall()]

    def event(self, item, actor, label):
        self.run("INSERT INTO campus_events(item,actor,action,created) VALUES(?,?,?,?)", (item,actor,label,now()))


def add_user(s, login, name, role, password):
    salt = secrets.token_hex(16)
    return s.run("INSERT INTO campus_users(login,name,role,salt,digest) VALUES(?,?,?,?,?)",
                 (login,name,role,salt,password_hash(password,salt))).lastrowid


def seed_demo(s):
    finder = add_user(s,"finder","林禾","student","CampusDemo1!")
    owner = add_user(s,"owner","陈予","student","CampusDemo1!")
    staff = add_user(s,"staff","周老师","staff","CampusDemo1!")
    fixtures = [
        ("found","蓝色折叠雨伞","生活用品","图书馆东门","雨伞已交到校园服务台，请描述伞柄上的标记。",finder),
        ("found","银色钥匙串","钥匙证件","体育馆前台","拾到一串钥匙。请在认领时描述钥匙数量及挂件。",staff),
        ("lost","米白色帆布袋","箱包配饰","第二教学楼","袋内装有教材，最后一次使用是在自习室。",owner),
        ("found","黑色无线耳机盒","数码设备","学生食堂","已交服务台，领取时请说明型号与外观特征。",finder),
        ("lost","蓝封面实验笔记","文具书籍","理科楼","封面写有课程简称，内页有实验记录。",owner),
        ("found","绿色运动水杯","生活用品","田径场看台","透明杯身配绿色杯盖。",staff),
    ]
    for kind,title,category,place,detail,author in fixtures:
        item = s.run("INSERT INTO campus_items(kind,title,category,place,detail,status,author,created) VALUES(?,?,?,?,?,?,?,?)",
                     (kind,title,category,place,detail,"open",author,now())).lastrowid
        s.event(item,author,"发布招领" if kind=="found" else "发布寻物")


def authenticate(db, login, password):
    with db.connection() as s:
        u = s.one("SELECT * FROM campus_users WHERE login=?", (login,))
        if not u or not hmac.compare_digest(u["digest"],password_hash(password,u["salt"])):
            raise Problem(401,"账号或密码不正确")
        return {k:u[k] for k in ("id","name","role")}
