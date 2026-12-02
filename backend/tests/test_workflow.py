import json
import os
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4
from unittest.mock import patch

from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import URL, insert, make_url, update
from sqlalchemy.orm import Session

from app.config import Settings
from app.main import create_app
from app.models import Claim, SystemSetting, User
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
        lost["title"] = "蓝牙耳机"
        lost["occurred_at"] = "2025-10-27T01:00:00Z"
        found = {**lost, "title": "无线耳机", "kind": "found", "occurred_at": "2025-10-29T01:00:00Z"}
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


if __name__ == "__main__":
    unittest.main()
