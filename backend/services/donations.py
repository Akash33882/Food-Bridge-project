from datetime import timedelta

from sqlalchemy import select

from ..database import iso, now
from ..models import (Address, Agreement, Assignment, Donation, DonationImage, DonationRequest,
                      History, NgoVerification, SafetyReport, User)
from ..security.auth import audit, fail
from .common import display_name, notify, serialize, settings, time_fields
from .safety_policy import SAFETY_POLICY

LISTED = {"AVAILABLE", "REQUESTED"}
ALLOCATED = {"ACCEPTED", "AGREEMENT_CONFIRMED", "PICKUP_SCHEDULED", "VOLUNTEER_ASSIGNED"}
EXPIRABLE = LISTED | ALLOCATED
TERMINAL = {"COMPLETED", "EXPIRED", "CANCELLED", "REJECTED", "DISPUTED"}
FIELDS = ("name", "category", "food_type", "quantity", "unit", "servings",
          "prepared_at", "expires_at", "pickup_start", "pickup_end")
DETAIL_FIELDS = ("description", "ingredients", "allergens", "storage", "packaging",
                 "temperature", "contact", "phone", "instructions", "sealed", "protected_storage", "declaration")

def latest(db, model, donation_id):
    return db.scalar(select(model).where(model.donation_id == donation_id).order_by(model.id.desc()).limit(1))

def assignment(db, donation_id):
    return latest(db, Assignment, donation_id)

def parties(db, donation):
    job = assignment(db, donation.id)
    volunteer = job.volunteer_id if job and job.status not in {"Rejected", "Cancelled"} else None
    return {donation.donor_id, donation.ngo_id, volunteer} - {None}

def transition(db, donation, status, user, message, *, recipients=()):
    donation.status = status
    db.add(History(donation_id=donation.id, actor_id=user.id if user else None, status=status, message=message))
    audit(db, user, "donation_" + status.lower(), donation.id, message=message)
    notify(db, (parties(db, donation) | set(recipients)) - {user.id if user else None},
           status, message, donation.id, essential=status in {"REJECTED", "DISPUTED", "EXPIRED", "CANCELLED"})

def note(db, donation, user, message):
    db.add(History(donation_id=donation.id, status=donation.status, actor_id=user.id if user else None, message=message))

def ensure_state(donation, *states, fresh=True):
    if donation.status not in states:
        fail(409, "This action is unavailable at the current donation status.")
    if fresh and donation.expires_at and donation.expires_at <= now():
        fail(409, "This food listing has expired.")

def view_access(db, donation, user):
    if user.role == "admin" or user.id in parties(db, donation):
        return "private"
    if user.role == "ngo":
        if donation.status in LISTED and donation.expires_at and donation.expires_at > now():
            return "listing"
        pending = db.scalar(select(DonationRequest.id).where(
            DonationRequest.donation_id == donation.id, DonationRequest.ngo_id == user.id))
        if pending:
            return "request"
    fail(404, "Donation was not found.")

def serialize_donation(db, donation, user, *, detailed=False):
    access = view_access(db, donation, user)
    status = donation.status
    if status in EXPIRABLE and donation.expires_at <= now():
        status = "EXPIRED"
    address = db.get(Address, donation.address_id) if donation.address_id else None
    job = assignment(db, donation.id) if access == "private" else None
    private = access == "private"
    item = {**serialize(donation, "id", "name", "category", "food_type", "quantity", "unit", "servings"),
            **time_fields(donation, "created_at", "pickup_start", "pickup_end", "expires_at", "prepared_at", "completed_at"),
            "status": status, "city": address.city if address else "",
            "lat": (address.lat if private else round(address.lat, 2)) if address and address.lat is not None else None,
            "lng": (address.lng if private else round(address.lng, 2)) if address and address.lng is not None else None,
            "donor": display_name(db, donation.donor_id) if private else "Food donor",
            "description": donation.details.get("description", ""),
            "image_ids": list(db.scalars(select(DonationImage.id).where(DonationImage.donation_id == donation.id)))}
    if not detailed:
        return item
    item.update({field: donation.details.get(field, "") for field in
                 ("ingredients", "allergens", "storage", "packaging", "temperature")})
    item["my_request"] = None
    item["review_targets"] = []
    if user.role == "ngo":
        mine = db.scalar(select(DonationRequest).where(DonationRequest.donation_id == donation.id,
                                                       DonationRequest.ngo_id == user.id))
        item["my_request"] = request_json(db, mine, hide_org=True) if mine else None
    if not private:
        return item
    agreement = latest(db, Agreement, donation.id)
    item.update({"donor_id": donation.donor_id, "ngo_id": donation.ngo_id, "address": address.line if address else "",
                 "postcode": address.postcode if address else "", **time_fields(donation, "pickup_at"),
                 "ngo": display_name(db, donation.ngo_id) if donation.ngo_id else "",
                 "received_quantity": donation.received_quantity, "received_servings": donation.received_servings,
                 "agreement": agreement_json(agreement) if agreement and not agreement.voided_at else None,
                 "assignment": assignment_json(db, job) if job else None,
                 "timeline": [{**serialize(h, "status", "message"), "created_at": iso(h.created_at)}
                              for h in db.scalars(select(History).where(History.donation_id == donation.id)
                                                  .order_by(History.id))]})
    item.update(donation.details)
    if user.id == donation.donor_id or user.role == "admin":
        item["requests"] = [request_json(db, r) for r in db.scalars(select(DonationRequest).where(
            DonationRequest.donation_id == donation.id).order_by(DonationRequest.id.desc()))]
    if status == "COMPLETED" and user.id in parties(db, donation):
        item["review_targets"] = [{"id": key, "name": display_name(db, key)}
                                  for key in sorted(parties(db, donation) - {user.id})]
    return item

def request_json(db, row, hide_org=False):
    data = {**serialize(row, "id", "status", "message", "donation_id"), **time_fields(row, "created_at")}
    if not hide_org:
        data["organization"] = display_name(db, row.ngo_id)
    return data

def agreement_json(row):
    return {**serialize(row, "reference", "snapshot"), **time_fields(row, "donor_at", "ngo_at", "voided_at")}

def assignment_json(db, row):
    return {**serialize(row, "id", "volunteer_id", "status", "collection", "delivery"),
            "volunteer": display_name(db, row.volunteer_id)}

def save(db, row, data, actor):
    publishing = row.status == "DRAFT" and data.publish
    if publishing and data.accepted_safety_policy_version != SAFETY_POLICY["version"]:
        fail(422, "Accept the current donor food safety agreement before publishing. Reopen the form if the policy changed.")
    if data.publish or row.status in LISTED:
        validate_publish(db, data)
    if row.address_id:
        address = db.get(Address, row.address_id)
    else:
        address = Address(city="")
        db.add(address)
        db.flush()
        row.address_id = address.id
    address.city, address.line, address.postcode = data.city, data.address, data.postcode
    address.lat, address.lng = data.lat, data.lng
    for field in FIELDS:
        setattr(row, field, getattr(data, field))
    acceptance = row.details.get("safety_policy_acceptance")
    if publishing:
        acceptance = {**SAFETY_POLICY, "accepted_by": actor.id, "accepted_at": iso(now())}
        audit(db, actor, "donation_safety_policy_accepted", row.id, version=acceptance["version"])
    row.details = {field: getattr(data, field) for field in DETAIL_FIELDS}
    if acceptance:
        row.details = {**row.details, "safety_policy_acceptance": acceptance}
    if publishing:
        transition(db, row, "AVAILABLE", actor, "Food donation published.")
        ids = db.scalars(select(NgoVerification.ngo_id).where(NgoVerification.status == "Verified"))
        notify(db, ids, "NEW_DONATION", "A new food donation is available.", row.id)
    elif row.status in LISTED:
        note(db, row, actor, "Listing details updated.")

def validate_publish(db, data):
    required = ("name", "category", "food_type", "quantity", "servings", "city", "address", "contact", "phone",
                "prepared_at", "expires_at", "pickup_start", "pickup_end", "ingredients", "allergens",
                "storage", "packaging", "sealed", "protected_storage", "declaration")
    if any(not getattr(data, field) for field in required):
        fail(422, "Complete the food, pickup and safety details before publishing.")
    current = now()
    if data.category not in settings(db)["categories"]:
        fail(422, "Choose an active food category.")
    if not data.prepared_at <= current < data.expires_at:
        fail(422, "Preparation must be in the past and expiry must be in the future.")
    if not data.prepared_at <= data.pickup_start < data.pickup_end <= data.expires_at or data.pickup_end <= current:
        fail(422, "Choose an open pickup window after preparation and before expiry.")

def release(db, donation, user, message):
    recipients = parties(db, donation)
    agreed = latest(db, Agreement, donation.id)
    if agreed and not agreed.voided_at:
        agreed.voided_at = now()
    job = assignment(db, donation.id)
    if job:
        job.status = "Cancelled"
    donation.ngo_id, donation.pickup_at = None, None
    pending = db.scalar(select(DonationRequest.id).where(DonationRequest.donation_id == donation.id,
                                                       DonationRequest.status == "Pending").limit(1))
    still_eligible = donation.expires_at > now() and donation.pickup_end > now()
    next_status = ("REQUESTED" if pending else "AVAILABLE") if still_eligible else "EXPIRED"
    transition(db, donation, next_status, user, message, recipients=recipients)

def close_requests(db, donation, action):
    for entry in db.scalars(select(DonationRequest).where(DonationRequest.donation_id == donation.id,
                                                          DonationRequest.status.in_(("Pending", "Accepted")))):
        entry.status = action
        notify(db, {entry.ngo_id}, action.upper(), "A food request was closed.", donation.id, essential=True)

def reject_unsafe(db, donation, user, reason):
    db.add(SafetyReport(donation_id=donation.id, reporter_id=user.id, reason=reason))
    close_requests(db, donation, "Rejected")
    transition(db, donation, "REJECTED", user, "Food rejected on safety grounds.")
    admins = db.scalars(select(User.id).where(User.role == "admin"))
    notify(db, admins, "SAFETY", "A food safety incident requires review.", donation.id, essential=True)

def expiry_scan(db):
    current = now()
    warning = timedelta(minutes=settings(db)["expiry_warning_minutes"])
    candidates = db.scalars(select(Donation).where(
        Donation.status.in_(EXPIRABLE), Donation.expires_at <= current + warning))
    for row in candidates:
        if row.expires_at <= current:
            close_requests(db, row, "Expired")
            transition(db, row, "EXPIRED", None, "Food reached its listed expiry time.")
        elif not row.reminders.get("expiry"):
            notify(db, parties(db, row), "EXPIRY_WARNING",
                   "An unallocated donation expires soon." if row.status in LISTED else "An allocated donation expires soon.",
                   row.id, essential=True)
            row.reminders = {**row.reminders, "expiry": True}
    scheduled = db.scalars(select(Donation).where(Donation.status.in_({"PICKUP_SCHEDULED", "VOLUNTEER_ASSIGNED"}),
                                                  Donation.pickup_at <= current + timedelta(minutes=30)))
    for row in scheduled:
        if not row.reminders.get("pickup"):
            notify(db, parties(db, row), "PICKUP_REMINDER", "The planned pickup is approaching.", row.id, essential=True)
            row.reminders = {**row.reminders, "pickup": True}
