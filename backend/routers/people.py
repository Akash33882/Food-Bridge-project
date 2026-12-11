import secrets

from fastapi import APIRouter, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy import select

from ..config import DATA, DEMO
from ..models import Address, Assignment, Donation, NgoVerification, Organization, User, Volunteer
from ..schemas import Availability, Invitation, Membership, PasswordCheck, Profile, Verification
from ..security.auth import Current, DB, audit, fail, hasher, require, revoke_all, verified, verify_password
from ..services.common import display_name, notify, organization, serialize, time_fields
from ..services.donations import EXPIRABLE
from ..services.files import upload_document

router = APIRouter(tags=["Profiles, organizations and volunteers"])

def profile_json(db, user):
    org = organization(db, user.id)
    result = {**serialize(user, "id", "name", "email", "role", "phone", "notifications", "language", "consent"), "demo": DEMO}
    if org:
        addr = db.get(Address, org.address_id) if org.address_id else None
        result.update(organization=org.name, capacity=org.capacity, service_km=org.service_km, diets=org.diets,
                      categories=org.categories, city=addr.city if addr else "",
                      lat=addr.lat if addr else None, lng=addr.lng if addr else None)
    if user.role == "ngo":
        record = db.scalar(select(NgoVerification).where(NgoVerification.ngo_id == user.id))
        result["verification"] = verification_json(db, record)
    if user.role == "volunteer":
        record = db.scalar(select(Volunteer).where(Volunteer.user_id == user.id))
        result["volunteer"] = volunteer_json(db, record)
    return result

def verification_json(db, row):
    return {**serialize(row, "ngo_id", "status", "notes"), **time_fields(row, "updated_at"),
            "organization": display_name(db, row.ngo_id), "has_document": bool(row.document)}

def volunteer_json(db, record):
    user = db.get(User, record.user_id)
    return {**serialize(record, "user_id", "ngo_id", "membership", "available"), "name": user.name,
            "active": user.active, "organization": display_name(db, record.ngo_id) if record.ngo_id else ""}

@router.get("/me")
def me(db: DB, user: Current):
    return profile_json(db, user)

@router.put("/me")
def edit_profile(data: Profile, db: DB, user: Current):
    user.name, user.phone = data.name, data.phone
    user.language, user.notifications = data.language, data.notifications
    if user.role in {"ngo", "donor"}:
        org = organization(db, user.id)
        if not org and data.organization:
            org = Organization(owner_id=user.id, name=data.organization)
            db.add(org)
        if org:
            if data.organization and data.organization != org.name:
                org.name = data.organization
                if user.role == "ngo":
                    record = db.scalar(select(NgoVerification).where(NgoVerification.ngo_id == user.id))
                    if record.status == "Verified":
                        record.status = "Pending"
                        record.notes = "Organization name changed. Review is required."
            org.capacity, org.service_km = data.capacity, data.service_km
            org.diets, org.categories = data.diets, data.categories
            address = db.get(Address, org.address_id) if org.address_id else None
            if not address:
                address = Address(city=data.city)
                db.add(address)
                db.flush()
                org.address_id = address.id
            address.city, address.lat, address.lng = data.city, data.lat, data.lng
    audit(db, user, "profile_updated", user.id)
    db.flush()
    return profile_json(db, user)

@router.delete("/me")
def delete_account(data: PasswordCheck, db: DB, user: Current):
    require(user, "donor", "ngo", "volunteer")
    if not verify_password(user, data.password):
        fail(403, "The password was incorrect.")
    active = db.scalar(select(Donation.id).outerjoin(Assignment, Assignment.donation_id == Donation.id).where(
        Donation.status.in_(EXPIRABLE | {"PICKED_UP", "DELIVERED"}),
        ((Donation.donor_id == user.id) | (Donation.ngo_id == user.id) |
         ((Assignment.volunteer_id == user.id) & Assignment.status.not_in(("Cancelled", "Rejected"))))).limit(1))
    if active:
        fail(409, "Resolve active donations and pickups before deleting this account.")
    for row in db.scalars(select(Donation).where(Donation.donor_id == user.id)):
        address = db.get(Address, row.address_id) if row.address_id else None
        if address:
            address.line, address.postcode, address.lat, address.lng = "", "", None, None
        row.details = {k: v for k, v in row.details.items() if k not in {"phone", "contact", "instructions"}}
    org = organization(db, user.id)
    if org:
        org.name = "Deleted organization"
    record = db.scalar(select(NgoVerification).where(NgoVerification.ngo_id == user.id))
    if record:
        record.document, record.media_type, record.status = None, None, "Suspended"
    user.email, user.name, user.phone = f"deleted-{secrets.token_hex(12)}@invalid.example", "Deleted account", ""
    user.password = hasher.hash(secrets.token_urlsafe(40))
    user.active, user.deleted, user.consent = False, True, False
    revoke_all(db, user.id)
    audit(db, user, "account_deleted", user.id)
    return {"ok": True}

@router.post("/verification/document")
def submit_document(file: UploadFile, db: DB, user: Current):
    require(user, "ngo")
    record = db.scalar(select(NgoVerification).where(NgoVerification.ngo_id == user.id))
    if record.status in {"Verified", "Suspended"}:
        fail(409, "An administrator must reopen verification before you replace the document.")
    record.document, record.media_type = upload_document(file)
    record.status, record.notes, record.reviewed_by = "Pending", "", None
    admins = db.scalars(select(User.id).where(User.role == "admin"))
    notify(db, admins, "VERIFICATION_DOCUMENT", "An NGO submitted a verification document.")
    audit(db, user, "verification_document_submitted", user.id)
    return verification_json(db, record)

@router.get("/verification/{ngo_id}/document")
def view_document(ngo_id: int, db: DB, user: Current):
    if user.role != "admin" and user.id != ngo_id:
        fail(404, "Document was not found.")
    record = db.scalar(select(NgoVerification).where(NgoVerification.ngo_id == ngo_id))
    if not record or not record.document or not (DATA / "verification" / record.document).is_file():
        fail(404, "Document was not found.")
    return FileResponse(DATA / "verification" / record.document, media_type=record.media_type,
                        filename="verification" + (".pdf" if record.media_type == "application/pdf" else ".jpg"))

@router.get("/admin/verifications")
def verifications(db: DB, user: Current):
    require(user, "admin")
    return [verification_json(db, row) for row in db.scalars(select(NgoVerification)
                                                            .order_by(NgoVerification.updated_at.desc()).limit(200))]

@router.put("/admin/verifications/{ngo_id}")
def verify(ngo_id: int, data: Verification, db: DB, user: Current):
    require(user, "admin")
    record = db.scalar(select(NgoVerification).where(NgoVerification.ngo_id == ngo_id))
    if not record:
        fail(404, "Organization was not found.")
    if data.status == "Verified" and not record.document:
        fail(422, "Review a submitted document before verifying this organization.")
    record.status, record.notes, record.reviewed_by = data.status, data.notes, user.id
    notify(db, {ngo_id}, "NGO_VERIFICATION", f"Organization verification: {data.status}.", essential=True)
    audit(db, user, "ngo_verification", ngo_id, status=data.status)
    return verification_json(db, record)

@router.get("/volunteers")
def roster(db: DB, user: Current):
    require(user, "ngo", "admin")
    query = select(Volunteer)
    if user.role == "ngo":
        query = query.where(Volunteer.ngo_id == user.id)
    return [volunteer_json(db, row) for row in db.scalars(query.order_by(Volunteer.id.desc()).limit(200))]

@router.post("/volunteers/invite")
def invite(data: Invitation, db: DB, user: Current):
    verified(db, user)
    target = db.scalar(select(User).where(User.email == data.email.casefold(), User.role == "volunteer",
                                        User.active.is_(True)))
    if not target:
        fail(404, "No active volunteer account was found for this email.")
    row = db.scalar(select(Volunteer).where(Volunteer.user_id == target.id))
    if row.membership in {"Invited", "Approved"}:
        fail(409, "This volunteer already has an active organization or invitation.")
    row.ngo_id, row.membership = user.id, "Invited"
    notify(db, {target.id}, "INVITATION", "An organization invited you to volunteer.", essential=True)
    audit(db, user, "volunteer_invited", target.id)
    return volunteer_json(db, row)

@router.post("/volunteers/availability")
def availability(data: Availability, db: DB, user: Current):
    require(user, "volunteer")
    row = db.scalar(select(Volunteer).where(Volunteer.user_id == user.id))
    row.available = data.available
    return volunteer_json(db, row)

@router.post("/volunteers/{volunteer_id}/membership")
def membership(volunteer_id: int, data: Membership, db: DB, user: Current):
    row = db.scalar(select(Volunteer).where(Volunteer.user_id == volunteer_id))
    if not row or not row.ngo_id or user.id not in {volunteer_id, row.ngo_id} and user.role != "admin":
        fail(404, "Volunteer membership was not found.")
    if data.action == "remove":
        if user.id == row.ngo_id:
            require(user, "ngo")
        elif user.id != volunteer_id:
            require(user, "admin")
        live = db.scalar(select(Assignment.id).join(Donation, Donation.id == Assignment.donation_id).where(
            Assignment.volunteer_id == volunteer_id, Assignment.status.in_(("Pending", "Accepted", "Collected", "Delivered")),
            Donation.status.in_(EXPIRABLE | {"PICKED_UP", "DELIVERED"})).limit(1))
        if live:
            fail(409, "Reassign or resolve the active pickup before removing membership.")
        row.ngo_id, row.membership = None, "Unassigned"
    else:
        if user.id != volunteer_id or row.membership != "Invited":
            fail(409, "Only the invited volunteer can respond to a pending invitation.")
        row.membership = "Approved" if data.action == "accept" else "Declined"
        notify(db, {row.ngo_id}, "INVITATION_RESPONSE", "A volunteer responded to your invitation.")
    audit(db, user, "volunteer_membership", volunteer_id, action_taken=data.action)
    return volunteer_json(db, row)
