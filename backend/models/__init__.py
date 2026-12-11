from datetime import datetime
from typing import Any

from sqlalchemy import JSON, ForeignKey, Index, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from ..database import Base, now

class Created:
    id: Mapped[int] = mapped_column(primary_key=True)
    created_at: Mapped[datetime] = mapped_column(default=now)

class Updated(Created):
    updated_at: Mapped[datetime] = mapped_column(default=now, onupdate=now)

class Role(Base):
    __tablename__ = "roles"
    name: Mapped[str] = mapped_column(String(20), primary_key=True)

class User(Updated, Base):
    __tablename__ = "users"
    email: Mapped[str] = mapped_column(String(254), unique=True)
    name: Mapped[str]
    password: Mapped[str]
    role: Mapped[str] = mapped_column(ForeignKey("roles.name"), index=True)
    phone: Mapped[str] = mapped_column(default="")
    active: Mapped[bool] = mapped_column(default=True)
    deleted: Mapped[bool] = mapped_column(default=False)
    consent: Mapped[bool] = mapped_column(default=True)
    notifications: Mapped[bool] = mapped_column(default=True)
    language: Mapped[str] = mapped_column(default="en")

class Address(Created, Base):
    __tablename__ = "addresses"
    city: Mapped[str]
    line: Mapped[str] = mapped_column(default="")
    postcode: Mapped[str] = mapped_column(default="")
    lat: Mapped[float | None]
    lng: Mapped[float | None]

class Organization(Updated, Base):
    __tablename__ = "organizations"
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id"), unique=True)
    name: Mapped[str]
    address_id: Mapped[int | None] = mapped_column(ForeignKey("addresses.id"))
    capacity: Mapped[int] = mapped_column(default=100)
    service_km: Mapped[int] = mapped_column(default=20)
    diets: Mapped[list] = mapped_column(JSON, default=list)
    categories: Mapped[list] = mapped_column(JSON, default=list)

class NgoVerification(Updated, Base):
    __tablename__ = "ngo_verifications"
    ngo_id: Mapped[int] = mapped_column(ForeignKey("users.id"), unique=True)
    status: Mapped[str] = mapped_column(String(20), default="Pending", index=True)
    document: Mapped[str | None]
    media_type: Mapped[str | None]
    reviewed_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    notes: Mapped[str] = mapped_column(default="")

class Volunteer(Updated, Base):
    __tablename__ = "volunteers"
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), unique=True)
    ngo_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), index=True)
    membership: Mapped[str] = mapped_column(default="Unassigned")
    available: Mapped[bool] = mapped_column(default=True)

class Donation(Updated, Base):
    __tablename__ = "donations"
    donor_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    ngo_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), index=True)
    address_id: Mapped[int | None] = mapped_column(ForeignKey("addresses.id"))
    status: Mapped[str] = mapped_column(String(30), default="DRAFT")
    name: Mapped[str] = mapped_column(default="")
    category: Mapped[str] = mapped_column(default="")
    food_type: Mapped[str] = mapped_column(default="")
    quantity: Mapped[float] = mapped_column(default=0)
    unit: Mapped[str] = mapped_column(default="kg")
    servings: Mapped[int] = mapped_column(default=0)
    prepared_at: Mapped[datetime | None]
    expires_at: Mapped[datetime | None]
    pickup_start: Mapped[datetime | None]
    pickup_end: Mapped[datetime | None]
    pickup_at: Mapped[datetime | None]
    completed_at: Mapped[datetime | None] = mapped_column(index=True)
    details: Mapped[dict] = mapped_column(JSON, default=dict)
    received_quantity: Mapped[float | None]
    received_servings: Mapped[int | None]
    reminders: Mapped[dict] = mapped_column(JSON, default=dict)
    __table_args__ = (Index("ix_donation_discovery", "status", "expires_at"),)

class DonationImage(Created, Base):
    __tablename__ = "donation_images"
    donation_id: Mapped[int] = mapped_column(ForeignKey("donations.id"), index=True)
    filename: Mapped[str] = mapped_column(unique=True)
    media_type: Mapped[str]

class DonationRequest(Updated, Base):
    __tablename__ = "donation_requests"
    donation_id: Mapped[int] = mapped_column(ForeignKey("donations.id"), index=True)
    ngo_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    status: Mapped[str] = mapped_column(default="Pending")
    message: Mapped[str] = mapped_column(default="")
    __table_args__ = (UniqueConstraint("donation_id", "ngo_id"),)

class Agreement(Updated, Base):
    __tablename__ = "donation_agreements"
    donation_id: Mapped[int] = mapped_column(ForeignKey("donations.id"), index=True)
    reference: Mapped[str] = mapped_column(unique=True)
    snapshot: Mapped[dict] = mapped_column(JSON)
    donor_at: Mapped[datetime | None]
    ngo_at: Mapped[datetime | None]
    voided_at: Mapped[datetime | None]

class Assignment(Updated, Base):
    __tablename__ = "pickup_assignments"
    donation_id: Mapped[int] = mapped_column(ForeignKey("donations.id"), index=True)
    volunteer_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    status: Mapped[str] = mapped_column(default="Pending")
    collection: Mapped[dict] = mapped_column(JSON, default=dict)
    delivery: Mapped[dict] = mapped_column(JSON, default=dict)

class Credential(Created, Base):
    __tablename__ = "verification_credentials"
    assignment_id: Mapped[int] = mapped_column(ForeignKey("pickup_assignments.id"), index=True)
    digest: Mapped[str]
    expires_at: Mapped[datetime]
    attempts: Mapped[int] = mapped_column(default=0)
    used_at: Mapped[datetime | None]
    invalidated: Mapped[bool] = mapped_column(default=False)

class History(Created, Base):
    __tablename__ = "donation_status_history"
    donation_id: Mapped[int] = mapped_column(ForeignKey("donations.id"), index=True)
    actor_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    status: Mapped[str]
    message: Mapped[str]

class Requirement(Updated, Base):
    __tablename__ = "food_requirements"
    ngo_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    title: Mapped[str]
    servings: Mapped[int]
    category: Mapped[str]
    diet: Mapped[str]
    city: Mapped[str]
    deadline: Mapped[datetime] = mapped_column(index=True)
    urgency: Mapped[str]
    status: Mapped[str] = mapped_column(default="Active")
    notes: Mapped[str]

class Notification(Created, Base):
    __tablename__ = "notifications"
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    code: Mapped[str]
    message: Mapped[str]
    donation_id: Mapped[int | None] = mapped_column(ForeignKey("donations.id"))
    read_at: Mapped[datetime | None]

class Complaint(Updated, Base):
    __tablename__ = "complaints"
    author_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    donation_id: Mapped[int | None] = mapped_column(ForeignKey("donations.id"))
    review_id: Mapped[int | None] = mapped_column(ForeignKey("reviews.id"))
    subject: Mapped[str]
    message: Mapped[str]
    status: Mapped[str] = mapped_column(default="Open")
    resolution: Mapped[str] = mapped_column(default="")

class SafetyReport(Updated, Base):
    __tablename__ = "food_safety_reports"
    donation_id: Mapped[int] = mapped_column(ForeignKey("donations.id"), index=True)
    reporter_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    reason: Mapped[str]
    status: Mapped[str] = mapped_column(default="Open")
    resolution: Mapped[str] = mapped_column(default="")

class Rating(Created, Base):
    __tablename__ = "ratings"
    donation_id: Mapped[int] = mapped_column(ForeignKey("donations.id"), index=True)
    author_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    target_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    stars: Mapped[int]
    __table_args__ = (UniqueConstraint("donation_id", "author_id", "target_id"),)

class Review(Created, Base):
    __tablename__ = "reviews"
    rating_id: Mapped[int] = mapped_column(ForeignKey("ratings.id"), unique=True)
    comment: Mapped[str]
    hidden: Mapped[bool] = mapped_column(default=False)

class Recycler(Updated, Base):
    __tablename__ = "recyclers"
    name: Mapped[str]
    kind: Mapped[str]
    city: Mapped[str]
    contact: Mapped[str]
    active: Mapped[bool] = mapped_column(default=True)

class RecyclingRequest(Updated, Base):
    __tablename__ = "recycling_requests"
    donor_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    recycler_id: Mapped[int] = mapped_column(ForeignKey("recyclers.id"))
    description: Mapped[str]
    kilograms: Mapped[float]
    status: Mapped[str] = mapped_column(default="Requested")
    scheduled_at: Mapped[datetime | None]
    completed_at: Mapped[datetime | None]

class RefreshToken(Created, Base):
    __tablename__ = "refresh_tokens"
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    digest: Mapped[str] = mapped_column(unique=True)
    expires_at: Mapped[datetime]
    revoked_at: Mapped[datetime | None]
    replaced_by: Mapped[int | None] = mapped_column(ForeignKey("refresh_tokens.id"))

class PasswordReset(Created, Base):
    __tablename__ = "password_resets"
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    digest: Mapped[str] = mapped_column(unique=True)
    expires_at: Mapped[datetime]
    used_at: Mapped[datetime | None]

class Audit(Created, Base):
    __tablename__ = "audit_logs"
    actor_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), index=True)
    action: Mapped[str] = mapped_column(index=True)
    subject: Mapped[str]
    details: Mapped[dict] = mapped_column(JSON, default=dict)

class Setting(Base):
    __tablename__ = "system_settings"
    key: Mapped[str] = mapped_column(primary_key=True)
    value: Mapped[Any] = mapped_column(JSON)
