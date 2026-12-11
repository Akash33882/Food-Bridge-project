import hashlib
import hmac
import secrets
from datetime import timedelta
from typing import Annotated

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
from fastapi import Depends, HTTPException, Request, Response
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from ..config import API, SECRET, SECURE_COOKIE
from ..database import get_db, now
from ..models import Audit, NgoVerification, RefreshToken, User

DB = Annotated[Session, Depends(get_db, scope="function")]
ACCESS_MINUTES = 15
REFRESH_DAYS = 7
hasher = PasswordHasher(time_cost=3, memory_cost=65536, parallelism=2)
DUMMY_HASH = hasher.hash(secrets.token_urlsafe(24))

def fail(status, message):
    raise HTTPException(status, message)

def digest(raw):
    return hashlib.sha256(raw.encode()).hexdigest()

def otp_digest(assignment_id, code):
    return hmac.new(SECRET.encode(), f"pickup:{assignment_id}:{code}".encode(), "sha256").hexdigest()

def verify_password(user, password):
    try:
        return hasher.verify(user.password if user else DUMMY_HASH, password)
    except VerificationError:
        return False

def audit(db, actor, action, subject, **details):
    db.add(Audit(actor_id=actor.id if actor else None, action=action, subject=str(subject), details=details))

def revoke_all(db, user_id):
    db.execute(update(RefreshToken).where(
        RefreshToken.user_id == user_id, RefreshToken.revoked_at.is_(None)
    ).values(revoked_at=now()))

def session_user(db, encoded):
    if not encoded:
        return None
    try:
        claims = jwt.decode(encoded, SECRET, algorithms=["HS256"], audience="foodbridge",
                            options={"require": ["exp", "iat", "sub", "sid"]})
        user_id, session_id = int(claims["sub"]), int(claims["sid"])
    except (jwt.InvalidTokenError, ValueError, TypeError):
        return None
    session = db.get(RefreshToken, session_id)
    if not session or session.user_id != user_id or session.expires_at <= now():
        return None
    # Rotating a refresh credential preserves access for already open tabs until JWT expiry.
    if session.revoked_at and not session.replaced_by:
        return None
    if session.replaced_by:
        while session.replaced_by:
            session = db.get(RefreshToken, session.replaced_by)
            if session is None:
                return None
        if session.revoked_at or session.expires_at <= now():
            return None
    user = db.get(User, user_id)
    return user if user and user.active and not user.deleted else None

def current_user(request: Request, db: DB):
    user = session_user(db, request.cookies.get("fb_access"))
    if not user:
        fail(401, "Please sign in to continue.")
    return user

Current = Annotated[User, Depends(current_user)]

def require(user, *roles):
    if user.role not in roles:
        fail(403, "Your role does not have access to this action.")

def verified(db, user):
    require(user, "ngo")
    record = db.scalar(select(NgoVerification).where(NgoVerification.ngo_id == user.id))
    if not record or record.status != "Verified":
        fail(403, "Your organization must be verified before taking this action.")
    return record

def issue(db, response: Response, user, previous=None):
    raw = secrets.token_urlsafe(48)
    expiry = min(previous.expires_at, now() + timedelta(days=REFRESH_DAYS)) if previous else now() + timedelta(days=REFRESH_DAYS)
    row = RefreshToken(user_id=user.id, digest=digest(raw), expires_at=expiry)
    db.add(row)
    db.flush()
    if previous:
        previous.revoked_at, previous.replaced_by = now(), row.id
    from datetime import UTC, datetime
    issued = datetime.now(UTC)
    token = jwt.encode({"sub": str(user.id), "sid": row.id, "aud": "foodbridge",
                        "iat": issued, "exp": issued + timedelta(minutes=ACCESS_MINUTES)}, SECRET, algorithm="HS256")
    response.set_cookie("fb_access", token, max_age=ACCESS_MINUTES * 60, httponly=True,
                        secure=SECURE_COOKIE, samesite="strict", path=API)
    response.set_cookie("fb_refresh", raw, max_age=max(0, int((expiry - now()).total_seconds())),
                        httponly=True, secure=SECURE_COOKIE, samesite="strict", path=API + "/auth")

def clear_cookies(response):
    response.delete_cookie("fb_access", path=API, secure=SECURE_COOKIE, httponly=True, samesite="strict")
    response.delete_cookie("fb_refresh", path=API + "/auth", secure=SECURE_COOKIE, httponly=True, samesite="strict")
