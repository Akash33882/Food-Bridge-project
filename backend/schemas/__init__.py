import re
from datetime import UTC, datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

Text = Annotated[str, Field(max_length=120)]
Notes = Annotated[str, Field(max_length=2000)]
Diet = Literal["Vegetarian", "Non-vegetarian", "Vegan"]
Role = Literal["donor", "ngo", "volunteer"]
Password = Annotated[str, Field(min_length=12, max_length=128)]
Phone = Annotated[str, Field(pattern=r"^(?:\+91[ -]?)?[6-9][0-9]{9}$|^$")]
EMAIL = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")

class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, allow_inf_nan=False)

    @field_validator("*", mode="after")
    @classmethod
    def normalize_datetime(cls, value):
        if isinstance(value, datetime):
            if value.tzinfo is None:
                raise ValueError("Include a time zone with timestamps.")
            return value.astimezone(UTC).replace(tzinfo=None)
        return value

class Login(Input):
    email: Annotated[str, Field(max_length=254)]
    password: Annotated[str, Field(min_length=1, max_length=128)]

    @field_validator("email")
    @classmethod
    def valid_email(cls, value):
        if not EMAIL.fullmatch(value):
            raise ValueError("Enter a valid email address.")
        return value.casefold()

    @field_validator("password", mode="before")
    @classmethod
    def exact_password(cls, value):
        if isinstance(value, str) and value != value.strip():
            raise ValueError("Remove leading or trailing spaces from the password.")
        return value

class Register(Login):
    password: Password
    name: Annotated[str, Field(min_length=2, max_length=120)]
    role: Role
    organization: Text = ""
    consent: Literal[True]

    @model_validator(mode="after")
    def ngo_name(self):
        if self.role == "ngo" and not self.organization:
            raise ValueError("Enter the organization name.")
        return self

class ResetRequest(Input):
    email: Annotated[str, Field(max_length=254)]

    @field_validator("email")
    @classmethod
    def valid_email(cls, value):
        return Login.valid_email(value)

class Reset(Input):
    token: Annotated[str, Field(min_length=32, max_length=128)]
    password: Password

    @field_validator("password", mode="before")
    @classmethod
    def exact_password(cls, value):
        return Login.exact_password(value)

class PasswordCheck(Input):
    password: Annotated[str, Field(min_length=1, max_length=128)]

class Profile(Input):
    name: Annotated[str, Field(min_length=2, max_length=120)]
    phone: Phone = ""
    organization: Text = ""
    city: Text = ""
    lat: float | None = Field(None, ge=-90, le=90)
    lng: float | None = Field(None, ge=-180, le=180)
    capacity: int = Field(100, ge=1, le=100000)
    service_km: int = Field(20, ge=1, le=1000)
    diets: list[Diet] = Field(default_factory=list, max_length=3)
    categories: list[Text] = Field(default_factory=list, max_length=20)
    notifications: bool = True
    language: Literal["en", "kn", "hi"] = "en"

    @model_validator(mode="after")
    def coordinate_pair(self):
        if (self.lat is None) != (self.lng is None):
            raise ValueError("Provide both latitude and longitude.")
        return self

class DonationInput(Input):
    name: Text = ""
    description: Notes = ""
    category: Text = ""
    food_type: Diet | Literal[""] = ""
    quantity: float = Field(0, ge=0, le=100000)
    unit: Literal["kg", "trays", "boxes", "items", "litres"] = "kg"
    servings: int = Field(0, ge=0, le=100000)
    prepared_at: datetime | None = None
    expires_at: datetime | None = None
    ingredients: Notes = ""
    allergens: Notes = ""
    storage: Notes = ""
    packaging: Notes = ""
    temperature: Annotated[str, Field(max_length=60)] = ""
    city: Text = ""
    address: Annotated[str, Field(max_length=500)] = ""
    postcode: Annotated[str, Field(pattern=r"^(?:[1-9][0-9]{5})?$")] = ""
    lat: float | None = Field(None, ge=-90, le=90)
    lng: float | None = Field(None, ge=-180, le=180)
    pickup_start: datetime | None = None
    pickup_end: datetime | None = None
    contact: Text = ""
    phone: Phone = ""
    instructions: Notes = ""
    sealed: bool = False
    protected_storage: bool = False
    declaration: bool = False
    accepted_safety_policy_version: Annotated[str, Field(max_length=32)] | None = None
    publish: bool = False

    @model_validator(mode="after")
    def coordinate_pair(self):
        if (self.lat is None) != (self.lng is None):
            raise ValueError("Provide both latitude and longitude.")
        return self

class RequestInput(Input):
    message: Notes = ""

class Decision(Input):
    action: Literal["accept", "reject", "cancel"]
    reason: Notes = ""

class AgreementInput(Input):
    accept: Literal[True]
    reference: Annotated[str, Field(min_length=8, max_length=40)]

class Schedule(Input):
    pickup_at: datetime

class Assign(Input):
    volunteer_id: int = Field(gt=0)

class Otp(Input):
    code: Annotated[str, Field(pattern=r"^[0-9]{6}$")]

class Condition(Input):
    sealed: Literal[True]
    suitable: Literal[True]
    storage_ok: Literal[True]
    quantity: float = Field(gt=0, le=100000)
    servings: int = Field(gt=0, le=100000)
    notes: Notes = ""

class Reason(Input):
    reason: Annotated[str, Field(min_length=3, max_length=2000)]

class RequirementInput(Input):
    title: Annotated[str, Field(min_length=2, max_length=120)]
    servings: int = Field(gt=0, le=100000)
    category: Text = ""
    diet: Diet | Literal[""] = ""
    city: Annotated[str, Field(min_length=2, max_length=120)]
    deadline: datetime
    urgency: Literal["Routine", "Urgent", "Critical"] = "Routine"
    notes: Notes = ""

class RequirementStatus(Input):
    status: Literal["Fulfilled", "Cancelled"]

class Invitation(Input):
    email: Annotated[str, Field(max_length=254)]

class Availability(Input):
    available: bool

class Membership(Input):
    action: Literal["accept", "reject", "remove"]

class Verification(Input):
    status: Literal["Pending", "Verified", "Rejected", "Suspended"]
    notes: Notes = ""

class AccountStatus(Input):
    active: bool

class ComplaintInput(Input):
    subject: Annotated[str, Field(min_length=3, max_length=120)]
    message: Annotated[str, Field(min_length=3, max_length=2000)]
    donation_id: int | None = Field(None, gt=0)
    review_id: int | None = Field(None, gt=0)
    dispute: bool = False

class Resolution(Input):
    status: Literal["Open", "Investigating", "Resolved", "Dismissed"]
    resolution: Notes = ""
    hide_review: bool = False

class ReviewInput(Input):
    target_id: int = Field(gt=0)
    stars: int = Field(ge=1, le=5)
    comment: Notes = ""

class RecyclerInput(Input):
    name: Annotated[str, Field(min_length=2, max_length=120)]
    kind: Literal["Composting", "Organic collection", "Biogas"]
    city: Annotated[str, Field(min_length=2, max_length=120)]
    contact: Annotated[str, Field(min_length=2, max_length=120)]
    active: bool = True

class RecyclingInput(Input):
    recycler_id: int = Field(gt=0)
    description: Annotated[str, Field(min_length=3, max_length=2000)]
    kilograms: float = Field(gt=0, le=100000)

class RecyclingUpdate(Input):
    status: Literal["Scheduled", "Collected", "Cancelled"]
    scheduled_at: datetime | None = None

class PlatformSettings(Input):
    categories: list[Annotated[str, Field(min_length=2, max_length=120)]] = Field(min_length=1, max_length=30)
    matching_weights: dict[str, int]
    co2_factor: float = Field(ge=0, le=100)
    announcement: Notes = ""
    expiry_warning_minutes: int = Field(30, ge=5, le=1440)
