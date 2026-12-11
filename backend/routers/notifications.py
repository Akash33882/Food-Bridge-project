import asyncio

from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect
from sqlalchemy import func, select, update
from starlette.concurrency import run_in_threadpool

from ..config import origin_for_host
from ..database import SessionLocal, now
from ..models import Notification
from ..security.auth import Current, DB, fail, session_user
from ..services.common import notification_json

router = APIRouter(tags=["Notifications"])

def snapshot(db, user_id, offset=0):
    query = select(Notification).where(Notification.user_id == user_id)
    rows = db.scalars(query.order_by(Notification.id.desc()).offset(offset).limit(40))
    unread = db.scalar(select(func.count(Notification.id)).where(Notification.user_id == user_id, Notification.read_at.is_(None)))
    return {"items": [notification_json(row) for row in rows], "unread": unread}

@router.get("/notifications")
def notifications(db: DB, user: Current, offset: int = Query(0, ge=0)):
    return snapshot(db, user.id, offset)

@router.post("/notifications/read")
def read_all(db: DB, user: Current):
    db.execute(update(Notification).where(Notification.user_id == user.id, Notification.read_at.is_(None)).values(read_at=now()))
    return {"ok": True}

@router.post("/notifications/{notice_id}/read")
def read_one(notice_id: int, db: DB, user: Current):
    row = db.get(Notification, notice_id)
    if not row or row.user_id != user.id:
        fail(404, "Notification was not found.")
    row.read_at = now()
    return {"ok": True}

def current_snapshot(token):
    with SessionLocal() as db:
        user = session_user(db, token)
        return snapshot(db, user.id) if user else None

@router.websocket("/notifications/live")
async def live(socket: WebSocket):
    origin = origin_for_host(socket.headers.get("host", ""))
    if origin is None or socket.headers.get("origin") != origin:
        await socket.close(code=1008)
        return
    token = socket.cookies.get("fb_access")
    initial = await run_in_threadpool(current_snapshot, token)
    if initial is None:
        await socket.close(code=1008)
        return
    await socket.accept()
    try:
        previous = None
        while True:
            data = await run_in_threadpool(current_snapshot, token)
            if data is None:
                await socket.close(code=1008)
                return
            if data != previous:
                await socket.send_json(data)
                previous = data
            try:
                await asyncio.wait_for(socket.receive_text(), timeout=4)
            except TimeoutError:
                pass
    except WebSocketDisconnect:
        pass
