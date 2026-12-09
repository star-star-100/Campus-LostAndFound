from calendar import monthrange
from datetime import date, datetime, time, timedelta
from random import sample

from sqlalchemy import select

from .config import BACKEND_DIR
from .matching import normalized_title
from .media_store import MediaStore
from .models import Category, Item, Location, Media, Notification, User
from .services import refresh_matches
from .timestamps import now

DOCUMENT_ITEMS = (
    (1, "lost", "银色镶钻圆环手链", "随身物品", "第二食堂",
     "银白色细链手链，链节嵌有小水钻，中央是镶钻圆环造型。"),
    (2, "found", "白色真无线蓝牙耳机及充电盒", "电子设备", "博理楼C",
     "图中充电盒为圆角方形，白色偏浅蓝，表面哑光。正面有一排小指示灯和一条狭长开槽。"),
    (3, "found", "粉色单只真无线耳机", "电子设备", "第一食堂",
     "裸粉色单只入耳式耳机，圆润豆状，带短柄，外壳为哑光质感。在第一食堂二楼桌面拾到。"),
    (4, "lost", "黑色 iQOO 耳机充电盒", "电子设备", "劝学楼A",
     "黑色椭圆充电盒，正面有 iQOO 标志，盒盖和盒身之间有环形开合缝。曾在劝学楼A的 A101 附近寻找。"),
    (5, "found", "招商银行借记卡（校园卡）", "证件卡片", "南门",
     "蓝紫渐变卡面印有建筑和校园风景，左上为招商银行标志，卡上有金色芯片，右下为银联标识。"),
    (6, "lost", "校园卡（尾号 8543）", "证件卡片", "生活区操场",
     "寻物文字提到一张尾号 8543 的校园卡，同条消息也提到一只左手手套。原文没有提供卡片实物照片。"),
    (7, "lost", "灰色毛绒袖口手套（左手）", "随身物品", "生活区操场",
     "浅灰偏蓝的五指左手手套，腕口有白色毛绒翻边和一颗圆形亮片。"),
    (8, "found", "花朵装饰校园卡挂件／钥匙扣", "钥匙配件", "西门",
     "透明卡套外侧有蓝、黄、粉、红、绿色树脂花和白色圆珠，配银色链条、龙虾扣及钥匙，底部印有 summer。"),
    (9, "lost", "浅紫色“与宁相Yu”卡套", "证件卡片", "明理楼B",
     "浅紫色卡套有“与宁相Yu”字样，配同色挂绳，附宿舍钥匙及大豆油造型小挂件。卡片尾号 8326。图片为款式参考。"),
    (10, "lost", "浅灰蓝卡通图案卡套", "证件卡片", "第一食堂",
     "卡套浅灰偏蓝，正面有白色卡通小动物和圆点，附挂绳及钥匙串。原文提到可能遗失在第一食堂至二号楼途中。图片为款式参考。"),
    (11, "found", "米白色讲课翻页笔", "电子设备", "明理楼C",
     "笔形遥控器，米白偏浅粉的磨砂笔身，顶端黑色，侧面有星形标识和多个椭圆按钮。"),
    (12, "lost", "OPPO Pencil 2 触控笔", "电子设备", "雅艺楼",
     "深灰色细长触控笔，锥形笔尖。图中白色原厂盒印有 OPPO Pencil 2。原文提到在雅艺楼钢琴上遗失。"),
    (13, "found", "白色手柄保温杯", "随身物品", "风雨操场",
     "白色磨砂大容量杯，有弧形手柄、透明杯盖和不锈钢杯口圈，杯身印有兔子等卡通图案。"),
    (14, "lost", "黑色亮面手提包", "随身物品", "明理楼A",
     "黑色亮面半月包，包口有金色拉链和五金件，配黑色肩带。"),
    (15, "found", "白色长袖衬衫", "随身物品", "劝学楼A",
     "轻薄白色长袖衬衫，能看到衣领和纽扣。原文称在劝学楼A的 A111 倒数第三排书箱里发现，已放回原处。"),
    (16, "found", "快递盒装肌酸补剂", "运动用品", "第一食堂",
     "牛皮纸色快递盒，原文说明内装肌酸补剂，放在第一食堂二楼微波炉旁。"),
    (17, "lost", "棕色泰迪熊毛绒玩偶", "其他物品", "第一食堂",
     "浅棕色毛绒小熊，圆耳朵、黑色眼鼻，穿红色上衣，胸前有白色圆形图案。原文称可能在第一食堂二楼遗失。"),
)


def sample_dates(count, today):
    month_index = today.year * 12 + today.month - 7
    year, month = divmod(month_index, 12)
    month += 1
    first = date(year, month, min(today.day, monthrange(year, month)[1]))
    recent = min(count, 4)
    offsets = sample(range(0, 5), recent) + sample(range(5, (today - first).days + 1), count - recent)
    return [today - timedelta(days=offset) for offset in sample(offsets, count)]


def seed_document_items(db, settings):
    demo_owner = db.scalar(select(User.id).where(
        User.username == "student",
        select(Notification.id).where(Notification.user_id == User.id, Notification.event_key == "demo:welcome").exists(),
    ).with_for_update())
    if demo_owner is None:
        return
    found_owner = db.scalar(select(User.id).where(User.username == "lin"))
    if found_owner is None:
        return

    imported = set(db.scalars(select(Item.demo_key).where(Item.demo_key.is_not(None))))
    pending = [entry for entry in DOCUMENT_ITEMS if f"word-item-{entry[0]:02d}" not in imported]
    if not pending:
        return
    categories = {row.name: row for row in db.scalars(select(Category))}
    locations = {row.name: row for row in db.scalars(select(Location))}
    store = MediaStore(settings.media_dir)
    photo_dir = BACKEND_DIR / "demo_assets" / "word-items"
    for (number, kind, title, category, place, description), day in zip(pending, sample_dates(len(pending), date.today())):
        if category not in categories:
            categories[category] = Category(name=category)
            db.add(categories[category])
        if place not in locations:
            locations[place] = Location(name=place, active=place != "雅艺楼")
            db.add(locations[place])
        db.flush()
        item = Item(kind=kind, status="open", title=title, match_title=normalized_title(title),
                    description=description, owner_id=found_owner if kind == "found" else demo_owner,
                    category_id=categories[category].id, location_id=locations[place].id,
                    occurred_at=datetime.combine(day, time.min), occurred_date=day, created_at=now(),
                    demo_key=f"word-item-{number:02d}")
        db.add(item)
        refresh_matches(db, item)
        if number != 6:
            photo = (photo_dir / f"item-{number:02d}.jpg").read_bytes()
            db.add(Media(item_id=item.id, **store.save(photo, item_photo=True)))
