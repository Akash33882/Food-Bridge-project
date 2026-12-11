from collections import Counter
from datetime import timedelta, timezone

from sqlalchemy import func, or_, select

from ..config import DEMO
from ..database import now
from ..models import Address, Assignment, Donation, NgoVerification, RecyclingRequest, User
from .common import settings
from .donations import EXPIRABLE

IST = timezone(timedelta(hours=5, minutes=30))
PERIODS = {"day": 1, "week": 7, "month": 30, "year": 365, "all": None}

def impact(db, user=None, period="all"):
    current = now()
    since = current - timedelta(days=PERIODS[period]) if PERIODS[period] else None
    query = select(Donation, Address.city).outerjoin(Address, Donation.address_id == Address.id)
    recycling = select(func.coalesce(func.sum(RecyclingRequest.kilograms), 0)).where(RecyclingRequest.status == "Collected")
    if user and user.role == "donor":
        query = query.where(Donation.donor_id == user.id)
        recycling = recycling.where(RecyclingRequest.donor_id == user.id)
    elif user and user.role == "ngo":
        query = query.where(Donation.ngo_id == user.id)
    elif user and user.role == "volunteer":
        query = query.where(Donation.id.in_(select(Assignment.donation_id).where(
            Assignment.volunteer_id == user.id, Assignment.status.in_(("Collected", "Delivered", "Accepted", "Pending")))))
    if since:
        query = query.where(or_(Donation.created_at >= since, Donation.completed_at >= since))
        recycling = recycling.where(RecyclingRequest.completed_at >= since)
    counts, months, categories, cities = Counter(), Counter(), Counter(), Counter()
    meals = kilos = 0
    orgs = set()
    for row, city in db.execute(query):
        if not since or row.created_at >= since:
            status = "EXPIRED" if row.status in EXPIRABLE and row.expires_at <= current else row.status
            if status != "DRAFT":
                counts[status] += 1
        if row.status == "COMPLETED" and row.completed_at and (not since or row.completed_at >= since):
            meals += row.received_servings or 0
            kilos += (row.received_quantity or 0) if row.unit == "kg" else 0
            months[(row.completed_at + IST.utcoffset(None)).strftime("%Y-%m")] += 1
            categories[row.category] += 1
            cities[city or "Unspecified"] += 1
            orgs.add(row.ngo_id)
    active = sum(counts[key] for key in EXPIRABLE | {"PICKED_UP", "DELIVERED"})
    factor = settings(db)["co2_factor"]
    total = sum(counts.values())
    completed = sum(months.values())
    rate = round(100 * counts["COMPLETED"] / max(1, total), 1)
    return {"demo": DEMO, "total": total, "completed": completed, "active": active,
            "cancelled": counts["CANCELLED"], "expired": counts["EXPIRED"], "kilograms": round(kilos, 2),
            "estimated_meals": meals, "estimated_co2_kg": round(kilos * factor, 2), "co2_factor": factor,
            "participating_ngos": len(orgs), "completion_rate": rate, "volunteer_contributions": completed,
            "recycling_kg": db.scalar(recycling) if user and user.role in {"donor", "admin"} else 0,
            "months": dict(sorted(months.items())), "categories": dict(categories), "cities": dict(cities)}
