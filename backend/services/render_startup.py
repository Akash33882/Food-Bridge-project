import os

from sqlalchemy import select

from database.seeds.demo import seed

from ..config import DEMO
from ..database import SessionLocal, begin_write
from ..models import User
from ..schemas import EMAIL
from ..security.auth import audit, hasher


def initialize():
    email = os.getenv("FB_ADMIN_EMAIL", "").strip().casefold()
    password = os.getenv("FB_ADMIN_PASSWORD", "")
    if email or password:
        if (len(email) > 254 or not EMAIL.fullmatch(email) or email.endswith("@foodbridge.demo")
                or not 12 <= len(password) <= 128 or password != password.strip()):
            raise RuntimeError("Set both FB_ADMIN_EMAIL and FB_ADMIN_PASSWORD with a valid email and a 12–128 character password.")
        with SessionLocal() as db:
            begin_write(db)
            user = db.scalar(select(User).where(User.email == email))
            if user is None:
                user = User(name="Food Bridge Administrator", email=email, password=hasher.hash(password), role="admin")
                db.add(user)
                db.flush()
                audit(db, user, "deployment_admin_created", user.id)
            elif user.role != "admin" or user.deleted or not user.active:
                raise RuntimeError("FB_ADMIN_EMAIL belongs to an account that cannot be used for administrator bootstrap.")
            db.commit()
    if DEMO:
        seed()
