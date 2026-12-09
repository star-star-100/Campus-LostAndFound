import json
import os
import unittest
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4
from unittest.mock import patch

from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect
from PIL import Image
from sqlalchemy import URL, func, insert, make_url, select, text, update
from sqlalchemy.orm import Session

from app.config import BACKEND_DIR, Settings
from app.demo_items import DOCUMENT_ITEMS, sample_dates
from app.lifecycle import mark_due
from app.main import create_app
from app.models import Claim, ClaimEvent, Item, Notification, SystemSetting, User
from app.security import COOKIE
from app.seed import prepare_database
from app.services import MAX_UPLOAD, notify
from app.timestamps import now

DEMO_PASSWORD = "Campus123!"


def image_file(size=(18, 12)):
    buffer = BytesIO()
    Image.new("RGB", size, "green").save(buffer, "PNG")
    return {"photo": ("sample.png", buffer.getvalue(), "image/png")}


class CampusWorkflow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        directory = cls.enterClassContext(TemporaryDirectory())
        mysql = os.environ.get("CAMPUS_TEST_MYSQL_URL")
        database = make_url(mysql) if mysql else URL.create("sqlite", database=str(Path(directory) / "test.sqlite3"))
        settings = Settings(database_url=database, demo=True, media_dir=Path(directory) / "media")
        prepare_database(settings, demo=True)
        cls.app = create_app(settings)
        cls.guest = cls.enterClassContext(TestClient(cls.app, raise_server_exceptions=True))

    def login(self, username):
        client = TestClient(self.app)
        self.addCleanup(client.close)
        reply = client.post("/api/auth/login", json={"username": username, "password": DEMO_PASSWORD})
        self.assertEqual(reply.status_code, 200, reply.text)
        return client

    def register(self):
        client = TestClient(self.app)
        self.addCleanup(client.close)
        username = "tester_" + uuid4().hex[:10]
        reply = client.post("/api/auth/register", json={"username": username, "password": DEMO_PASSWORD, "name": "测试同学"})
        self.assertEqual(reply.status_code, 201, reply.text)
        return client, reply.json()

    def item_fields(self, kind="found"):
        catalog = self.guest.get("/api/catalog").json()
        return {"kind": kind, "title": f"绿色随身笔袋 {uuid4().hex[:8]}",
                "description": "图书馆入口找到一只绿色拉链笔袋",
                "category_id": catalog["categories"][1]["id"], "location_id": catalog["locations"][0]["id"],
                "occurred_at": datetime.now(UTC).isoformat()}

    def publish(self, client, fields, files=None):
        reply = client.post("/api/items", data={"data": json.dumps(fields)}, files=files)
        self.assertEqual(reply.status_code, 201, reply.text)
        return reply.json()

    def claim(self, client, item_id, files=None):
        return client.post("/api/claims", data={"data": json.dumps(
            {"item_id": item_id, "description": "笔袋内侧有蓝色小标记，遗失当天有使用记录。"},
        )}, files=files)

    def test_seeded_board_search_and_matches(self):
        self.assertEqual(self.guest.get("/api/health").json()["status"], "ok")
        self.assertGreaterEqual(self.guest.get("/api/items?page_size=1").json()["total"], 12)
        search = self.guest.get("/api/items", params={"q": "白色无线耳机", "kind": "found"}).json()
        self.assertEqual(search["results"][0]["title"], "白色无线耳机")
        student = self.login("student")
        self.assertTrue(any(row["score"] >= 70 for row in student.get("/api/matches").json()))
        self.assertEqual(student.get("/api/admin/claims").status_code, 403)

    def test_board_keyword_matches_location_name(self):
        result = self.guest.get("/api/items", params={"q": "明理楼C", "kind": "found"}).json()
        item = next(row for row in result["results"] if row["title"] == "米白色讲课翻页笔")
        self.assertNotIn("明理楼C", item["description"])
        self.assertEqual(item["location"]["name"], "明理楼C")

    def test_document_examples_keep_their_dates_photos_and_location_links(self):
        def examples():
            with Session(self.app.state.engine) as db:
                rows = db.execute(select(Item.demo_key, Item.id, Item.occurred_date).where(Item.demo_key.is_not(None)))
                return {key: (item_id, day) for key, item_id, day in rows}

        imported = examples()
        self.assertEqual(len(imported), 17)
        self.assertEqual(len({day for _, day in imported.values()}), 17)
        days = sample_dates(17, date(2026, 8, 31))
        self.assertEqual(len(set(days)), 17)
        self.assertTrue(all(date(2026, 2, 28) <= day <= date(2026, 8, 31) for day in days))

        for number, kind, title, category, place, _ in DOCUMENT_ITEMS:
            with self.subTest(number=number):
                item_id, day = imported[f"word-item-{number:02d}"]
                item = self.guest.get(f"/api/items/{item_id}").json()
                self.assertEqual((item["kind"], item["title"], item["category"]["name"], item["location"]["name"]),
                                 (kind, title, category, place))
                self.assertTrue(item["document_example"])
                self.assertEqual(item["occurred_date"], day.isoformat())
                self.assertIsNone(item["occurred_at"])
                if number == 6:
                    self.assertIsNone(item["photo"])
                    self.assertIsNone(item["thumbnail"])
                else:
                    expected = BACKEND_DIR / "demo_assets" / "word-items" / f"item-{number:02d}.jpg"
                    self.assertEqual(self.guest.get(item["photo"]).content, expected.read_bytes())
                    self.assertEqual(self.guest.get(item["thumbnail"]).headers["content-type"], "image/jpeg")

        catalog = self.guest.get("/api/catalog").json()
        locations = {row["name"]: row["id"] for row in catalog["locations"]}
        self.assertTrue({"第二食堂", "西门", "南门", "北门", "博理楼A", "博理楼B", "博理楼C", "博理楼D",
                         "劝学楼A", "劝学楼B", "劝学楼C", "明理楼A", "明理楼B", "明理楼C", "风雨操场", "生活区操场"}
                        <= locations.keys())
        self.assertTrue({"综合教学楼", "学生活动中心", "雅艺楼"}.isdisjoint(locations))
        page = self.guest.get("/api/items", params={"location": locations["第二食堂"]}).json()
        self.assertIn(imported["word-item-01"][0], {row["id"] for row in page["results"]})
        prepare_database(self.app.state.settings, demo=True)
        self.assertEqual(examples(), imported)

    def test_publication_edit_withdrawal_and_file_visibility(self):
        owner, _ = self.register()
        other = self.login("student")
        fields = self.item_fields("lost")
        invalid = owner.post("/api/items", data={"data": json.dumps(fields)},
                             files={"photo": ("wrong.jpg", b"not an image", "image/jpeg")})
        self.assertEqual(invalid.status_code, 422)
        oversized = owner.post("/api/items", data={"data": json.dumps(fields)}, files={
            "photo": ("large.png", b"x" * (MAX_UPLOAD + 1), "image/png"),
        })
        self.assertEqual(oversized.status_code, 413)
        item = self.publish(owner, fields, image_file((800, 600)))
        full = self.guest.get(item["photo"])
        thumb = self.guest.get(item["thumbnail"])
        self.assertEqual(full.headers["content-type"], "image/jpeg")
        with Image.open(BytesIO(full.content)) as original, Image.open(BytesIO(thumb.content)) as thumbnail:
            self.assertEqual((original.size, thumbnail.size), ((800, 600), (400, 300)))
        route = f"/api/items/{item['id']}"
        fields["title"] += "有姓名贴"
        body = {"data": json.dumps(fields)}
        self.assertEqual(other.patch(route, data=body).status_code, 403)
        self.assertEqual(owner.patch(route, data=body).json()["title"], fields["title"])
        self.assertEqual(owner.delete(route).status_code, 204)
        self.assertEqual(self.guest.get(route).status_code, 404)
        self.assertEqual(self.guest.get(item["photo"]).status_code, 404)
        self.assertEqual(self.guest.get(item["thumbnail"]).status_code, 404)
        self.assertEqual(owner.get(route).json()["status"], "withdrawn")

    def test_occurrence_date_without_time(self):
        owner, _ = self.register()
        fields = self.item_fields("lost")
        fields.pop("occurred_at")
        fields["occurred_date"] = "2025-11-26"
        item = self.publish(owner, fields)
        self.assertEqual(item["occurred_date"], "2025-11-26")
        self.assertIsNone(item["occurred_at"])
        route = f"/api/items/{item['id']}"
        self.assertEqual(self.guest.get(route).json()["occurred_date"], "2025-11-26")
        listed = self.guest.get("/api/items", params={"q": fields["title"], "since": "2025-11-26T00:00:00-05:00"})
        self.assertEqual(listed.json()["total"], 1)
        excluded = self.guest.get("/api/items", params={"q": fields["title"], "since": "2025-11-27T00:00:00+08:00"})
        self.assertEqual(excluded.json()["total"], 0)

        fields["occurred_at"] = "2025-11-26T14:30:00+08:00"
        both = owner.patch(route, data={"data": json.dumps(fields)})
        self.assertEqual(both.status_code, 422)
        fields.pop("occurred_date")
        edited = owner.patch(route, data={"data": json.dumps(fields)})
        self.assertEqual(edited.status_code, 200, edited.text)
        self.assertIsNone(edited.json()["occurred_date"])
        self.assertEqual(datetime.fromisoformat(edited.json()["occurred_at"]), datetime(2025, 11, 26, 6, 30, tzinfo=UTC))
        fields["occurred_at"] = "2025-11-26T06:30:00Z"
        self.assertEqual(owner.patch(route, data={"data": json.dumps(fields)}).json()["occurred_at"],
                         edited.json()["occurred_at"])
        fields["occurred_at"] = "2025-11-26T06:30:00"
        self.assertEqual(owner.patch(route, data={"data": json.dumps(fields)}).status_code, 422)
        fields.pop("occurred_at")
        fields["occurred_date"] = "2025-11-25"
        edited = owner.patch(route, data={"data": json.dumps(fields)})
        self.assertEqual(edited.json()["occurred_date"], "2025-11-25")
        self.assertIsNone(edited.json()["occurred_at"])

    def test_parallel_approvals_and_handover(self):
        owner = self.login("lin")
        student = self.login("student")
        other, _ = self.register()
        staff = self.login("staff")
        admin = self.login("admin")
        item = self.publish(owner, self.item_fields())
        self.assertEqual(self.claim(owner, item["id"]).status_code, 409)
        one = self.claim(student, item["id"], image_file())
        two = self.claim(other, item["id"], image_file())
        self.assertEqual((one.status_code, two.status_code), (201, 201))
        self.assertEqual(self.claim(student, item["id"]).status_code, 409)
        one, two = one.json(), two.json()
        self.assertEqual(other.get(one["photo"]).status_code, 404)
        self.assertEqual(self.guest.get(one["photo"]).status_code, 401)
        self.assertEqual(staff.get(one["photo"]).status_code, 200)

        def approve(actor, claim):
            return actor.post(f"/api/claims/{claim['id']}/approve", json={"note": "已核对特征"})

        with ThreadPoolExecutor(max_workers=2) as pool:
            first = pool.submit(approve, staff, one)
            second = pool.submit(approve, admin, two)
            results = [first.result(), second.result()]
        self.assertEqual(sorted(reply.status_code for reply in results), [200, 409])
        approved, rejected = (one, two) if results[0].status_code == 200 else (two, one)
        claim_url = f"/api/claims/{approved['id']}"
        self.assertEqual(staff.get(f"/api/claims/{rejected['id']}").json()["status"], "rejected")
        item_url = f"/api/items/{item['id']}"
        winner = student if approved == one else other
        competitor = other if approved == one else student
        self.assertEqual(self.guest.get(item_url).json()["status"], "handover")
        self.assertEqual(winner.post(claim_url + "/complete").status_code, 409)
        self.assertEqual(winner.post(claim_url + "/handover", json={}).status_code, 403)
        for unauthorized in (staff, admin, owner, competitor):
            self.assertEqual(unauthorized.post(claim_url + "/complete").status_code, 403)

        handover = staff.post(claim_url + "/handover", json={"note": "图书馆服务台交还"})
        self.assertEqual(handover.status_code, 200, handover.text)
        self.assertEqual(handover.json()["status"], "handed_over")
        self.assertEqual(staff.post(claim_url + "/handover", json={}).status_code, 409)
        self.assertEqual(staff.post(claim_url + "/complete").status_code, 403)
        self.assertEqual(self.guest.get(item_url).json()["status"], "handover")
        waiting = staff.get("/api/admin/claims", params={"status": "handed_over"}).json()
        self.assertTrue(any(row["id"] == approved["id"] for row in waiting))
        waiting_notices = [row for row in winner.get("/api/notifications").json()["results"]
                           if row["claim_id"] == approved["id"] and "待确认收回" in row["title"]]
        self.assertEqual(len(waiting_notices), 1)

        second_client = TestClient(self.app)
        self.addCleanup(second_client.close)
        second_client.cookies.update(winner.cookies)
        with ThreadPoolExecutor(max_workers=2) as pool:
            first = pool.submit(winner.post, claim_url + "/complete")
            second = pool.submit(second_client.post, claim_url + "/complete")
            result = [first.result(), second.result()]
        self.assertEqual(sorted(reply.status_code for reply in result), [200, 409])
        self.assertEqual(self.guest.get(item_url).json()["status"], "returned")
        review = staff.get(claim_url).json()
        self.assertEqual([event["status"] for event in review["history"]],
                         ["pending", "approved", "handed_over", "completed"])
        self.assertEqual(review["history"][-2]["actor"], staff.get("/api/auth/me").json()["name"])
        self.assertEqual(review["history"][-1]["actor"], winner.get("/api/auth/me").json()["name"])
        notice = next(row for row in winner.get("/api/notifications").json()["results"]
                      if row["claim_id"] == approved["id"] and "已完成" in row["title"])
        self.assertEqual(winner.patch(f"/api/notifications/{notice['id']}/read").status_code, 204)

    def test_cancel_and_admin_disable(self):
        member, account = self.register()
        staff = self.login("staff")
        admin = self.login("admin")
        owner = self.login("lin")
        item = self.publish(owner, self.item_fields())
        claim = self.claim(member, item["id"]).json()
        url = f"/api/claims/{claim['id']}/cancel"
        self.assertEqual(staff.post(url).status_code, 404)
        self.assertEqual(member.post(url).json()["status"], "cancelled")
        status_url = f"/api/admin/users/{account['id']}"
        self.assertEqual(staff.patch(status_url, json={"active": False}).status_code, 403)
        self.assertEqual(admin.patch(status_url, json={"active": False}).status_code, 200)
        self.assertIsNone(member.get("/api/auth/me").json())
        self.assertEqual(staff.get("/api/admin/audit").status_code, 403)
        audit = admin.get("/api/admin/audit", params={"limit": 1}).json()["results"][0]
        self.assertEqual((audit["action"], audit["target_id"]), ("user_disabled", account["id"]))
        self.assertEqual(audit["actor"], admin.get("/api/auth/me").json()["name"])
        self.assertEqual(datetime.fromisoformat(audit["created_at"]).utcoffset(), timedelta(0))

    def test_login_window_and_sliding_session(self):
        _, account = self.register()
        username = account["username"]
        admin = self.login("admin")
        login = "/api/auth/login"
        start = now().replace(microsecond=0)
        client = TestClient(self.app)
        self.addCleanup(client.close)
        with self.subTest("throttle expires and active session renews"):
            with patch("app.account_activity.now", return_value=start), patch("app.security.now", return_value=start):
                failed = {"username": username, "password": "incorrect!"}
                with ThreadPoolExecutor(max_workers=3) as pool:
                    failures = list(pool.map(lambda _: client.post(login, json=failed), range(7)))
                self.assertEqual(sorted(response.status_code for response in failures), [401] * 5 + [429] * 2)
                blocked = client.post(login, json={"username": username, "password": DEMO_PASSWORD})
                self.assertEqual(blocked.status_code, 429)
                self.assertGreater(int(blocked.headers["retry-after"]), 0)
            start += timedelta(minutes=11)
            with patch("app.account_activity.now", return_value=start), patch("app.security.now", return_value=start):
                response = client.post(login, json={"username": username, "password": DEMO_PASSWORD})
                self.assertEqual(response.status_code, 200, response.text)
            token = client.cookies.get(COOKIE)
            with patch("app.security.now", return_value=start + timedelta(days=6, hours=12)):
                renewed = client.get("/api/auth/me")
                self.assertEqual(renewed.json()["id"], account["id"])
                self.assertIn("Max-Age=604800", renewed.headers["set-cookie"])
                self.assertEqual(client.cookies.get(COOKIE), token)
            with patch("app.security.now", return_value=start + timedelta(days=8)):
                self.assertEqual(client.get("/api/auth/me").json()["id"], account["id"])
        actions = [row["action"] for row in admin.get("/api/admin/audit").json()["results"]
                   if row["target_id"] == account["id"]]
        self.assertEqual(actions.count("login_failed"), 5)
        self.assertIn("login_succeeded", actions)

    def test_matching_alias_and_database_threshold(self):
        lost_owner, _ = self.register()
        found_owner, _ = self.register()
        lost = self.item_fields("lost")
        lost["title"] = "Ａ蓝牙耳机"
        lost["occurred_at"] = "2025-10-27T01:00:00Z"
        found = {**lost, "title": "A无线耳机", "kind": "found", "occurred_at": "2025-10-29T01:00:00Z"}
        self.publish(lost_owner, lost)
        item = self.publish(found_owner, found)
        matched = lost_owner.get("/api/matches").json()
        self.assertEqual([row["score"] for row in matched if row["found"]["id"] == item["id"]], [98])
        engine = self.app.state.engine
        threshold = SystemSetting.key == "match.threshold"
        with engine.begin() as connection:
            connection.execute(update(SystemSetting).where(threshold).values(value=99))
        try:
            edited = found_owner.patch(f"/api/items/{item['id']}", data={"data": json.dumps(found)})
            self.assertEqual(edited.status_code, 200, edited.text)
            self.assertFalse(any(row["found"]["id"] == item["id"] for row in lost_owner.get("/api/matches").json()))
        finally:
            with engine.begin() as connection:
                connection.execute(update(SystemSetting).where(threshold).values(value=70))

    def test_notification_pages_and_bulk_read(self):
        member, account = self.register()
        other, other_account = self.register()
        with Session(self.app.state.engine) as db:
            for index in range(105):
                notify(db, account["id"], f"match:test:{index}", "匹配提醒", "测试通知")
            notify(db, account["id"], "claim:test", "认领进度", "测试通知")
            notify(db, other_account["id"], "system:test", "系统通知", "另一账号的通知")
            db.commit()
        query = {"kind": "match", "page_size": 100}
        first = member.get("/api/notifications", params=query).json()
        second = member.get("/api/notifications", params={**query, "page": 2}).json()
        self.assertEqual((first["total"], len(first["results"]), len(second["results"]), first["unread"]),
                         (105, 100, 5, 106))
        self.assertGreater(first["results"][-1]["id"], second["results"][0]["id"])
        self.assertEqual(member.get("/api/notifications?kind=claim").json()["total"], 1)
        self.assertEqual(member.patch("/api/notifications/read-all").status_code, 204)
        self.assertEqual(member.get("/api/notifications").json()["unread"], 0)
        self.assertEqual(other.get("/api/notifications?kind=system").json()["unread"], 1)
        self.assertEqual(member.get("/api/notifications?page_size=101").status_code, 422)

    def test_administration_pages_have_no_fixed_200_row_cap(self):
        owner, _ = self.register()
        _, applicant = self.register()
        admin = self.login("admin")
        item = self.publish(owner, self.item_fields())
        prefix = "page_" + uuid4().hex[:8]
        with Session(self.app.state.engine) as db:
            db.execute(insert(User), [
                {"username": f"{prefix}_{index}", "name": "测试用户", "password_hash": "fixture"}
                for index in range(201)
            ])
            db.execute(insert(Claim), [
                {"item_id": item["id"], "applicant_id": applicant["id"], "description": "测试认领记录",
                 "status": "cancelled", "created_at": now()} for _ in range(201)
            ])
            db.commit()
        for route, relevant in (("users", lambda row: row["username"].startswith(prefix)),
                                ("claims", lambda row: row["item_id"] == item["id"])):
            params = {"limit": 100}
            records = []
            while True:
                reply = admin.get(f"/api/admin/{route}", params=params)
                self.assertEqual(reply.status_code, 200, reply.text)
                page = reply.json()
                records.extend(row["id"] for row in page["results"] if relevant(row))
                cursor = page["next_cursor"]
                if cursor is None:
                    break
                self.assertNotEqual(params.get("before"), cursor)
                params["before"] = cursor
            self.assertEqual(len(set(records)), 201)
            self.assertEqual(records, sorted(set(records), reverse=True))

    def test_cross_origin_mutation(self):
        response = self.guest.post("/api/auth/login", headers={"Origin": "https://foreign.invalid"},
                                   json={"username": "student", "password": DEMO_PASSWORD})
        self.assertEqual(response.status_code, 403)

    def test_reporting_metrics_and_roles(self):
        member, account = self.register()
        owner = self.login("lin")
        staff = self.login("staff")
        admin = self.login("admin")
        endpoint = f"/api/admin/reports/users/{account['id']}"
        self.assertEqual(self.guest.get(endpoint).status_code, 401)
        self.assertEqual(member.get(endpoint).status_code, 403)
        self.assertEqual(staff.get(endpoint).status_code, 403)
        self.assertEqual(admin.get("/api/admin/reports/users/0").status_code, 422)
        self.assertEqual(admin.get("/api/admin/reports/users/2147483647").status_code, 404)
        empty = admin.get(endpoint)
        self.assertEqual(empty.status_code, 200, empty.text)
        self.assertEqual(empty.json(), {"lost_count": 0, "found_count": 0, "claim_count": 0, "completed_count": 0,
                                        "days_since_first_post": None, "recent_claims": []})

        active = self.publish(member, self.item_fields("lost"))
        withdrawn = self.publish(member, self.item_fields("found"))
        location = active["location"]["name"]
        self.assertEqual(member.delete(f"/api/items/{withdrawn['id']}").status_code, 204)
        item = self.publish(owner, self.item_fields())
        claim = self.claim(member, item["id"]).json()
        claim_url = f"/api/claims/{claim['id']}"
        self.assertEqual(staff.post(claim_url + "/approve", json={}).status_code, 200)
        self.assertEqual(staff.post(claim_url + "/handover", json={}).status_code, 200)
        self.assertEqual(member.post(claim_url + "/complete").status_code, 200)
        with self.app.state.engine.begin() as connection:
            connection.execute(update(Item).where(Item.id == active["id"]).values(created_at=datetime(2025, 11, 28, 23)))
        with patch("app.reports.now", return_value=datetime(2025, 12, 2)):
            response = admin.get(endpoint)
        self.assertEqual(response.status_code, 200, response.text)
        report = response.json()
        self.assertEqual((report["lost_count"], report["found_count"], report["claim_count"], report["completed_count"]),
                         (1, 0, 1, 1))
        self.assertEqual(report["days_since_first_post"], 4)
        row, = report["recent_claims"]
        self.assertEqual((row["claim_id"], row["location"], row["status"], row["last_actor"]),
                         (claim["id"], location, "completed", account["name"]))
        self.assertEqual(datetime.fromisoformat(row["last_event_at"]).utcoffset(), timedelta(0))

        dashboard = staff.get("/api/admin/dashboard")
        self.assertEqual(dashboard.status_code, 200, dashboard.text)
        dashboard = dashboard.json()
        self.assertEqual(self.guest.get("/api/admin/dashboard").status_code, 401)
        self.assertGreaterEqual(next(row["count"] for row in dashboard["locations"] if row["name"] == location), 2)
        self.assertEqual(sum(row["count"] for row in dashboard["locations"]),
                         sum(row["count"] for row in dashboard["categories"]))
        counts = dashboard["claims"]
        approved = sum(counts.get(state, 0) for state in ("approved", "handed_over", "completed"))
        self.assertAlmostEqual(dashboard["approval_rate"], approved * 100 / (approved + counts.get("rejected", 0)), places=2)
        if self.app.state.engine.dialect.name == "mysql":
            with self.app.state.engine.connect() as connection:
                values = connection.execute(text(
                    "SELECT DaysPassed('2025-12-05', '2025-12-02'), DaysPassed(NULL, '2025-12-02'), "
                    "GetUserFoundItemCount(:user_id), GetUserLostItemCount(:user_id), GetClaimApprovalRate()"
                ), {"user_id": account["id"]}).one()
            self.assertEqual(values[:4], (0, None, 0, 1))
            self.assertEqual(float(values[4]), dashboard["approval_rate"])

    def test_optional_review_protects_images_and_enables_favorites(self):
        owner, _ = self.register()
        member, _ = self.register()
        staff = self.login("staff")
        settings = self.app.state.settings
        self.app.state.settings = replace(settings, require_review=True)
        try:
            item = self.publish(owner, self.item_fields(), image_file())
            item_id = item["id"]
            route = f"/api/items/{item_id}"
            review = f"/api/admin/items/{item_id}/approve"
            self.assertEqual(item["review_state"], "pending")
            self.assertEqual(self.guest.get(route).status_code, 404)
            self.assertEqual(self.guest.get(item["thumbnail"]).status_code, 404)
            self.assertEqual(member.put(route + "/favorite").status_code, 404)
            self.assertEqual(self.claim(member, item_id).status_code, 404)
            self.assertEqual(member.post(review, json={}).status_code, 403)
            self.assertIn(item_id, [row["id"] for row in staff.get("/api/admin/items?stage=review").json()["results"]])
            self.assertEqual(staff.post(review, json={}).status_code, 200)
            self.assertEqual(staff.post(review, json={}).status_code, 409)
            self.assertEqual(self.guest.get(item["thumbnail"]).status_code, 200)
            self.assertEqual(member.put(route + "/favorite").status_code, 204)
            self.assertEqual(member.put(route + "/favorite").status_code, 204)
            self.assertEqual(member.get("/api/items?favorites=true").json()["total"], 1)
            self.assertEqual(member.delete(route + "/favorite").status_code, 204)
            self.assertEqual(member.get("/api/items?favorites=true").json()["total"], 0)
        finally:
            self.app.state.settings = settings

    def test_retention_marks_once_and_protects_existing_claims(self):
        owner, _ = self.register()
        applicant, _ = self.register()
        staff = self.login("staff")
        first = self.publish(owner, self.item_fields())
        kept = self.publish(owner, self.item_fields())
        self.assertEqual(self.claim(applicant, kept["id"]).status_code, 201)
        engine = self.app.state.engine
        with engine.begin() as connection:
            connection.execute(update(Item).where(Item.id.in_((first["id"], kept["id"])))
                               .values(created_at=now() - timedelta(days=62)))
        with Session(engine) as db:
            if engine.dialect.name == "sqlite":
                db.connection().exec_driver_sql("BEGIN IMMEDIATE")
            self.assertEqual(mark_due(db, 60), 1)
            db.commit()
            self.assertEqual(mark_due(db, 60), 0)
            db.commit()
        admin_route = f"/api/admin/items/{first['id']}"
        self.assertEqual(self.guest.get(f"/api/items/{first['id']}").status_code, 404)
        self.assertEqual(self.guest.get(f"/api/items/{kept['id']}").status_code, 200)
        self.assertEqual(staff.post(admin_route + "/donate", json={}).status_code, 422)
        result = staff.post(admin_route + "/donate", json={"note": "已记录交接及接收单位"})
        self.assertEqual(result.json()["disposition"], "donated")
        self.assertEqual([row["action"] for row in staff.get(admin_route + "/history").json()], ["marked_due", "donate"])

    def test_database_lab_roles_and_validated_queries(self):
        admin = self.login("admin")
        staff = self.login("staff")
        member, user = self.register()
        self.assertEqual(staff.get("/api/admin/db/triggers").status_code, 403)
        self.assertEqual(len(admin.get("/api/admin/db/triggers").json()["results"]), 6)
        self.assertEqual(len(admin.get("/api/admin/db/functions").json()["results"]), 4)
        self.assertEqual(len(admin.get("/api/admin/db/procedures").json()["results"]), 7)
        self.assertEqual(admin.post("/api/admin/db/procedures/BulkNotifyUsers/execute", json={}).status_code, 422)
        report = admin.post("/api/admin/db/procedures/GetUserActivityReport/execute", json={"user_id": user["id"]})
        self.assertEqual(report.json()["results"][0]["claim_count"], 0)
        for name in ("join", "nested", "aggregate"):
            self.assertEqual(admin.get(f"/api/admin/queries/{name}?limit=1").status_code, 200)
        self.assertEqual(admin.get("/api/admin/queries/invalid").status_code, 422)
        department = admin.post("/api/admin/vocabulary/departments", json={"name": "教研组 " + uuid4().hex[:8]})
        self.assertEqual(department.status_code, 201)
        entry = department.json()
        self.assertEqual(admin.patch(f"/api/admin/users/{user['id']}/affiliation", json={
            "role": "member", "identity": "teacher", "department_id": entry["id"],
        }).status_code, 200)
        profile = member.get("/api/auth/me").json()
        self.assertEqual((profile["identity"], profile["department_id"]), ("teacher", entry["id"]))

    def test_database_experiments_run_steps_without_changing_business_records(self):
        admin = self.login("admin")
        staff = self.login("staff")
        base = "/api/admin/db/experiments/"
        self.assertEqual(staff.post(base + "match", json={}).status_code, 403)
        self.assertEqual(admin.post(base + "retention", json={"retention_days": 0}).status_code, 422)

        def counts():
            with Session(self.app.state.engine) as db:
                return tuple(db.scalar(select(func.count()).select_from(model))
                             for model in (User, Item, Claim, Notification))

        def experiment(name, options):
            reply = admin.post(base + name, json=options)
            self.assertEqual(reply.status_code, 200, reply.text)
            return reply.json()["engine"], [table["rows"] for table in reply.json()["tables"]]

        before = counts()
        engine, match = experiment("match", {"same_category": True})
        self.assertEqual(engine, "sqlite")
        self.assertEqual([row[1:] for row in match[1]], [[0, 0], [0, 0], [1, 2], [1, 2]])
        self.assertEqual(match[2][0][2], 100)
        self.assertEqual({row[0] for row in match[3]}, {"小林", "小周"})
        _, mismatch = experiment("match", {"same_category": False})
        self.assertEqual(mismatch[1][-1][1:], [0, 0])
        self.assertEqual(mismatch[2], [])

        _, claim = experiment("claim", {})
        self.assertEqual([row[1:] for row in claim[0]],
                         [["pending", "open"], ["approved", "handover"], ["handed_over", "handover"],
                          ["completed", "returned"]])
        self.assertEqual(claim[1][-1][:2], ["小林", "completed"])
        _, due = experiment("retention", {"retention_days": 60})
        self.assertEqual([row[-1] for row in due[0]], ["pending_disposal", "active"])
        self.assertEqual([row[1] for row in due[1]], [1, 0])
        _, not_due = experiment("retention", {"retention_days": 90})
        self.assertEqual([row[1] for row in not_due[1]], [0, 0])
        self.assertEqual(counts(), before)

    @unittest.skipUnless(os.environ.get("CAMPUS_TEST_MYSQL_LAB_URL"), "separate MySQL lab fixture not configured")
    def test_database_experiment_can_run_mysql_triggers_and_roll_back(self):
        lab = make_url(os.environ["CAMPUS_TEST_MYSQL_LAB_URL"])
        admin = self.login("admin")
        settings = self.app.state.settings
        try:
            if settings.database_url.get_backend_name() == "mysql":
                self.app.state.settings = replace(settings, lab_database_url=settings.database_url)
                rejected = admin.post("/api/admin/db/experiments/match", json={})
                self.assertEqual(rejected.status_code, 503)
                self.assertIn("实验库与业务库相同", rejected.json()["detail"])
            self.app.state.settings = replace(settings, lab_database_url=lab)
            for name in ("match", "claim", "retention", "match"):
                reply = admin.post(f"/api/admin/db/experiments/{name}", json={})
                self.assertEqual(reply.status_code, 200, reply.text)
                self.assertEqual(reply.json()["engine"], "mysql")
                if name == "match":
                    self.assertEqual(reply.json()["tables"][1]["rows"][-1][1:], [1, 2])
        finally:
            self.app.state.settings = settings

    def test_live_notices_isolate_accounts_and_deduplicate_broadcast(self):
        member, _ = self.register()
        staff = self.login("staff")
        admin = self.login("admin")
        path = "/api/notifications/live"
        with self.assertRaises(WebSocketDisconnect), self.guest.websocket_connect(
                path, headers={"Origin": "http://testserver"}):
            pass
        with self.assertRaises(WebSocketDisconnect), member.websocket_connect(
                path, headers={"Origin": "https://unrelated.invalid"}):
            pass
        params = {"scope": "member", "key": str(uuid4()), "title": "双端通知测试", "body": "此消息只发给普通用户"}
        previous = staff.get("/api/notifications").json()["unread"]
        with patch("app.live.POLL_SECONDS", 0.05), member.websocket_connect(
                path, headers={"Origin": "http://testserver"}) as connection:
            self.assertEqual(connection.receive_json()["unread"], 0)
            first = admin.post("/api/admin/broadcast", json=params)
            self.assertEqual(first.status_code, 200, first.text)
            self.assertGreater(first.json()["delivered"], 0)
            self.assertEqual(connection.receive_json()["unread"], 1)
            self.assertEqual(admin.post("/api/admin/broadcast", json=params).json(), first.json())
            self.assertEqual(admin.post("/api/admin/broadcast", json={**params, "scope": "staff"}).status_code, 409)
        self.assertEqual(staff.get("/api/notifications").json()["unread"], previous)
        self.assertEqual(member.get("/api/notifications?kind=system").json()["total"], 1)

    def test_failed_claim_transaction_keeps_history_and_notifications_consistent(self):
        owner, _ = self.register()
        member, _ = self.register()
        staff = self.login("staff")
        item = self.publish(owner, self.item_fields())
        claim = self.claim(member, item["id"]).json()
        path = f"/api/claims/{claim['id']}/approve"
        engine = self.app.state.engine
        if engine.dialect.name == "mysql":
            with Session(engine) as db:
                result = db.execute(text("CALL UpdateClaimStatus(:claim, :actor, 'approve', '回滚测试')"),
                                    {"claim": claim["id"], "actor": staff.get("/api/auth/me").json()["id"]})
                self.assertEqual(result.scalar_one(), "approved")
                db.rollback()
        else:
            with patch("app.services.notify_claim", side_effect=RuntimeError("fixture rollback")), self.assertRaises(RuntimeError):
                staff.post(path, json={})
        self.assertEqual(staff.get(f"/api/claims/{claim['id']}").json()["status"], "pending")
        self.assertEqual(self.guest.get(f"/api/items/{item['id']}").json()["status"], "open")
        with Session(engine) as db:
            self.assertEqual(db.scalar(select(func.count()).select_from(ClaimEvent).where(ClaimEvent.claim_id == claim["id"])), 1)
            self.assertIsNone(db.scalar(select(Notification.id).where(Notification.event_key == f"claim:{claim['id']}:approved")))


if __name__ == "__main__":
    unittest.main()
