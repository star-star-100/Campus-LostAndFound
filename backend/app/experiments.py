from datetime import timedelta
from typing import Literal
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Request
from pydantic import Field
from sqlalchemy import URL, func, select, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from .account_activity import audit
from .config import Settings
from .database import connect, database_revision, migrate
from .lifecycle import mark_due
from .matching import normalized_title
from .models import Category, Claim, ClaimEvent, Item, Location, Match, Notification, SystemSetting, User
from .schemas import Payload
from .security import Admin, Db
from .services import apply_claim_action, create_claim, refresh_matches
from .timestamps import now

router = APIRouter(prefix="/api/admin/db/experiments", tags=["database experiments"])
Experiment = Literal["match", "claim", "retention"]
SAMPLE_AGE = 65


class ExperimentOptions(Payload):
    same_category: bool = True
    retention_days: int = Field(default=60, ge=1, le=3650)


def verify_sandbox(engine, application):
    identity = text("SELECT @@server_uuid, DATABASE()")
    with engine.connect() as connection:
        sandbox = connection.execute(identity).one()
        if application.dialect.name == "mysql":
            with application.connect() as current:
                if sandbox == current.execute(identity).one():
                    raise HTTPException(503, "实验库与业务库相同，请配置独立的 MySQL 实验库")
        current, expected = database_revision(engine)
        if current != expected:
            raise HTTPException(503, "MySQL 实验库需要先运行当前版本的数据库迁移")
        marker = connection.scalar(select(SystemSetting.value).where(SystemSetting.key == "lab.sandbox"))
        if marker != 1:
            raise HTTPException(503, "请在独立的 MySQL 实验库设置 lab.sandbox")


def table(title, columns, rows):
    return {"title": title, "columns": columns, "rows": [list(row) for row in rows]}


class Samples:
    def __init__(self, db):
        self.db = db
        self.time = now().replace(microsecond=0)
        suffix = uuid4().hex[:20]
        categories = ["电子设备", "随身物品"]
        self.categories = [Category(name=f"{name} {suffix}") for name in categories]
        self.location = Location(name=f"图书馆 {suffix}")
        self.loser = self.account("loser", "小林", "member", suffix)
        self.finder = self.account("finder", "小周", "member", suffix)
        self.staff = self.account("staff", "值班员", "staff", suffix)
        self.db.add_all([*self.categories, self.location, self.loser, self.finder, self.staff])
        self.db.flush()

    @staticmethod
    def account(code, name, role, suffix):
        return User(username=f"lab_{code}_{suffix}", name=name, role=role,
                    password_hash="00" * 16 + ":" + "00" * 32)

    def item(self, owner, title, kind="found", category=0, age=0):
        created = self.time - timedelta(days=age)
        item = Item(owner_id=owner.id, title=title, match_title=normalized_title(title), kind=kind, status="open",
                    description="数据库实验样例", category_id=self.categories[category].id,
                    location_id=self.location.id, occurred_at=created, created_at=created)
        self.db.add(item)
        refresh_matches(self.db, item)
        return item

    def notices(self):
        ids = (self.loser.id, self.finder.id, self.staff.id)
        return self.db.execute(select(User.name, Notification.title, Notification.body)
                               .join(User, User.id == Notification.user_id)
                               .where(User.id.in_(ids)).order_by(Notification.id)).all()


def match_experiment(db, samples, options):
    counts = []

    def snapshot(step):
        db.flush()
        matches = db.scalar(select(func.count()).select_from(Match))
        counts.append((step, matches, len(samples.notices())))

    snapshot("开始")
    lost = samples.item(samples.loser, "蓝牙耳机", kind="lost")
    snapshot("小林发布寻物")
    category = 0 if options.same_category else 1
    found = samples.item(samples.finder, "无线耳机", category=category)
    snapshot("小周发布招领")
    refresh_matches(db, found)
    snapshot("重复计算一次")
    score = db.scalar(select(Match.score).where(Match.lost_id == lost.id, Match.found_id == found.id))
    return [
        table("输入样例", ["发布者", "物品", "分类", "地点"], [
            ("小林", lost.title, "电子设备", "图书馆"),
            ("小周", found.title, "电子设备" if options.same_category else "随身物品", "图书馆"),
        ]),
        table("匹配与通知的变化", ["操作", "匹配组", "通知数"], counts),
        table("匹配结果", ["寻物", "招领", "匹配分数"], [(lost.title, found.title, score)] if score is not None else []),
    ]


def claim_experiment(db, samples, options):
    item = samples.item(samples.finder, "蓝色保温杯")
    claim = create_claim(db, item, samples.loser, "杯盖内侧有蓝色标记")
    changes = []

    def snapshot(step):
        db.flush()
        state = db.execute(select(Claim.status, Item.status).join(Item, Item.id == Claim.item_id)
                           .where(Claim.id == claim.id)).one()
        changes.append((step, *state))

    snapshot("小林提交认领")
    for action, actor, note, label in (
        ("approve", samples.staff, "已核对标记", "值班员通过"),
        ("handover", samples.staff, "已在图书馆交还", "值班员登记交还"),
        ("complete", samples.loser, "", "小林确认收回"),
    ):
        apply_claim_action(db, claim.id, actor, action, note)
        snapshot(label)
    history = db.execute(select(User.name, ClaimEvent.status, ClaimEvent.note).join(User, User.id == ClaimEvent.actor_id)
                         .where(ClaimEvent.claim_id == claim.id).order_by(ClaimEvent.id)).all()
    return [
        table("蓝色保温杯的处理过程", ["操作", "认领状态", "物品状态"], changes),
        table("交接记录", ["操作人", "认领状态", "处理说明"], history),
    ]


def retention_experiment(db, samples, options):
    book = samples.item(samples.finder, "旧笔记本", age=SAMPLE_AGE)
    bag = samples.item(samples.finder, "旧帆布袋", age=SAMPLE_AGE)
    create_claim(db, bag, samples.loser, "袋口内侧有一枚蓝色标记")
    first = mark_due(db, options.retention_days)
    db.flush()
    second = mark_due(db, options.retention_days)
    states = dict(db.execute(select(Item.id, Item.disposition).where(Item.id.in_((book.id, bag.id)))).all())
    return [
        table("按保管期限筛选", ["物品", "已保管天数", "有进行中的认领", "最终处置状态"], [
            (book.title, SAMPLE_AGE, "无", states[book.id]),
            (bag.title, SAMPLE_AGE, "有", states[bag.id]),
        ]),
        table("重复执行检查", ["操作", "新增待处置数"], [
            (f"首次按 {options.retention_days} 天规则筛选", first),
            ("重复运行", second),
        ]),
    ]


@router.post("/{experiment}")
def run_experiment(experiment: Experiment, payload: ExperimentOptions, db: Db, admin: Admin, request: Request):
    application = request.app.state.settings
    lab_url = application.lab_database_url
    engine = connect(Settings(database_url=lab_url or URL.create("sqlite")))
    try:
        if lab_url is None:
            migrate(engine)
        else:
            verify_sandbox(engine, db.bind)
        with Session(engine) as lab:
            if lab.scalar(select(User.id).limit(1)) is not None:
                raise HTTPException(503, "MySQL 实验库应为空业务库，请检查配置")
            samples = Samples(lab)
            runner = {"match": match_experiment, "claim": claim_experiment, "retention": retention_experiment}[experiment]
            tables = runner(lab, samples, payload)
            notices = samples.notices()
            if notices:
                tables.append(table("实际生成的通知", ["接收人", "通知", "内容"], notices))
            lab.rollback()
    except SQLAlchemyError:
        raise HTTPException(503, "实验库运行失败，请检查实验库版本与权限") from None
    finally:
        engine.dispose()
    audit(db, request, "database_experiment", actor=admin, detail=f"{experiment} {engine.dialect.name}")
    db.commit()
    return {"engine": engine.dialect.name, "tables": tables}
