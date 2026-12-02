import os
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from app.api import Api
from app.store import Database, Problem, add_user


class DemoTest(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.db=Database("sqlite:///"+str(Path(self.temp.name)/"test.db"),seed=True)
        self.api=Api(self.db)
        self.tokens={k:self.api.handle("POST","/api/login","",{"login":k,"password":"CampusDemo1!"})["token"] for k in ("owner","staff","finder")}

    def call(self, who, path, data=None):
        return self.api.handle("GET" if data is None else "POST","/api/"+path,self.tokens[who],data or {})

    def test_handover(self):
        i=self.call("finder","items",dict(kind="found",title="测试钥匙",category="其他",place="东门",detail="已交服务台"))["id"]
        p=f"items/{i}/"
        self.call("owner",p+"claim",{"proof":"测试暗记"})
        claim=self.call("staff","dashboard")["claims"][0]
        self.assertEqual([],self.call("finder","dashboard")["claims"])
        for who,action in [("owner","approve"),("owner","confirm")]:
            with self.assertRaises(Problem): self.call(who,p+action,{"claim_id":claim["id"]})
        self.call("staff",p+"approve",{"claim_id":claim["id"]})
        for who in ("staff","finder"):
            with self.assertRaises(Problem): self.call(who,p+"confirm",{"claim_id":claim["id"]})
        self.call("owner",p+"confirm",{"claim_id":claim["id"]})
        again=Api(self.db)
        token=again.handle("POST","/api/login","",{"login":"owner","password":"CampusDemo1!"})["token"]
        result=again.handle("GET","/api/dashboard",token,{})
        self.assertEqual("returned",result["items"][0]["status"])
        self.assertEqual(7,len(result["items"]))

    def test_concurrent_approval(self):
        p="items/2/"
        for who in ("owner","finder"): self.call(who,p+"claim",{"proof":"测试特征"})
        ids=[c["id"] for c in self.call("staff","dashboard")["claims"]]
        def approve(cid):
            try:
                self.call("staff",p+"approve",{"claim_id":cid})
                return True
            except Problem: return False
        with ThreadPoolExecutor(2) as pool:
            self.assertEqual(1,sum(pool.map(approve,ids)))
        self.assertEqual({"approved","closed"},{c["status"] for c in self.call("staff","dashboard")["claims"]})

    def test_reject_cancel_withdraw(self):
        p="items/2/"
        for action in ("reject","cancel"):
            self.call("owner",p+"claim",{"proof":"模拟证明"})
            c=self.call("owner","dashboard")["claims"][0]
            self.call("staff" if action=="reject" else "owner",p+action,{"claim_id":c["id"],"note":"请核对挂件"})
        self.call("owner",p+"claim",{"proof":"再次申请"})
        self.call("staff",p+"withdraw",{})
        self.assertEqual("closed",self.call("owner","dashboard")["claims"][0]["status"])
        with self.assertRaises(Problem): self.call("owner",p+"claim",{"proof":"不可认领"})
