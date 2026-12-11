import hashlib
import hmac
import secrets
from datetime import timedelta

from sqlalchemy import select

from backend.config import DATA, DB_FILE, DEMO, SECRET
from backend.database import SessionLocal, begin_write, iso, now
from backend.models import Address, Agreement, Assignment, Donation, DonationRequest, History, NgoVerification, Setting, User, Volunteer
from backend.security.auth import audit, hasher, verify_password
from backend.services.common import display_name, settings


SAMPLES = (
    ("AVAILABLE", "Lemon rice meal boxes", 8, 24, 12.307, 76.649),
    ("REQUESTED", "Chapati and dal packs", 12, 36, 12.319, 76.659),
    ("ACCEPTED", "Vegetable pulao boxes", 10, 30, 12.313, 76.663),
    ("DELIVERED", "Idli and sambar packs", 6, 20, 12.304, 76.657),
    ("COMPLETED", "Millet dinner boxes", 10, 32, 12.312, 76.651),
)


def require_demo_database():
    if not DEMO or DB_FILE != (DATA / "foodbridge.db").resolve():
        raise ValueError("Showcase data can only be managed in the demo database.")


def account(db, email, role):
    user = db.scalar(select(User).where(User.email == email.strip().casefold(), User.role == role,
                                       User.active.is_(True), User.deleted.is_(False)))
    if user is None:
        raise ValueError(f"An active {role} account with that email is required in demo mode.")
    return user


def volunteer_login(ngo_id):
    email = f"showcase-pickup-{ngo_id}@foodbridge.demo"
    password = hmac.new(SECRET.encode(), f"foodbridge-showcase-volunteer:{ngo_id}".encode(), hashlib.sha256).hexdigest()[:24]
    return email, password


def sample_donation(db, donor, ngo, volunteer, category, sample, moment):
    stage, label, quantity, servings, lat, lng = sample
    anchor = moment - timedelta(days=2) if stage == "COMPLETED" else moment
    address = Address(city="Mysuru", line="Demo Collection Point, Sample Road, Mysuru (fictional)",
                      postcode="570001", lat=lat, lng=lng)
    db.add(address)
    db.flush()
    row = Donation(
        donor_id=donor.id, address_id=address.id, name=f"Demo · {label}", status=stage,
        category=category, food_type="Vegetarian", quantity=quantity, unit="kg", servings=servings,
        created_at=anchor - timedelta(minutes=35), prepared_at=anchor - timedelta(hours=1),
        pickup_start=anchor - timedelta(minutes=20), pickup_end=anchor + timedelta(hours=5),
        expires_at=anchor + timedelta(hours=6),
        details={
            "description": "Fictional Food Bridge presentation sample for UI testing.",
            "ingredients": "Sample meal ingredients recorded for the demonstration only.",
            "allergens": "Sample shared-kitchen declaration for the demonstration only.",
            "storage": "Demo storage entry", "packaging": "Demo sealed meal boxes", "temperature": "",
            "contact": "Demo pickup contact", "phone": "9000000000",
            "instructions": "Fictional pickup and placeholder phone. Use the copy control during the demo.",
            "sealed": True, "protected_storage": True, "declaration": True,
        },
    )
    db.add(row)
    db.flush()

    timeline = [("AVAILABLE", row.created_at, "Demo donation published.")]
    if stage != "AVAILABLE":
        requested_at = anchor - timedelta(minutes=26)
        timeline.append(("REQUESTED", requested_at, "Demo acceptance request sent."))
        db.add(DonationRequest(donation_id=row.id, ngo_id=ngo.id, created_at=requested_at,
                               status={"REQUESTED": "Pending", "COMPLETED": "Completed"}.get(stage, "Accepted"),
                               message="Showcase request to collect the fictional meal packs."))
    if stage in {"ACCEPTED", "DELIVERED", "COMPLETED"}:
        approved_at = anchor - timedelta(minutes=21)
        signed_at = anchor - timedelta(minutes=19)
        delivered = stage in {"DELIVERED", "COMPLETED"}
        row.ngo_id = ngo.id
        timeline.append(("ACCEPTED", approved_at, "Demo request approved and pickup contact shared."))
        db.add(Agreement(
            donation_id=row.id, reference=f"FB-SHOWCASE-{row.id}", created_at=approved_at,
            donor_at=signed_at if delivered else None, ngo_at=signed_at if delivered else None,
            snapshot={
                "id": row.id, "name": row.name, "donor": display_name(db, donor.id), "ngo": display_name(db, ngo.id),
                "quantity": quantity, "unit": row.unit, "servings": servings, "prepared_at": iso(row.prepared_at),
                "expires_at": iso(row.expires_at), "storage": row.details["storage"], "packaging": row.details["packaging"],
                "allergens": row.details["allergens"], "declaration": True,
                "terms": ["This agreement and pickup are fictional presentation data.",
                          "In an actual handoff, both parties confirm food condition, storage and the pickup window."],
            },
        ))
        if delivered:
            row.pickup_at = anchor - timedelta(minutes=11)
            checklist = {"quantity": quantity, "servings": servings, "sealed": True,
                         "suitable": True, "storage_ok": True, "notes": "Simulated checklist for the presentation."}
            job = Assignment(donation_id=row.id, volunteer_id=volunteer.id, status="Delivered", collection=checklist,
                             delivery={"notes": "Simulated delivery to the demo NGO."})
            db.add(job)
            timeline.extend([
                ("AGREEMENT_CONFIRMED", signed_at, "Demo agreement signed."),
                ("PICKUP_SCHEDULED", anchor - timedelta(minutes=17), "Demo pickup scheduled."),
                ("VOLUNTEER_ASSIGNED", anchor - timedelta(minutes=15), "Demo volunteer assigned."),
                ("PICKED_UP", row.pickup_at, "Simulated pickup and collection checklist recorded."),
                ("DELIVERED", anchor - timedelta(minutes=4), "Simulated delivery to the NGO recorded."),
            ])
            if stage == "COMPLETED":
                row.completed_at, row.received_quantity, row.received_servings = anchor, quantity, servings
                job.delivery = {**job.delivery, "receiving": checklist}
                timeline.append(("COMPLETED", anchor, "Simulated NGO receipt recorded."))
    db.add_all(History(donation_id=row.id, status=status, message=message, created_at=when)
               for status, when, message in timeline)
    return row.id


def seed_showcase(donor_email, ngo_email, *, show_volunteer_login=False):
    require_demo_database()
    with SessionLocal() as db:
        begin_write(db)
        donor = account(db, donor_email, "donor")
        ngo = account(db, ngo_email, "ngo")
        key = f"demo_showcase:{donor.id}:{ngo.id}"
        existing = db.get(Setting, key)
        email, password = volunteer_login(ngo.id)
        helper = db.scalar(select(User).where(User.email == email))
        if helper is not None:
            membership = db.scalar(select(Volunteer).where(Volunteer.user_id == helper.id, Volunteer.ngo_id == ngo.id,
                                                           Volunteer.membership == "Approved"))
            if helper.role != "volunteer" or not helper.active or helper.deleted or membership is None:
                raise ValueError("The showcase volunteer exists but is unavailable for this organization.")
        if show_volunteer_login:
            if existing is None or helper is None or not verify_password(helper, password):
                raise ValueError("The showcase volunteer login is unavailable. Create the showcase first.")
            return {"email": email, "password": password}
        if existing is not None:
            return {"created": False, "donations": existing.value}
        verification = db.scalar(select(NgoVerification.status).where(NgoVerification.ngo_id == ngo.id))
        if verification != "Verified":
            raise ValueError("Verify this demo NGO before creating its showcase donations.")
        if helper is None:
            helper = User(email=email, name="Demo Pickup Volunteer", role="volunteer", password=hasher.hash(password))
            db.add(helper)
            db.flush()
            db.add(Volunteer(user_id=helper.id, ngo_id=ngo.id, membership="Approved"))
        categories = settings(db)["categories"]
        category = "Cooked meals" if "Cooked meals" in categories else categories[0]
        moment = now()
        ids = {sample[0]: sample_donation(db, donor, ngo, helper, category, sample, moment) for sample in SAMPLES}
        db.add(Setting(key=key, value=ids))
        audit(db, None, "demo_showcase_seeded", donor.id, ngo_id=ngo.id, donations=ids)
        db.commit()
        return {"created": True, "donations": ids}
