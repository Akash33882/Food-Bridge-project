import secrets
from datetime import timedelta

from fastapi import APIRouter, BackgroundTasks, Request, Response
from fastapi.responses import JSONResponse
from sqlalchemy import select, update

from ..config import DEMO, PUBLIC_URL
from ..database import now
from ..models import NgoVerification, Organization, PasswordReset, RefreshToken, User, Volunteer
from ..schemas import Login, Register, Reset, ResetRequest
from ..security.auth import (DB, audit, clear_cookies, digest, fail, hasher, issue,
                             revoke_all, verify_password)
from ..services.recovery_mail import UNAVAILABLE, mail_settings, send_recovery

router = APIRouter(prefix="/auth", tags=["Authentication"])

def user_email(db, email):
    return db.scalar(select(User).where(User.email == email.strip().casefold(), User.deleted.is_(False)))

def make_reset(db, user):
    db.execute(update(PasswordReset).where(PasswordReset.user_id == user.id,
                                          PasswordReset.used_at.is_(None)).values(used_at=now()))
    token = secrets.token_urlsafe(40)
    db.add(PasswordReset(user_id=user.id, digest=digest(token), expires_at=now() + timedelta(minutes=30)))
    audit(db, user, "password_reset_requested", user.id)
    return PUBLIC_URL + "/#/reset/" + token

@router.post("/register", status_code=201)
def register(data: Register, db: DB, response: Response):
    if user_email(db, data.email):
        fail(409, "An account already uses this email address.")
    user = User(email=data.email, name=data.name, password=hasher.hash(data.password), role=data.role)
    db.add(user)
    db.flush()
    if data.organization:
        db.add(Organization(owner_id=user.id, name=data.organization))
    if user.role == "ngo":
        db.add(NgoVerification(ngo_id=user.id))
    if user.role == "volunteer":
        db.add(Volunteer(user_id=user.id))
    audit(db, user, "registered", user.id)
    issue(db, response, user)
    return {"id": user.id, "role": user.role}

@router.post("/login")
def login(data: Login, db: DB, response: Response):
    user = user_email(db, data.email)
    if not verify_password(user, data.password) or not user or not user.active:
        audit(db, user, "login_failed", user.id if user else "unknown")
        return JSONResponse({"detail": "The email or password is incorrect, or the account is unavailable."}, status_code=401)
    if hasher.check_needs_rehash(user.password):
        user.password = hasher.hash(data.password)
    issue(db, response, user)
    audit(db, user, "login", user.id)
    return {"id": user.id, "role": user.role}

@router.post("/refresh")
def refresh(request: Request, db: DB, response: Response):
    raw = request.cookies.get("fb_refresh", "")
    row = db.scalar(select(RefreshToken).where(RefreshToken.digest == digest(raw)))
    if not row or row.expires_at <= now():
        fail(401, "Your session has expired. Sign in again.")
    if row.revoked_at:
        # A second tab may race the response setting the rotated cookie.
        if row.replaced_by and now() - row.revoked_at < timedelta(seconds=5):
            fail(409, "Session is being refreshed. Try again.")
        revoke_all(db, row.user_id)
        user = db.get(User, row.user_id)
        audit(db, user, "refresh_reuse", row.user_id)
        denied = JSONResponse({"detail": "Please sign in again."}, status_code=401)
        clear_cookies(denied)
        return denied
    user = db.get(User, row.user_id)
    if not user or not user.active or user.deleted:
        fail(401, "Your account is unavailable.")
    issue(db, response, user, row)
    return {"ok": True}

@router.post("/logout")
def logout(request: Request, db: DB, response: Response):
    raw = request.cookies.get("fb_refresh", "")
    row = db.scalar(select(RefreshToken).where(RefreshToken.digest == digest(raw)))
    if row:
        while row.replaced_by:
            row = db.get(RefreshToken, row.replaced_by)
        row.revoked_at = now()
        audit(db, db.get(User, row.user_id), "logout", row.user_id)
    clear_cookies(response)
    return {"ok": True}

@router.post("/recovery", status_code=202)
def recover(data: ResetRequest, db: DB, tasks: BackgroundTasks):
    settings = mail_settings()
    if settings is None:
        fail(503, UNAVAILABLE)
    user = user_email(db, data.email)
    if user and user.active:
        tasks.add_task(send_recovery, settings, user.email, make_reset(db, user))
    return {"message": "If an active account uses this address, check your inbox and spam folder for a reset link."}

@router.post("/reset")
def reset(data: Reset, db: DB):
    token = db.scalar(select(PasswordReset).where(PasswordReset.digest == digest(data.token)))
    if not token or token.used_at or token.expires_at <= now():
        fail(400, "The recovery link is invalid or expired.")
    user = db.get(User, token.user_id)
    if not user or not user.active or user.deleted:
        fail(400, "The recovery link is invalid or expired.")
    token.used_at = now()
    user.password = hasher.hash(data.password)
    revoke_all(db, user.id)
    audit(db, user, "password_reset", user.id)
    return {"ok": True}

@router.get("/mode")
def mode():
    return {"demo": DEMO}
