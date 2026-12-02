import re
import secrets
import time
from threading import Lock

from . import service
from .store import Problem, authenticate


class Api:
    def __init__(self, database):
        self.db = database
        self.sessions = {}
        self.lock = Lock()
        database.initialize()

    def handle(self, method, path, token, body):
        if method == "GET" and path == "/api/health":
            with self.db.connection() as s:
                s.one("SELECT 1 AS ok")
            return {"status":"ok","database":"mysql" if self.db.mysql else "sqlite","demo":self.db.seed}
        if path=="/api/login" and method=="POST":
            login=service.field(body,"login",80,"账号")
            password=service.field(body,"password",200,"密码")
            user=authenticate(self.db,login,password)
            token=secrets.token_urlsafe(32)
            with self.lock:
                self.sessions={k:v for k,v in self.sessions.items() if v[0]>time.monotonic()}
                self.sessions[token]=(time.monotonic()+8*3600,user)
            return {"token":token,"user":user}
        with self.lock:
            expiry,user=self.sessions.get(token,(0,None))
            if expiry<=time.monotonic():
                self.sessions.pop(token,None)
                raise Problem(401,"请重新登录")
            if path=="/api/logout" and method=="POST":
                self.sessions.pop(token,None)
                return {"ok":True}
        if path=="/api/dashboard" and method=="GET": return service.snapshot(self.db,user)
        if path=="/api/items" and method=="POST": return service.publish(self.db,user,body)
        match=re.fullmatch(r"/api/items/([1-9][0-9]{0,9})/(claim|withdraw|approve|reject|confirm|cancel)",path)
        if match and method=="POST":
            if match[2] not in ("claim","withdraw") and type(body.get("claim_id")) is not int:
                raise Problem(400,"缺少有效的申请编号")
            return service.change(self.db,user,int(match[1]),match[2],body)
        raise Problem(404,"接口不存在")
