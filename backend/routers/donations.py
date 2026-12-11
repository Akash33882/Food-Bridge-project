from fastapi import APIRouter, Query, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy import or_, select

from ..config import API, DATA
from ..database import now
from ..intelligence.matching import alternatives, context, recommendation
from ..models import Address, Assignment, Donation, DonationImage, DonationRequest, History
from ..schemas import DonationInput, Reason
from ..security.auth import Current, DB, audit, fail, require
from ..services.common import get
from ..services.donations import (DETAIL_FIELDS, EXPIRABLE, FIELDS, LISTED, TERMINAL,
                                  close_requests, ensure_state, save, serialize_donation, transition, view_access)
from ..services.files import upload_image
from ..services.safety_policy import SAFETY_POLICY

router = APIRouter(prefix="/donations", tags=["Donations"])

@router.get("/safety-policy")
def safety_policy(user: Current):
    require(user, "donor")
    return SAFETY_POLICY

@router.get("")
def listing(db: DB, user: Current, scope: str = "mine", q: str = Query("", max_length=100),
            city: str = Query("", max_length=120), food_type: str = Query("", max_length=25),
            category: str = Query("", max_length=120), status: str = Query("", max_length=30),
            sort: str = "expiry", offset: int = Query(0, ge=0), limit: int = Query(24, ge=1, le=100)):
    stmt = select(Donation).outerjoin(Address, Donation.address_id == Address.id)
    if scope == "discover":
        require(user, "ngo")
        stmt = stmt.where(Donation.status.in_(LISTED), Donation.expires_at > now(), Donation.pickup_end > now())
    elif user.role == "donor":
        stmt = stmt.where(Donation.donor_id == user.id)
    elif user.role == "ngo":
        requested = select(DonationRequest.donation_id).where(DonationRequest.ngo_id == user.id)
        stmt = stmt.where(or_(Donation.ngo_id == user.id, Donation.id.in_(requested)))
    elif user.role == "volunteer":
        assigned = select(Assignment.donation_id).where(Assignment.volunteer_id == user.id,
                                                       Assignment.status.not_in(("Rejected", "Cancelled")))
        stmt = stmt.where(Donation.id.in_(assigned))
    if scope == "history":
        stmt = stmt.where(Donation.status.in_(TERMINAL))
    if q:
        stmt = stmt.where(or_(Donation.name.icontains(q, autoescape=True), Address.city.icontains(q, autoescape=True)))
    if city:
        stmt = stmt.where(Address.city.icontains(city, autoescape=True))
    if food_type:
        stmt = stmt.where(Donation.food_type == food_type)
    if category:
        stmt = stmt.where(Donation.category == category)
    if status:
        if status == "EXPIRED":
            stmt = stmt.where(or_(Donation.status == status,
                                  Donation.status.in_(EXPIRABLE) & (Donation.expires_at <= now())))
        else:
            stmt = stmt.where(Donation.status == status)

    if scope == "discover" and sort == "match":
        match_context = context(db, user.id)
        ranked = []
        for row in db.scalars(stmt):
            score = recommendation(row, db.get(Address, row.address_id), match_context)
            if score:
                ranked.append((row, score))
        ranked.sort(key=lambda item: (-item[1]["score"], item[0].expires_at))
        return {"items": [{**serialize_donation(db, row, user), "match": score}
                          for row, score in ranked[offset:offset + limit]], "more": len(ranked) > offset + limit}

    order = Donation.expires_at.asc() if scope == "discover" and sort == "expiry" else Donation.created_at.desc()
    rows = list(db.scalars(stmt.order_by(order, Donation.id.desc()).offset(offset).limit(limit + 1)))
    return {"items": [serialize_donation(db, row, user) for row in rows[:limit]], "more": len(rows) > limit}

@router.post("", status_code=201)
def new_donation(data: DonationInput, db: DB, user: Current):
    require(user, "donor")
    row = Donation(donor_id=user.id)
    db.add(row)
    db.flush()
    db.add(History(donation_id=row.id, actor_id=user.id, status="DRAFT", message="Donation draft created."))
    save(db, row, data, user)
    db.flush()
    return serialize_donation(db, row, user, detailed=True)

@router.get("/{donation_id}")
def details(donation_id: int, db: DB, user: Current):
    return serialize_donation(db, get(db, Donation, donation_id, "Donation"), user, detailed=True)

def owned(db, donation_id, user):
    require(user, "donor")
    row = get(db, Donation, donation_id, "Donation")
    if row.donor_id != user.id:
        fail(404, "Donation was not found.")
    return row

@router.put("/{donation_id}")
def edit(donation_id: int, data: DonationInput, db: DB, user: Current):
    row = owned(db, donation_id, user)
    ensure_state(row, "DRAFT", "AVAILABLE", fresh=row.status != "DRAFT")
    save(db, row, data, user)
    db.flush()
    return serialize_donation(db, row, user, detailed=True)

@router.post("/{donation_id}/repeat", status_code=201)
def repeat(donation_id: int, db: DB, user: Current):
    old = owned(db, donation_id, user)
    fields = {key: getattr(old, key) for key in FIELDS if key not in {"prepared_at", "expires_at", "pickup_start", "pickup_end"}}
    info = {key: old.details.get(key) for key in DETAIL_FIELDS}
    info["declaration"] = False
    row = Donation(**fields, donor_id=user.id, address_id=old.address_id, details=info)
    if old.address_id:
        original = db.get(Address, old.address_id)
        copy = Address(city=original.city, line=original.line, postcode=original.postcode, lat=original.lat, lng=original.lng)
        db.add(copy)
        db.flush()
        row.address_id = copy.id
    db.add(row)
    db.flush()
    db.add(History(donation_id=row.id, actor_id=user.id, status="DRAFT", message="Previous donation copied to a draft."))
    return {"id": row.id}

@router.post("/{donation_id}/cancel")
def cancel(donation_id: int, data: Reason, db: DB, user: Current):
    row = get(db, Donation, donation_id, "Donation")
    if user.role != "admin" and row.donor_id != user.id:
        fail(404, "Donation was not found.")
    ensure_state(row, "DRAFT", *EXPIRABLE, fresh=False)
    close_requests(db, row, "Cancelled")
    transition(db, row, "CANCELLED", user, "Donation cancelled. " + data.reason)
    return {"ok": True}

@router.get("/{donation_id}/alternatives")
def alternative_ngos(donation_id: int, db: DB, user: Current):
    row = owned(db, donation_id, user)
    return alternatives(db, row, row.ngo_id)

@router.post("/{donation_id}/images", status_code=201)
def add_image(donation_id: int, file: UploadFile, db: DB, user: Current):
    row = owned(db, donation_id, user)
    ensure_state(row, "DRAFT", "AVAILABLE", fresh=row.status != "DRAFT")
    ids = list(db.scalars(select(DonationImage.id).where(DonationImage.donation_id == row.id).limit(5)))
    if len(ids) >= 5:
        fail(422, "A donation may contain up to five images.")
    name, mime = upload_image(file)
    image = DonationImage(donation_id=row.id, filename=name, media_type=mime)
    db.add(image)
    db.flush()
    audit(db, user, "donation_image_added", row.id)
    return {"id": image.id, "url": f"{API}/donations/images/{image.id}"}

@router.delete("/images/{image_id}")
def remove_image(image_id: int, db: DB, user: Current):
    image = get(db, DonationImage, image_id, "Image")
    row = owned(db, image.donation_id, user)
    ensure_state(row, "DRAFT", "AVAILABLE", fresh=row.status != "DRAFT")
    db.delete(image)
    audit(db, user, "donation_image_removed", row.id)
    return {"ok": True}

@router.get("/images/{image_id}")
def show_image(image_id: int, db: DB, user: Current):
    image = get(db, DonationImage, image_id, "Image")
    view_access(db, get(db, Donation, image.donation_id), user)
    path = DATA / "donations" / image.filename
    if not path.is_file():
        fail(404, "Image was not found.")
    return FileResponse(path, media_type=image.media_type)
