from datetime import timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .config import Settings
from .database import connect, migrate
from .demo_items import seed_document_items
from .models import Category, Claim, Item, Location, User
from .matching import normalized_title
from .schemas import Registration
from .security import hash_password
from .services import notify, record_claim, refresh_matches
from .timestamps import now

CATEGORIES = ("电子设备", "随身物品", "证件卡片", "钥匙配件", "运动用品", "书籍文具", "其他物品")
LOCATIONS = ("图书馆", "博理楼B", "第一食堂", "体育馆", "宿舍区", "风雨操场", "东门")
SAMPLES = (
    ("found", "白色无线耳机", 0, 0, 0, "图书馆二楼自习区的窗边座位发现一副白色无线耳机，充电盒和耳机都在。请描述保护套或设备名称以便核对。"),
    ("lost", "深灰色折叠伞", 1, 1, 1, "下课后可能把伞落在博理楼B。伞柄系着一根细挂绳。"),
    ("found", "校园卡及挂绳", 2, 2, 2, "在第一食堂取餐区拾到一个皮质卡套，内有校园卡，已经交到前台保管。"),
    ("lost", "带绿色钥匙扣的钥匙", 3, 4, 3, "在宿舍区和东门之间遗失，银色钥匙配浅绿色钥匙扣。"),
    ("found", "浅青色保温杯", 4, 3, 4, "在体育馆观众席捡到浅青色水杯，杯身有少量使用痕迹。"),
    ("found", "深灰色双肩包", 1, 5, 5, "风雨操场入口处发现一个灰色帆布背包。请说明背包侧袋里的物品。"),
    ("lost", "白色无线耳机", 0, 0, 0, "可能落在图书馆自习区的桌上。充电盒里有一对耳机，盒身底部有小划痕。"),
    ("found", "蓝色笔记本", 5, 1, None, "博理楼B三层教室发现一本蓝色硬壳笔记本，已交至值班室。"),
    ("lost", "黑框近视眼镜", 1, 6, None, "离开东门等候区后发现眼镜盒遗失，希望拾到的同学联系服务台。"),
    ("found", "帆布文件袋", 5, 2, None, "一楼窗口旁拿到一只浅色文件袋，里面有两份课程资料。"),
    ("lost", "透明水瓶", 4, 3, None, "操场活动结束后忘在看台。瓶盖是蓝色的，瓶身有一条刻度。"),
    ("found", "校园运动队袖标", 4, 3, None, "昨晚训练结束后交至体育馆服务台，工作人员已核对失主身份。"),
)


def seed(engine, settings: Settings, *, demo=False):
    with Session(engine) as db:
        if engine.dialect.name == "sqlite":
            db.connection().exec_driver_sql("BEGIN IMMEDIATE")
        if not db.scalar(select(func.count()).select_from(Category)):
            db.add_all(Category(name=name) for name in CATEGORIES)
        if not db.scalar(select(func.count()).select_from(Location)):
            db.add_all(Location(name=name) for name in LOCATIONS)
        first_user = not db.scalar(select(func.count()).select_from(User))
        if first_user and demo and settings.demo:
            seed_demo(db)
        elif first_user and settings.admin_username and settings.admin_password:
            account = Registration(username=settings.admin_username, password=settings.admin_password, name="系统管理员")
            db.add(User(username=account.username, name=account.name, password_hash=hash_password(account.password), role="admin"))
        if demo and settings.demo:
            seed_document_items(db, settings)
        db.commit()


def prepare_database(settings: Settings, *, demo=False):
    engine = connect(settings)
    try:
        migrate(engine, media_dir=settings.media_dir)
        seed(engine, settings, demo=demo)
    finally:
        engine.dispose()


def seed_demo(db):
    demo, publisher, staff, admin = [
        User(username=username, name=name, password_hash=hash_password(password), role=role)
        for username, name, password, role in (
            ("student", "陈同学", "Campus123!", "member"),
            ("lin", "林同学", "Campus123!", "member"),
            ("staff", "校务服务台", "Campus123!", "staff"),
            ("admin", "系统管理员", "Campus123!", "admin"),
        )
    ]
    db.add_all((demo, publisher, staff, admin))
    db.flush()
    categories = {row.name: row.id for row in db.scalars(select(Category))}
    locations = {row.name: row.id for row in db.scalars(select(Location))}
    current = now().replace(microsecond=0)
    items = []
    for index, (kind, title, category, location, photo, description) in enumerate(SAMPLES):
        item = Item(
            kind=kind, title=title, match_title=normalized_title(title), category_id=categories[CATEGORIES[category]],
            location_id=locations[LOCATIONS[location]], owner_id=(demo if index in (1, 6, 8) else publisher).id,
            occurred_at=current - timedelta(hours=6 + 12 * index),
            created_at=current - timedelta(hours=1 + 8 * index), sample_photo=photo,
            status="returned" if index == 11 else "open", description=description,
        )
        db.add(item)
        items.append(item)
        if item.status == "open":
            refresh_matches(db, item)
    db.flush()
    pending = Claim(item_id=items[2].id, applicant_id=demo.id, status="pending",
                    description="卡套是浅棕色边角，挂绳内侧有一枚小星星标记。", created_at=current)
    completed = Claim(item_id=items[-1].id, applicant_id=demo.id, status="completed",
                      description="运动队袖标借用登记上有我的签名。", created_at=current - timedelta(days=1))
    db.add_all((pending, completed))
    db.flush()
    record_claim(db, pending, demo, "pending")
    record_claim(db, completed, demo, "pending")
    record_claim(db, completed, staff, "approved")
    record_claim(db, completed, staff, "handed_over", "在体育馆服务台交还")
    record_claim(db, completed, demo, "completed")
    notify(db, demo.id, "demo:welcome", "欢迎使用失物招领", "这里可以查看认领结果与相似物品提醒。")
    if db.bind.dialect.name == "sqlite":
        notify(db, staff.id, f"review:{pending.id}", "有新的认领申请", f"「{items[2].title}」等待审核。", items[2].id, pending.id)
