import asyncio
import hmac

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from .models import LoginSession, Notification, User
from .security import COOKIE, token_hash
from .timestamps import now

router = APIRouter()
POLL_SECONDS = 5


def snapshot(engine, digest):
    with Session(engine) as db:
        user_id = db.scalar(select(User.id).join(LoginSession, LoginSession.user_id == User.id).where(
            LoginSession.token_hash == digest, LoginSession.expires_at > now(), User.active.is_(True),
        ))
        if user_id is None:
            return None
        count, newest = db.execute(select(func.count(), func.max(Notification.id)).where(
            Notification.user_id == user_id, Notification.read.is_(False),
        )).one()
        return {"unread": count, "newest": newest or 0}


@router.websocket("/api/notifications/live")
async def live_notices(socket: WebSocket):
    settings = socket.app.state.settings
    scheme = "https" if socket.url.scheme == "wss" else "http"
    origin = socket.headers.get("origin", "")
    expected = f"{scheme}://{socket.url.netloc}"
    development = origin == "http://127.0.0.1:5173" and expected in ("http://127.0.0.1:5173", "http://127.0.0.1:8000")
    if ((origin != expected and not development) or
            (settings.desktop_key and not hmac.compare_digest(
                socket.headers.get("x-campus-desktop", "").encode(), settings.desktop_key.encode()))):
        await socket.close(code=1008)
        return
    token = socket.cookies.get(COOKIE)
    if not token or socket.app.state.schema_issue:
        await socket.close(code=1008)
        return
    digest = token_hash(token)
    engine = socket.app.state.engine
    current = await run_in_threadpool(snapshot, engine, digest)
    if current is None:
        await socket.close(code=1008)
        return
    await socket.accept()
    try:
        await socket.send_json(current)
        while True:
            try:
                incoming = await asyncio.wait_for(socket.receive(), timeout=POLL_SECONDS)
                if incoming["type"] != "websocket.disconnect":
                    await socket.close(code=1008)
                break
            except TimeoutError:
                next_value = await run_in_threadpool(snapshot, engine, digest)
                if next_value is None:
                    await socket.close(code=4401)
                    break
                if next_value != current:
                    await socket.send_json(next_value)
                    current = next_value
    except WebSocketDisconnect:
        return
