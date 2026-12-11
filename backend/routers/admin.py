import csv
import io
import secrets
from typing import Literal

from fastapi import APIRouter, Query
from fastapi.responses import FileResponse, Response
from sqlalchemy import func, select, text

from ..config import DATA, WEIGHTS
from ..database import now
from ..models import Audit, Complaint, Review, SafetyReport, Setting, User
from ..schemas import AccountStatus, PlatformSettings, Resolution
from ..security.auth import Current, DB, audit, fail, require, revoke_all
from ..services.analytics import impact
from ..services.backups import backup
from ..services.common import get, notify, serialize, settings, time_fields
from ..services.recovery_mail import mail_settings

router = APIRouter(tags=["Administration and reporting"])
Period = Literal["all", "day", "week", "month", "year"]

@router.get("/public")
def public(db: DB):
    config = settings(db)
    snapshot = impact(db)
    fields = ("demo", "completed", "kilograms", "estimated_meals", "participating_ngos")
    return {**{key: snapshot[key] for key in fields}, "categories": config["categories"],
            "announcement": config["announcement"], "recovery_email_available": mail_settings() is not None}

@router.get("/analytics")
def metrics(db: DB, user: Current, period: Period = "all"):
    return impact(db, user, period)

@router.get("/reports/impact.csv")
def report(db: DB, user: Current, period: Period = "all"):
    data = impact(db, user, period)
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(("Metric", "Value"))
    for key, value in data.items():
        if not isinstance(value, dict):
            writer.writerow((key, value))
    return Response(output.getvalue(), media_type="text/csv",
                    headers={"Content-Disposition": 'attachment; filename="food-bridge-impact.csv"'})

@router.get("/admin/users")
def users(db: DB, user: Current, q: str = Query("", max_length=100), offset: int = Query(0, ge=0)):
    require(user, "admin")
    query = select(User)
    if q:
        query = query.where(User.name.icontains(q, autoescape=True) | User.email.icontains(q, autoescape=True))
    return [{**serialize(row, "id", "name", "email", "role", "active", "deleted"), **time_fields(row, "created_at")}
            for row in db.scalars(query.order_by(User.id.desc()).offset(offset).limit(50))]

@router.put("/admin/users/{user_id}")
def account_status(user_id: int, data: AccountStatus, db: DB, user: Current):
    require(user, "admin")
    target = get(db, User, user_id, "Account")
    if target.role == "admin" or target.deleted:
        fail(409, "Use the local operator to manage administrator accounts. Deleted accounts cannot be restored.")
    target.active = data.active
    if not target.active:
        revoke_all(db, target.id)
    audit(db, user, "account_status", target.id, active=data.active)
    return {"ok": True}

@router.get("/admin/safety")
def safety(db: DB, user: Current, offset: int = Query(0, ge=0)):
    require(user, "admin")
    return [{**serialize(row, "id", "donation_id", "reason", "status", "resolution"), **time_fields(row, "created_at")}
            for row in db.scalars(select(SafetyReport).order_by(SafetyReport.id.desc()).offset(offset).limit(50))]

@router.put("/admin/cases/{kind}/{record_id}")
def update_case(kind: Literal["safety", "complaint"], record_id: int, data: Resolution, db: DB, user: Current):
    require(user, "admin")
    row = get(db, SafetyReport if kind == "safety" else Complaint, record_id, "Case")
    if data.status in {"Resolved", "Dismissed"} and not data.resolution:
        fail(422, "Write a resolution before closing the case.")
    row.status, row.resolution = data.status, data.resolution
    if isinstance(row, Complaint) and row.review_id and data.hide_review:
        get(db, Review, row.review_id, "Review").hidden = True
    audit(db, user, f"{kind}_reviewed", row.id, status=row.status)
    recipient = row.reporter_id if kind == "safety" else row.author_id
    notify(db, {recipient}, "CASE_UPDATE", f"Your report is now {row.status.lower()}.", row.donation_id, essential=True)
    return {"ok": True}

@router.get("/admin/audit")
def audits(db: DB, user: Current, suspicious: bool = False, offset: int = Query(0, ge=0)):
    require(user, "admin")
    query = select(Audit)
    if suspicious:
        query = query.where(Audit.action.in_(("login_failed", "refresh_reuse", "pickup_code_failed")))
    return [{**serialize(row, "id", "actor_id", "action", "subject", "details"), **time_fields(row, "created_at")}
            for row in db.scalars(query.order_by(Audit.id.desc()).offset(offset).limit(100))]

@router.get("/admin/settings")
def get_settings(db: DB, user: Current):
    require(user, "admin")
    return settings(db)

@router.put("/admin/settings")
def update_settings(data: PlatformSettings, db: DB, user: Current):
    require(user, "admin")
    if set(data.matching_weights) != set(WEIGHTS) or min(data.matching_weights.values()) < 0 or sum(data.matching_weights.values()) != 100:
        fail(422, "Provide six nonnegative matching weights that total 100.")
    if len({name.casefold() for name in data.categories}) != len(data.categories):
        fail(422, "Food categories must be unique.")
    previous = settings(db)["announcement"]
    for key, value in data.model_dump().items():
        db.get(Setting, key).value = value
    if data.announcement and data.announcement != previous:
        notify(db, db.scalars(select(User.id)), "ANNOUNCEMENT", data.announcement)
    audit(db, user, "platform_settings_updated", "settings")
    return {"ok": True}

@router.get("/health")
def health(db: DB):
    db.execute(text("SELECT 1"))
    return {"status": "ok"}

@router.get("/admin/health")
def admin_health(db: DB, user: Current):
    require(user, "admin")
    counts = dict(db.execute(select(User.role, func.count(User.id)).where(User.deleted.is_(False))
                             .group_by(User.role)).all())
    return {**health(db), "users": counts, "sqlite_check": db.execute(text("PRAGMA quick_check")).scalar_one(),
            "schema_version": db.execute(text("PRAGMA user_version")).scalar_one()}

@router.get("/admin/backups")
def backups(db: DB, user: Current):
    require(user, "admin")
    return sorted((p.name for p in (DATA / "backups").glob("foodbridge-*.db")), reverse=True)

@router.post("/admin/backups", status_code=201)
def save_backup(db: DB, user: Current):
    require(user, "admin")
    name = f"foodbridge-{now():%Y%m%d-%H%M%S}-{secrets.token_hex(3)}.db"
    backup(name)
    audit(db, user, "database_backup", name)
    return {"name": name}

@router.get("/admin/backups/{name}")
def download_backup(name: str, db: DB, user: Current):
    require(user, "admin")
    from pathlib import Path
    path = DATA / "backups" / name
    if Path(name).name != name or not name.startswith("foodbridge-") or path.suffix != ".db" or not path.is_file():
        fail(404, "Backup was not found.")
    return FileResponse(path, filename=name, media_type="application/octet-stream")
