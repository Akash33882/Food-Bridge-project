import hashlib
import hmac
from datetime import timedelta

from sqlalchemy import select

from backend.config import DEMO, DEMO_ACCESS_KEY, ON_RENDER, SECRET
from backend.database import SessionLocal, begin_write, now
from backend.models import (Address, Agreement, Assignment, Donation, DonationRequest, History,
                            NgoVerification, Organization, Recycler, Requirement, User, Volunteer)
from backend.security.auth import hasher, revoke_all, verify_password
from backend.services.donations import transition

def credentials(access_key=None):
    key = (access_key or DEMO_ACCESS_KEY or SECRET).encode()
    return {role: {"email": f"{role}@foodbridge.demo",
                   "password": hmac.new(key, f"foodbridge-demo:{role}".encode(), hashlib.sha256).hexdigest()[:24]}
            for role in ("donor", "ngo", "volunteer", "admin")}

def seed():
    if not DEMO:
        raise RuntimeError("Demo rows can only be created with FB_DEMO=1.")
    with SessionLocal() as db:
        begin_write(db)
        accounts = credentials()
        if db.scalar(select(User.id).where(User.email == "donor@foodbridge.demo")):
            for entry in accounts.values():
                user = db.scalar(select(User).where(User.email == entry["email"]))
                if user and not verify_password(user, entry["password"]):
                    user.password = hasher.hash(entry["password"])
                    revoke_all(db, user.id)
            db.commit()
            return False
        users = {}
        for role, name in {"donor":"Anika Rao", "ngo":"Kiran Shetty", "volunteer":"Meera Nayak", "admin":"Demo Operator"}.items():
            email = accounts[role]["email"]
            password = accounts[role]["password"]
            user = User(name=name, email=email, role=role, password=hasher.hash(password))
            db.add(user)
            users[role] = user
        db.flush()
        donor, ngo, volunteer, admin = [users[key] for key in ("donor","ngo","volunteer","admin")]
        org_address = Address(city="Mysuru", lat=12.304, lng=76.654)
        db.add(org_address)
        db.flush()
        db.add_all([Organization(owner_id=donor.id, name="Mysuru Community Kitchen"),
                    Organization(owner_id=ngo.id, name="Namma Food Collective", address_id=org_address.id,
                                 capacity=200, service_km=35),
                    NgoVerification(ngo_id=ngo.id, status="Verified", reviewed_by=admin.id, notes="Fictional demo organization."),
                    Volunteer(user_id=volunteer.id, ngo_id=ngo.id, membership="Approved"),
                    Recycler(name="Mysuru Soil Collective (demo)", kind="Composting", city="Mysuru", contact="soil@foodbridge.demo"),
                    Recycler(name="Bengaluru Bio Loop (demo)", kind="Biogas", city="Bengaluru", contact="bio@foodbridge.demo")])
        moment = now()
        db.add(Requirement(ngo_id=ngo.id, title="Vegetarian meals for the evening kitchen", servings=55,
                           category="Cooked meals", diet="Vegetarian", city="Mysuru",
                           deadline=moment + timedelta(hours=8), urgency="Urgent", notes="Packaged meals preferred."))
        records = [
            ("Lemon rice & vegetable palya", "Mysuru", 12.307, 76.645, 55, 18, 4, "AVAILABLE"),
            ("Fresh bakery bread", "Bengaluru", 12.973, 77.599, 40, 12, .75, "AVAILABLE"),
            ("Millet lunch boxes", "Mysuru", 12.301, 76.662, 32, 10, 5, "REQUESTED"),
            ("Vegetable pulao meal packs", "Mysuru", 12.301, 76.659, 48, 14, 5, "VOLUNTEER_ASSIGNED"),
            ("Vegetable khichdi bowls", "Mysuru", 12.311, 76.650, 72, 24, 5, "COMPLETED"),
            ("Chapati and dal meals", "Bengaluru", 12.981, 77.608, 104, 36, 7, "COMPLETED"),
            ("Mixed vegetable meal boxes", "Mysuru", 12.298, 76.650, 52, 18, 6, "COMPLETED"),
        ]
        for index, (name, city, lat, lng, servings, kg, hours, stage) in enumerate(records):
            addr = Address(city=city, line="Demo collection point, 1 Sample Road", lat=lat, lng=lng)
            db.add(addr)
            db.flush()
            reference_time = moment - timedelta(days=index * 13) if stage == "COMPLETED" else moment
            row = Donation(donor_id=donor.id, address_id=addr.id, status="AVAILABLE", name=name,
                category="Bakery" if index == 1 else "Cooked meals", food_type="Vegetarian", quantity=kg, unit="kg",
                servings=servings, prepared_at=reference_time - timedelta(hours=2),
                expires_at=reference_time + timedelta(hours=hours),
                pickup_start=reference_time - timedelta(minutes=15),
                pickup_end=reference_time + timedelta(hours=hours, minutes=-5),
                created_at=reference_time - timedelta(minutes=30),
                details={"description":"Fictional demonstration listing. Individually packed portions.",
                         "ingredients":"Wheat flour, yeast and salt" if index == 1 else "Rice, vegetables, oil and spices",
                         "allergens":"Wheat (gluten)" if index == 1 else "Prepared in a shared kitchen",
                         "storage":"Covered in the kitchen’s designated storage area", "packaging":"Sealed food-grade boxes",
                         "contact":"Anika Rao", "phone":"0000000000" if ON_RENDER else "9876543210",
                         "instructions":"Use the kitchen side entrance.",
                         "sealed":True,"protected_storage":True,"declaration":True,"temperature":""})
            db.add(row)
            db.flush()
            db.add(History(donation_id=row.id, actor_id=donor.id, status="AVAILABLE", message="Food donation published.", created_at=row.created_at))
            if stage == "AVAILABLE":
                continue
            db.add(DonationRequest(donation_id=row.id,ngo_id=ngo.id,status="Pending" if stage=="REQUESTED" else "Completed" if stage=="COMPLETED" else "Accepted",message="The community kitchen can collect these portions."))
            if stage == "REQUESTED":
                transition(db,row,"REQUESTED",ngo,"An organization requested the donation.")
                continue
            row.ngo_id, row.pickup_at = ngo.id, reference_time
            agreement = Agreement(donation_id=row.id, reference="FB-DEMO-"+str(index),
                donor_at=reference_time,ngo_at=reference_time, snapshot={"id":row.id,"name":name,
                    "donor":"Mysuru Community Kitchen","ngo":"Namma Food Collective","quantity":kg,
                    "unit":"kg","servings":servings,"prepared_at":row.prepared_at.isoformat()+"Z",
                    "expires_at":row.expires_at.isoformat()+"Z","storage":row.details["storage"],
                    "packaging":row.details["packaging"],"allergens":row.details["allergens"],"declaration":True,
                    "terms":["The donor declares the recorded condition and storage details.",
                             "Both parties will maintain suitable handling and storage."]})
            db.add(agreement)
            collected = {"quantity":kg,"servings":servings,"sealed":True,"suitable":True,"storage_ok":True,"notes":""}
            db.add(Assignment(donation_id=row.id,volunteer_id=volunteer.id,status="Delivered" if stage=="COMPLETED" else "Pending",
                              collection=collected if stage=="COMPLETED" else {}))
            intermediate = [("REQUESTED",ngo),("ACCEPTED",donor),("AGREEMENT_CONFIRMED",ngo),
                            ("PICKUP_SCHEDULED",ngo),("VOLUNTEER_ASSIGNED",ngo)]
            if stage == "COMPLETED":
                row.completed_at, row.received_quantity, row.received_servings = reference_time,kg,servings
                intermediate.extend((("PICKED_UP",volunteer),("DELIVERED",volunteer),("COMPLETED",ngo)))
            for offset,(status,actor) in enumerate(intermediate):
                db.add(History(donation_id=row.id,actor_id=actor.id,status=status,
                               message=status.replace("_"," ").capitalize()+".",
                               created_at=reference_time - timedelta(minutes=len(intermediate)-offset-1)))
            row.status = stage
        db.commit()
    return True
