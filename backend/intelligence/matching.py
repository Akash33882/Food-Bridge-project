from math import asin, cos, radians, sin, sqrt

from sqlalchemy import select

from ..database import now
from ..models import Address, NgoVerification, Organization, Requirement, User, Volunteer
from ..services.common import organization, settings
from ..services.donations import LISTED

def haversine(lat1, lng1, lat2, lng2):
    a, b = radians(lat1), radians(lat2)
    value = sin((b - a) / 2) ** 2 + cos(a) * cos(b) * sin(radians(lng2 - lng1) / 2) ** 2
    return 6371 * 2 * asin(sqrt(min(1, value)))

def dietary_match(preference, food):
    return not preference or preference == food or (preference == "Vegetarian" and food == "Vegan")

def context(db, ngo_id):
    org = organization(db, ngo_id)
    area = db.get(Address, org.address_id) if org and org.address_id else None
    needs = list(db.scalars(select(Requirement).where(Requirement.ngo_id == ngo_id,
                Requirement.status == "Active", Requirement.deadline > now())))
    volunteer = db.scalar(select(Volunteer.id).join(User, User.id == Volunteer.user_id).where(
        Volunteer.ngo_id == ngo_id, Volunteer.membership == "Approved", Volunteer.available.is_(True),
        User.active.is_(True)).limit(1))
    return org, area, needs, bool(volunteer), settings(db)["matching_weights"]

def recommendation(donation, location, ngo_context):
    org, area, needs, has_volunteer, weights = ngo_context
    moment = now()
    if (not org or not location or donation.status not in LISTED or not donation.expires_at
            or donation.expires_at <= moment or donation.pickup_end <= moment or donation.servings > org.capacity):
        return None
    if org.diets and not any(dietary_match(diet, donation.food_type) for diet in org.diets):
        return None
    if org.categories and donation.category not in org.categories:
        return None
    distance = None
    if area and area.lat is not None and location.lat is not None:
        distance = haversine(area.lat, area.lng, location.lat, location.lng)
        if distance > org.service_km:
            return None
    elif area and area.city and area.city.casefold() != location.city.casefold():
        return None
    compatible_need = next((r for r in needs if dietary_match(r.diet, donation.food_type)
                            and (not r.category or r.category == donation.category)
                            and r.city.casefold() == location.city.casefold()
                            and r.deadline >= max(moment, donation.pickup_start)), None)
    remaining_hours = (donation.expires_at - moment).total_seconds() / 3600
    timing = (donation.pickup_end - max(donation.pickup_start, moment)).total_seconds() / 3600
    values = {"distance": 1 - distance / org.service_km if distance is not None else 0.5,
              "expiry": max(0, 1 - remaining_hours / 12), "capacity": 1,
              "compatibility": 1 if compatible_need or not needs else 0.65,
              "pickup": min(1, timing / 2), "volunteer": int(has_volunteer)}
    explanations = ["Within your collection capacity", f"{donation.food_type} food", "Pickup window is open for scheduling"]
    if compatible_need:
        explanations.append(f"Matches your requirement: {compatible_need.title}")
    if has_volunteer:
        explanations.append("An approved volunteer is available")
    return {"score": round(sum(weights[key] * value for key, value in values.items())),
            "distance_km": round(distance, 1) if distance is not None else None, "explanations": explanations}

def alternatives(db, donation, exclude_ngo=None):
    location = db.get(Address, donation.address_id)
    ranked = []
    rows = db.execute(select(Organization.owner_id, Organization.name).join(
        NgoVerification, NgoVerification.ngo_id == Organization.owner_id).join(
        User, User.id == Organization.owner_id).where(NgoVerification.status == "Verified", User.active.is_(True)))
    for ngo_id, name in rows:
        if ngo_id != exclude_ngo:
            score = recommendation(donation, location, context(db, ngo_id))
            if score:
                ranked.append({"organization": name, **score})
    return sorted(ranked, key=lambda row: -row["score"])[:10]
