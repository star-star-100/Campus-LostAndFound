import json
import os
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import URL, make_url

from app.config import Settings
from app.main import create_app

DEMO_PASSWORD = "Campus123!"


def image_file():
    buffer = BytesIO()
    Image.new("RGB", (18, 12), "green").save(buffer, "PNG")
    return {"photo": ("sample.png", buffer.getvalue(), "image/png")}


class CampusWorkflow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        directory = cls.enterClassContext(TemporaryDirectory())
        mysql = os.environ.get("CAMPUS_TEST_MYSQL_URL")
        database = make_url(mysql) if mysql else URL.create("sqlite", database=str(Path(directory) / "test.sqlite3"))
        cls.app = create_app(Settings(database_url=database, demo=True))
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
        item = self.publish(owner, fields, image_file())
        self.assertEqual(self.guest.get(item["photo"]).headers["content-type"], "image/jpeg")
        route = f"/api/items/{item['id']}"
        fields["title"] += "有姓名贴"
        body = {"data": json.dumps(fields)}
        self.assertEqual(other.patch(route, data=body).status_code, 403)
        self.assertEqual(owner.patch(route, data=body).json()["title"], fields["title"])
        self.assertEqual(owner.delete(route).status_code, 204)
        self.assertEqual(self.guest.get(route).status_code, 404)
        self.assertEqual(self.guest.get(item["photo"]).status_code, 404)
        self.assertEqual(owner.get(route).json()["status"], "withdrawn")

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

    def test_cross_origin_mutation(self):
        response = self.guest.post("/api/auth/login", headers={"Origin": "https://foreign.invalid"},
                                   json={"username": "student", "password": DEMO_PASSWORD})
        self.assertEqual(response.status_code, 403)


if __name__ == "__main__":
    unittest.main()
