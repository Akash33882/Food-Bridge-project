from fastapi import APIRouter, Query
from sqlalchemy import select

from ..database import now
from ..intelligence.matching import dietary_match
from ..models import (Complaint, Donation, NgoVerification, Rating, Recycler, RecyclingRequest,
                      Requirement, Review, User)
from ..schemas import (ComplaintInput, RecyclerInput, RecyclingInput, RecyclingUpdate, RequirementInput,
                       RequirementStatus, ReviewInput)
from ..security.auth import Current, DB, audit, fail, require, verified
from ..services.common import display_name, future, get, notify, serialize, time_fields
from ..services.donations import ALLOCATED, close_requests, parties, transition

router = APIRouter(tags=["Requirements, recycling and community"])

def requirement_json(db, row):
    return {**serialize(row, "id", "title", "servings", "category", "diet", "city", "urgency", "notes"),
            **time_fields(row, "deadline"), "organization": display_name(db, row.ngo_id),
            "status": "Expired" if row.status == "Active" and row.deadline <= now() else row.status}

@router.get("/requirements")
def requirements(db: DB, user: Current, donation_id: int | None = None, offset: int = Query(0, ge=0)):
    require(user, "donor", "ngo", "admin")
    query = select(Requirement)
    if user.role == "ngo":
        query = query.where(Requirement.ngo_id == user.id)
    elif user.role == "donor":
        query = query.join(NgoVerification, NgoVerification.ngo_id == Requirement.ngo_id).join(
            User, User.id == Requirement.ngo_id).where(NgoVerification.status == "Verified", User.active.is_(True),
            Requirement.status == "Active", Requirement.deadline > now())
    if donation_id:
        row = get(db, Donation, donation_id, "Donation")
        if row.donor_id != user.id:
            fail(404, "Donation was not found.")
        from ..models import Address
        address = db.get(Address, row.address_id) if row.address_id else None
        candidates = db.scalars(query.order_by(Requirement.deadline))
        return [requirement_json(db, item) for item in candidates
                if dietary_match(item.diet, row.food_type) and (not item.category or item.category == row.category)
                and address and item.city.casefold() == address.city.casefold() and item.servings <= row.servings][:50]
    return [requirement_json(db, row) for row in db.scalars(
        query.order_by((Requirement.urgency == "Critical").desc(), (Requirement.urgency == "Urgent").desc(),
                       Requirement.deadline).offset(offset).limit(50))]

@router.post("/requirements", status_code=201)
def create_requirement(data: RequirementInput, db: DB, user: Current):
    verified(db, user)
    future(data.deadline, "Choose a future delivery deadline.")
    row = Requirement(ngo_id=user.id, **data.model_dump())
    db.add(row)
    db.flush()
    if data.urgency != "Routine":
        notify(db, db.scalars(select(User.id).where(User.role == "donor")), "URGENT_REQUIREMENT",
               "An NGO published an urgent food requirement.")
    audit(db, user, "requirement_created", row.id)
    return requirement_json(db, row)

@router.put("/requirements/{requirement_id}")
def edit_requirement(requirement_id: int, data: RequirementInput, db: DB, user: Current):
    verified(db, user)
    row = get(db, Requirement, requirement_id, "Requirement")
    if row.ngo_id != user.id:
        fail(404, "Requirement was not found.")
    if row.status != "Active":
        fail(409, "This requirement is closed.")
    future(data.deadline, "Choose a future delivery deadline.")
    for key, value in data.model_dump().items():
        setattr(row, key, value)
    return requirement_json(db, row)

@router.post("/requirements/{requirement_id}/status")
def change_requirement(requirement_id: int, data: RequirementStatus, db: DB, user: Current):
    verified(db, user)
    row = get(db, Requirement, requirement_id, "Requirement")
    if row.ngo_id != user.id:
        fail(404, "Requirement was not found.")
    if row.status != "Active":
        fail(409, "This requirement is already closed.")
    row.status = data.status
    audit(db, user, "requirement_closed", row.id, status=data.status)
    return requirement_json(db, row)

@router.get("/recyclers")
def recyclers(db: DB, user: Current):
    require(user, "donor", "admin")
    query = select(Recycler)
    if user.role != "admin":
        query = query.where(Recycler.active.is_(True))
    return [serialize(row, "id", "name", "kind", "city", "contact", "active")
            for row in db.scalars(query.order_by(Recycler.name).limit(200))]

@router.post("/recyclers", status_code=201)
def create_recycler(data: RecyclerInput, db: DB, user: Current):
    require(user, "admin")
    row = Recycler(**data.model_dump())
    db.add(row)
    db.flush()
    audit(db, user, "recycler_added", row.id)
    return {"id": row.id}

@router.put("/recyclers/{recycler_id}")
def edit_recycler(recycler_id: int, data: RecyclerInput, db: DB, user: Current):
    require(user, "admin")
    row = get(db, Recycler, recycler_id, "Recycler")
    for key, value in data.model_dump().items():
        setattr(row, key, value)
    audit(db, user, "recycler_updated", row.id)
    return {"ok": True}

def recycling_json(db, row):
    return {**serialize(row, "id", "description", "kilograms", "status", "recycler_id"),
            **time_fields(row, "created_at", "scheduled_at", "completed_at"),
            "recycler": db.get(Recycler, row.recycler_id).name}

@router.get("/recycling")
def recycling(db: DB, user: Current, offset: int = Query(0, ge=0)):
    require(user, "donor", "admin")
    query = select(RecyclingRequest)
    if user.role == "donor":
        query = query.where(RecyclingRequest.donor_id == user.id)
    return [recycling_json(db, row) for row in db.scalars(query.order_by(RecyclingRequest.id.desc()).offset(offset).limit(50))]

@router.post("/recycling", status_code=201)
def new_recycling(data: RecyclingInput, db: DB, user: Current):
    require(user, "donor")
    recycler = get(db, Recycler, data.recycler_id, "Recycler")
    if not recycler.active:
        fail(409, "This recycling partner is unavailable.")
    row = RecyclingRequest(donor_id=user.id, **data.model_dump())
    db.add(row)
    db.flush()
    audit(db, user, "recycling_requested", row.id)
    return recycling_json(db, row)

@router.post("/recycling/{request_id}/status")
def update_recycling(request_id: int, data: RecyclingUpdate, db: DB, user: Current):
    require(user, "donor", "admin")
    row = get(db, RecyclingRequest, request_id, "Request")
    if user.role == "donor" and row.donor_id != user.id:
        fail(404, "Request was not found.")
    allowed = {"Requested": {"Scheduled", "Cancelled"}, "Scheduled": {"Collected", "Cancelled"}}
    if data.status not in allowed.get(row.status, set()):
        fail(409, "The recycling request cannot move to this status.")
    if data.status == "Scheduled":
        future(data.scheduled_at, "Enter a future collection time.")
        row.scheduled_at = data.scheduled_at
    elif data.status == "Collected":
        if row.scheduled_at > now():
            fail(409, "Confirm collection after the scheduled time.")
        row.completed_at = now()
    row.status = data.status
    audit(db, user, "recycling_" + data.status.lower(), row.id)
    return recycling_json(db, row)

@router.get("/complaints")
def complaints(db: DB, user: Current, offset: int = Query(0, ge=0)):
    query = select(Complaint)
    if user.role != "admin":
        query = query.where(Complaint.author_id == user.id)
    return [{**serialize(row, "id", "donation_id", "review_id", "subject", "message", "status", "resolution"),
             **time_fields(row, "created_at")} for row in db.scalars(query.order_by(Complaint.id.desc()).offset(offset).limit(50))]

@router.post("/complaints", status_code=201)
def complain(data: ComplaintInput, db: DB, user: Current):
    donation = None
    if data.donation_id:
        donation = get(db, Donation, data.donation_id, "Donation")
        if user.id not in parties(db, donation):
            fail(404, "Donation was not found.")
    if data.review_id:
        review = get(db, Review, data.review_id, "Review")
        rating = db.get(Rating, review.rating_id)
        if user.id not in {rating.target_id, rating.author_id}:
            fail(404, "Review was not found.")
    if data.dispute:
        if not donation or donation.status not in ALLOCATED | {"PICKED_UP", "DELIVERED"}:
            fail(409, "Only a participant can dispute an active pickup or delivery.")
        close_requests(db, donation, "Disputed")
        transition(db, donation, "DISPUTED", user, "A participant opened a dispute for administrator review.")
    row = Complaint(author_id=user.id, **data.model_dump(exclude={"dispute"}))
    db.add(row)
    db.flush()
    audit(db, user, "complaint_opened", row.id)
    notify(db, db.scalars(select(User.id).where(User.role == "admin")), "COMPLAINT", "A new report requires review.")
    return {"id": row.id}

@router.post("/donations/{donation_id}/reviews", status_code=201)
def review_donation(donation_id: int, data: ReviewInput, db: DB, user: Current):
    row = get(db, Donation, donation_id, "Donation")
    ids = parties(db, row)
    if user.id not in ids:
        fail(404, "Donation was not found.")
    if row.status != "COMPLETED" or data.target_id == user.id or data.target_id not in ids:
        fail(409, "You can review participants of a completed donation.")
    existing = db.scalar(select(Rating.id).where(Rating.donation_id == row.id,
                                                Rating.author_id == user.id, Rating.target_id == data.target_id))
    if existing:
        fail(409, "You already reviewed this participant for the donation.")
    rating = Rating(donation_id=row.id, author_id=user.id, target_id=data.target_id, stars=data.stars)
    db.add(rating)
    db.flush()
    entry = Review(rating_id=rating.id, comment=data.comment)
    db.add(entry)
    db.flush()
    notify(db, {data.target_id}, "REVIEW", "A participant left a review.", row.id)
    return {"id": entry.id}

@router.get("/reviews")
def reviews(db: DB, user: Current, offset: int = Query(0, ge=0)):
    query = select(Review, Rating).join(Rating, Review.rating_id == Rating.id).where(Review.hidden.is_(False))
    if user.role != "admin":
        query = query.where((Rating.author_id == user.id) | (Rating.target_id == user.id))
    return [{**serialize(review, "id", "comment"), **serialize(rating, "stars", "donation_id"),
             "author": display_name(db, rating.author_id), "target": display_name(db, rating.target_id),
             **time_fields(review, "created_at")}
            for review, rating in db.execute(query.order_by(Review.id.desc()).offset(offset).limit(50))]
