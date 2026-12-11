import hmac
import secrets
from datetime import timedelta

from fastapi import APIRouter
from fastapi.responses import JSONResponse, Response
from sqlalchemy import select, update

from ..database import iso, now
from ..models import Agreement, Assignment, Credential, Donation, DonationRequest, NgoVerification, User, Volunteer
from ..schemas import AgreementInput, Assign, Condition, Decision, Otp, Reason, RequestInput, Schedule
from ..security.auth import Current, DB, audit, fail, otp_digest, require, verified
from ..services.common import display_name, get, notify
from ..services.donations import (ALLOCATED, LISTED, agreement_json, assignment, close_requests,
                                  ensure_state, latest, note, parties, reject_unsafe, release,
                                  request_json, serialize_donation, transition, view_access)

router = APIRouter(prefix="/donations", tags=["Requests, agreements and pickup"])

def NGO(db, row, user):
    if row.ngo_id != user.id:
        fail(404, "Donation was not found.")
    verified(db, user)

def offer(db, donation_id, user):
    row = get(db, Donation, donation_id, "Donation")
    if row.donor_id != user.id:
        fail(404, "Donation was not found.")
    return row

def volunteer_task(db, row, user):
    require(user, "volunteer")
    job = assignment(db, row.id)
    member = db.scalar(select(Volunteer).where(Volunteer.user_id == user.id))
    if not job or job.volunteer_id != user.id or not member or member.membership != "Approved" or member.ngo_id != row.ngo_id:
        fail(404, "Assigned pickup was not found.")
    org_user = db.get(User, row.ngo_id)
    if not org_user or not org_user.active:
        fail(403, "The organization account is unavailable.")
    verified(db, org_user)
    return job

@router.post("/{donation_id}/requests", status_code=201)
def request_food(donation_id: int, data: RequestInput, db: DB, user: Current):
    verified(db, user)
    row = get(db, Donation, donation_id, "Donation")
    ensure_state(row, *LISTED)
    if row.pickup_end <= now():
        fail(409, "The pickup window has ended.")
    entry = db.scalar(select(DonationRequest).where(DonationRequest.donation_id == row.id,
                                                    DonationRequest.ngo_id == user.id))
    if entry and entry.status != "Cancelled":
        fail(409, "Your organization already requested this donation.")
    if not entry:
        entry = DonationRequest(donation_id=row.id, ngo_id=user.id)
        db.add(entry)
    entry.status, entry.message = "Pending", data.message
    db.flush()
    transition(db, row, "REQUESTED", user, "An organization requested the donation.")
    return request_json(db, entry, hide_org=True)

@router.post("/{donation_id}/requests/{request_id}")
def decide_request(donation_id: int, request_id: int, data: Decision, db: DB, user: Current):
    row = get(db, Donation, donation_id, "Donation")
    entry = get(db, DonationRequest, request_id, "Request")
    if entry.donation_id != row.id or user.id not in {entry.ngo_id, row.donor_id}:
        fail(404, "Request was not found.")
    if data.action == "cancel":
        if entry.status not in {"Pending", "Accepted"} or row.status not in LISTED | ALLOCATED:
            fail(409, "This request can no longer be cancelled.")
        entry.status = "Cancelled"
        if row.ngo_id == entry.ngo_id:
            release(db, row, user, "The allocation was cancelled before collection. " + data.reason)
        else:
            pending = db.scalar(select(DonationRequest.id).where(DonationRequest.donation_id == row.id,
                                                               DonationRequest.status == "Pending").limit(1))
            if row.status == "REQUESTED" and not pending:
                transition(db, row, "AVAILABLE", user, "The last active request was cancelled.")
            else:
                note(db, row, user, "An organization cancelled its request.")
    else:
        offer(db, row.id, user)
        ensure_state(row, *LISTED)
        if entry.status != "Pending":
            fail(409, "This request has already been handled.")
        if data.action == "accept":
            if row.pickup_end <= now():
                fail(409, "The pickup window has ended.")
            ngo = get(db, User, entry.ngo_id)
            if not ngo.active:
                fail(403, "This organization account is unavailable.")
            verified(db, ngo)
            entry.status, row.ngo_id = "Accepted", entry.ngo_id
            item = serialize_donation(db, row, user, detailed=True)
            snapshot = {key: item[key] for key in ("id", "name", "quantity", "unit", "servings", "prepared_at",
                        "expires_at", "storage", "packaging", "allergens", "sealed", "protected_storage", "declaration")}
            snapshot.update(donor=display_name(db, user.id), ngo=display_name(db, ngo.id),
                            terms=["The donor declares the recorded condition and storage details.",
                                   "Both parties will maintain suitable handling and storage.",
                                   "The NGO arranges pickup within the recorded window.",
                                   "Either party may cancel before pickup, and unsafe food must be rejected.",
                                   "Food Bridge facilitates the donation and does not certify food safety."])
            db.add(Agreement(donation_id=row.id, reference="FB-" + secrets.token_hex(8).upper(), snapshot=snapshot))
            transition(db, row, "ACCEPTED", user, "The donor approved an organization request.")
        else:
            entry.status = "Rejected"
            pending = db.scalar(select(DonationRequest.id).where(DonationRequest.donation_id == row.id,
                                                               DonationRequest.status == "Pending").limit(1))
            transition(db, row, "REQUESTED" if pending else "AVAILABLE", user, "The donor declined a request.")
    notify(db, {entry.ngo_id, row.donor_id} - {user.id}, "REQUEST_" + entry.status.upper(), "A food request was " + entry.status.lower() + ".", row.id)
    return {"ok": True}

@router.post("/{donation_id}/agreement")
def accept_agreement(donation_id: int, data: AgreementInput, db: DB, user: Current):
    row = get(db, Donation, donation_id, "Donation")
    if user.id == row.ngo_id:
        NGO(db, row, user)
    elif user.id != row.donor_id:
        fail(404, "Donation was not found.")
    ensure_state(row, "ACCEPTED")
    agreement = latest(db, Agreement, row.id)
    if not agreement or agreement.voided_at or agreement.reference != data.reference:
        fail(409, "The agreement has changed. Open the current agreement.")
    field = "donor_at" if user.id == row.donor_id else "ngo_at"
    if getattr(agreement, field):
        fail(409, "You have already accepted this agreement.")
    setattr(agreement, field, now())
    note(db, row, user, "A party signed the digital agreement.")
    if agreement.donor_at and agreement.ngo_at:
        transition(db, row, "AGREEMENT_CONFIRMED", user, "Both parties signed the digital agreement.")
    else:
        notify(db, parties(db, row) - {user.id}, "AGREEMENT_SIGNED", "The other party signed the agreement.", row.id)
    return agreement_json(agreement)

@router.post("/{donation_id}/schedule")
def schedule(donation_id: int, data: Schedule, db: DB, user: Current):
    row = get(db, Donation, donation_id, "Donation")
    NGO(db, row, user)
    ensure_state(row, "AGREEMENT_CONFIRMED", "PICKUP_SCHEDULED")
    if not now() <= data.pickup_at or not row.pickup_start <= data.pickup_at < row.pickup_end:
        fail(422, "Choose a future time within the pickup window.")
    row.pickup_at = data.pickup_at
    row.reminders = {key: val for key, val in row.reminders.items() if key != "pickup"}
    transition(db, row, "PICKUP_SCHEDULED", user, "The organization scheduled a pickup.")
    return {"ok": True}

@router.post("/{donation_id}/assignment")
def assign(donation_id: int, data: Assign, db: DB, user: Current):
    row = get(db, Donation, donation_id, "Donation")
    NGO(db, row, user)
    ensure_state(row, "PICKUP_SCHEDULED", "VOLUNTEER_ASSIGNED")
    volunteer = db.scalar(select(Volunteer).where(Volunteer.user_id == data.volunteer_id))
    volunteer_user = db.get(User, data.volunteer_id)
    if (not volunteer or not volunteer_user or not volunteer_user.active or volunteer.ngo_id != user.id
            or volunteer.membership != "Approved" or not volunteer.available):
        fail(422, "Choose an available and approved volunteer from your organization.")
    previous = assignment(db, row.id)
    if previous and previous.status in {"Pending", "Accepted"}:
        previous.status = "Cancelled"
        notify(db, {previous.volunteer_id}, "ASSIGNMENT_CANCELLED", "Your pickup assignment was withdrawn.", row.id)
    db.add(Assignment(donation_id=row.id, volunteer_id=data.volunteer_id))
    db.flush()
    transition(db, row, "VOLUNTEER_ASSIGNED", user, "An approved volunteer was assigned.")
    return {"ok": True}

@router.post("/{donation_id}/assignment/response")
def respond_assignment(donation_id: int, data: Decision, db: DB, user: Current):
    row = get(db, Donation, donation_id, "Donation")
    job = volunteer_task(db, row, user)
    ensure_state(row, "VOLUNTEER_ASSIGNED")
    if job.status != "Pending" or data.action not in {"accept", "reject"}:
        fail(409, "This assignment is no longer awaiting your response.")
    job.status = "Accepted" if data.action == "accept" else "Rejected"
    if job.status == "Rejected":
        transition(db, row, "PICKUP_SCHEDULED", user, "The volunteer declined the assignment.")
    else:
        note(db, row, user, "The volunteer accepted the pickup assignment.")
        notify(db, {row.ngo_id, row.donor_id}, "ASSIGNMENT_ACCEPTED", "The volunteer accepted the pickup.", row.id)
    return {"ok": True}

@router.post("/{donation_id}/otp")
def issue_otp(donation_id: int, db: DB, user: Current):
    row = offer(db, donation_id, user)
    ensure_state(row, "VOLUNTEER_ASSIGNED")
    job = assignment(db, row.id)
    if not job or job.status != "Accepted":
        fail(409, "The assigned volunteer must accept the pickup first.")
    current = now()
    if not row.pickup_start <= current < row.pickup_end:
        fail(409, "Pickup verification is available during the pickup window.")
    previous = db.scalar(select(Credential).where(Credential.assignment_id == job.id).order_by(Credential.id.desc()).limit(1))
    if previous and current - previous.created_at < timedelta(seconds=30):
        fail(429, "Wait 30 seconds before issuing a new pickup code.")
    db.execute(update(Credential).where(Credential.assignment_id == job.id).values(invalidated=True))
    code = f"{secrets.randbelow(1000000):06d}"
    deadline = min(current + timedelta(minutes=10), row.expires_at, row.pickup_end)
    db.add(Credential(assignment_id=job.id, digest=otp_digest(job.id, code), expires_at=deadline))
    audit(db, user, "pickup_code_issued", job.id)
    note(db, row, user, "The donor issued a time-limited pickup code.")
    return {"code": code, "expires_at": iso(deadline)}

class Pickup(Condition, Otp):
    pass

@router.post("/{donation_id}/collect")
def collect(donation_id: int, data: Pickup, db: DB, user: Current):
    row = get(db, Donation, donation_id, "Donation")
    job = volunteer_task(db, row, user)
    ensure_state(row, "VOLUNTEER_ASSIGNED")
    if job.status != "Accepted":
        fail(409, "Accept the pickup assignment first.")
    if not db.get(User, row.donor_id).active:
        fail(403, "The donor account is unavailable. Contact your organization.")
    if not row.pickup_start <= now() < row.pickup_end:
        fail(409, "The pickup window is closed.")
    credential = db.scalar(select(Credential).where(Credential.assignment_id == job.id).order_by(Credential.id.desc()).limit(1))
    if not credential or credential.invalidated or credential.used_at or credential.expires_at <= now() or credential.attempts >= 5:
        fail(409, "Request a new pickup code from the donor.")
    if not hmac.compare_digest(credential.digest, otp_digest(job.id, data.code)):
        credential.attempts += 1
        audit(db, user, "pickup_code_failed", job.id, attempt=credential.attempts)
        return JSONResponse({"detail": "The pickup code was incorrect."}, status_code=400)
    if data.quantity > row.quantity or data.servings > row.servings:
        fail(422, "Collection cannot exceed the donated quantity or serving count.")
    credential.used_at = now()
    job.collection = data.model_dump(exclude={"code"})
    job.status = "Collected"
    for entry in db.scalars(select(DonationRequest).where(DonationRequest.donation_id == row.id,
                                                          DonationRequest.status == "Pending")):
        entry.status = "Unavailable"
        notify(db, {entry.ngo_id}, "REQUEST_UNAVAILABLE", "This donation has been collected by another organization.", row.id)
    transition(db, row, "PICKED_UP", user, "Pickup code verified and collection checklist recorded.")
    return {"ok": True}

@router.post("/{donation_id}/deliver")
def deliver(donation_id: int, data: RequestInput, db: DB, user: Current):
    row = get(db, Donation, donation_id, "Donation")
    job = volunteer_task(db, row, user)
    ensure_state(row, "PICKED_UP")
    job.status, job.delivery = "oelivered", {"notes": data.message}
    transition(db, row, "DELIVERED", user, "The assigned volunteer recorded delivery.")
    return {"ok": True}

@router.post("/{donation_id}/complete")
def complete(donation_id: int, data: Condition, db: DB, user: Current):
    row = get(db, Donation, donation_id, "Donation")
    NGO(db, row, user)
    ensure_state(row, "DELIVERED")
    job = assignment(db, row.id)
    if data.quantity > job.collection["quantity"] or data.servings > job.collection["servings"]:
        fail(422, "Received quantity and servings cannot exceed collection.")
    job.delivery = {**job.delivery, "receiving": data.model_dump()}
    row.received_quantity, row.received_servings, row.completed_at = data.quantity, data.servings, now()
    close_requests(db, row, "Completed")
    transition(db, row, "COMPLETED", user, "The organization verified receipt and completed the donation.")
    return {"ok": True}

@router.post("/{donation_id}/unsafe")
def unsafe(donation_id: int, data: Reason, db: DB, user: Current):
    row = get(db, Donation, donation_id, "Donation")
    if user.id not in parties(db, row):
        fail(404, "Donation was not found.")
    if user.role == "volunteer":
        volunteer_task(db, row, user)
    ensure_state(row, *LISTED, *ALLOCATED, "PICKED_UP", "DELIVERED", fresh=False)
    reject_unsafe(db, row, user, data.reason)
    return {"ok": True}

@router.get("/{donation_id}/documents/{document}.txt")
def donation_document(donation_id: int, document: str, db: DB, user: Current):
    row = get(db, Donation, donation_id, "Donation")
    if view_access(db, row, user) != "private":
        fail(404, "Document was not found.")
    signed = latest(db, Agreement, row.id)
    if document not in {"agreement", "receipt"} or not signed or signed.voided_at:
        fail(404, "Document was not found.")
    if document == "receipt" and row.status != "COMPLETED":
        fail(409, "A receipt becomes available after the donation is completed.")
    snapshot = signed.snapshot
    lines = ["Food Bridge", f"Donation {document} — {signed.reference}", ""]
    lines.extend(f"{key.replace('_', ' ').capitalize()}: {value}" for key, value in snapshot.items() if key != "terms")
    lines.extend([f"Donor signed (UTC): {iso(signed.donor_at) or 'Pending'}", f"NGO signed (UTC): {iso(signed.ngo_at) or 'Pending'}", ""])
    lines.extend(snapshot.get("terms", []))
    if document == "receipt":
        lines.extend(["", f"Confirmed quantity: {row.received_quantity} {row.unit}", f"Confirmed servings: {row.received_servings}",
                      f"Completed (UTC): {iso(row.completed_at)}"])
    return Response("\n".join(lines) + "\n", media_type="text/plain",
                    headers={"Content-Disposition": f'attachment; filename="food-bridge-{document}-{row.id}.txt"'})
