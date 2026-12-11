from sqlalchemy import select

from ..database import iso, now
from ..models import Notification, Organization, Setting, User
from ..security.auth import fail

def get(db, model, key, label="Record"):
    result = db.get(model, key)
    if not result:
        fail(404, f"{label} was not found.")
    return result

def settings(db):
    return {row.key: row.value for row in db.scalars(select(Setting))}

def serialize(row, *fields):
    return {field: getattr(row, field) for field in fields}

def organization(db, owner_id):
    return db.scalar(select(Organization).where(Organization.owner_id == owner_id))

def display_name(db, user_id):
    user = db.get(User, user_id)
    org = organization(db, user_id) if user else None
    return org.name if org else user.name if user else "Food Bridge"

def notify(db, user_ids, code, message, donation_id=None, *, essential=False):
    for user_id in set(user_ids) - {None}:
        user = db.get(User, user_id)
        if user and user.active and not user.deleted and (essential or user.notifications):
            db.add(Notification(user_id=user_id, code=code, message=message, donation_id=donation_id))

def notification_json(row):
    return {**serialize(row, "id", "code", "message", "donation_id"),
            "created_at": iso(row.created_at), "read_at": iso(row.read_at)}

def time_fields(row, *fields):
    return {field: iso(getattr(row, field)) for field in fields}

def future(value, message):
    if not value or value <= now():
        fail(422, message)
