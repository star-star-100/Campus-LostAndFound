"""Business rules; every state transition and its audit entry share a transaction."""
from .store import Problem, now


def field(data, name, limit, label):
    v = data.get(name)
    if not isinstance(v,str) or not 0 < len(v.strip()) <= limit:
        raise Problem(400,f"{label}须填写 1 至 {limit} 个字符")
    return v.strip()


def snapshot(db, user):
    with db.connection() as s:
        items = s.all("SELECT i.*,u.name AS publisher FROM campus_items i JOIN campus_users u ON u.id=i.author ORDER BY i.id DESC")
        sql = "SELECT c.*,u.name AS claimant,i.title FROM campus_claims c JOIN campus_users u ON u.id=c.owner JOIN campus_items i ON i.id=c.item"
        claims = s.all(sql+" ORDER BY c.id DESC") if user["role"]=="staff" else s.all(sql+" WHERE c.owner=? ORDER BY c.id DESC",(user["id"],))
        return {"items":items,"claims":claims,"user":user}


def publish(db, user, data):
    kind = data.get("kind")
    if kind not in ("found","lost"):
        raise Problem(400,"请选择寻物或招领")
    values = tuple(field(data,k,n,t) for k,n,t in [
        ("title",100,"物品名称"),("category",40,"分类"),("place",100,"地点"),("detail",1500,"说明")])
    with db.connection(True) as s:
        item = s.run("INSERT INTO campus_items(kind,title,category,place,detail,status,author,created) VALUES(?,?,?,?,?,?,?,?)",
                     (kind,*values,"open",user["id"],now())).lastrowid
        s.event(item,user["id"],"发布招领" if kind=="found" else "发布寻物")
        return {"id":item}


def change(db, user, item_id, op, data):
    actor = user["id"]
    with db.connection(True) as s:
        item = s.one("SELECT * FROM campus_items WHERE id=?",(item_id,),lock=True)
        if not item:
            raise Problem(404,"物品记录不存在")
        if op=="withdraw":
            if actor!=item["author"]: raise Problem(403,"只有发布者可撤回")
            if item["status"]!="open": raise Problem(409,"当前状态不可撤回")
            s.run("UPDATE campus_items SET status='withdrawn' WHERE id=?",(item_id,))
            s.run("UPDATE campus_claims SET status='closed',updated=? WHERE item=? AND status='pending'",(now(),item_id))
            label="撤回发布"
        elif op=="claim":
            if item["author"]==actor: raise Problem(403,"不能认领自己发布的物品")
            if item["kind"]!="found" or item["status"]!="open": raise Problem(409,"该物品当前不可认领")
            if s.one("SELECT id FROM campus_claims WHERE item=? AND owner=? AND status='pending'",(item_id,actor)):
                raise Problem(409,"已有待审核申请")
            proof=field(data,"proof",1200,"认领证明")
            s.run("INSERT INTO campus_claims(item,owner,proof,status,note,updated) VALUES(?,?,?,'pending','',?)",(item_id,actor,proof,now()))
            label="提交认领"
        else:
            claim=s.one("SELECT * FROM campus_claims WHERE id=? AND item=?",(data.get("claim_id"),item_id),lock=True)
            if not claim: raise Problem(404,"申请不存在")
            if op in ("approve","reject"):
                if user["role"]!="staff": raise Problem(403,"仅管理人员可审核")
                if claim["status"]!="pending" or item["status"]!="open": raise Problem(409,"申请状态已更新")
                if op=="approve":
                    s.run("UPDATE campus_items SET status='handover' WHERE id=?",(item_id,))
                    s.run("UPDATE campus_claims SET status='closed',updated=? WHERE item=? AND id<>? AND status='pending'",(now(),item_id,claim["id"]))
                    status,note,label="approved","","审核通过，等待交接"
                else:
                    status,note,label="rejected",field(data,"note",300,"驳回原因"),"驳回认领"
            elif op=="confirm":
                if claim["owner"]!=actor: raise Problem(403,"仅该申请的失主可确认归还")
                if claim["status"]!="approved" or item["status"]!="handover": raise Problem(409,"尚未进入待交接状态")
                s.run("UPDATE campus_items SET status='returned' WHERE id=?",(item_id,))
                status,note,label="completed","","失主已确认归还"
            elif op=="cancel":
                if actor!=claim["owner"]: raise Problem(403,"仅申请人可撤回")
                if claim["status"]!="pending": raise Problem(409,"当前申请不可撤回")
                status,note,label="cancelled","","撤回认领"
            else:
                raise Problem(404,"未知操作")
            s.run("UPDATE campus_claims SET status=?,note=?,updated=? WHERE id=?",(status,note,now(),claim["id"]))
        s.event(item_id,actor,label)
        return {"ok":True}
