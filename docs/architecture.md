# Project and architecture

## Problem and objectives

Donors can have suitable surplus food with a short collection window. Receiving organizations need usable food with known ingredients, handling requirements and pickup details. Food Bridge coordinates those decisions and preserves a traceable record of the handoff. It supports SDG 2 (Zero Hunger), SDG 12 (Responsible Consumption and Production) and SDG 13 (Climate Action).

The local system covers registration, verified organization membership, donations, requirements, assignment and verification, complaints, recycling and impact. All roles share one versioned API. Quantities are allocated as whole listings. An organization that can handle less food may ask a donor to list separate portions before requests begin.

## Requirements specification

| Actor | Primary tasks | Authorization |
| --- | --- | --- |
| Donor | Manage drafts, publish surplus, decide requests, sign, issue a pickup code, track receipts, request recycling | Own listings and authorized transaction records |
| NGO | Submit documents, discover food, publish needs, request food, sign, schedule pickup, invite and assign volunteers, confirm delivery | Verified status required for claims and operational actions |
| Volunteer | Respond to an invitation, manage availability, accept assigned work, verify pickup, record delivery | Current approved NGO membership and an assigned job |
| Administrator | Review accounts, private documents, food safety cases, reports and settings, generate database backups | Locally provisioned administrator role |

Nonfunctional requirements include responsive keyboard-accessible pages, shared local data, private document storage, role checks at the API layer, readable status history, controlled state changes, and a list fallback when external maps are unavailable.

## System architecture

```mermaid
flowchart LR
    Browser[Web browser] --> HTTP[FastAPI static interface and REST API]
    Android[Java Android WebView] --> HTTP
    Desktop[JavaFX Windows WebView] --> HTTP
    HTTP --> Auth[Authorization and validation]
    Auth --> Workflow[Workflow and matching services]
    Workflow --> SQLite[(SQLite with SQLAlchemy)]
    Workflow --> Files[(Private local file storage)]
    SQLite --> Events[WebSocket and polling notifications]
    Events --> Browser
    Events --> Android
    Events --> Desktop
```

## Use cases

```mermaid
flowchart LR
    Donor((Donor)) --> Listing[Create a draft and publish food]
    Donor --> Review[Review requests and accept an NGO]
    Donor --> Sign[Sign agreement]
    Donor --> OTP[Issue pickup code]
    NGO((NGO)) --> Verify[Submit organization verification]
    NGO --> Discovery[Discover and request food]
    NGO --> Sign
    NGO --> Schedule[Schedule pickup and assign a volunteer]
    NGO --> Confirm[Confirm receipt or report unsafe food]
    Volunteer((Volunteer)) --> Invitation[Respond to invitation]
    Volunteer --> Pickup[Verify pickup and record delivery]
    Admin((Administrator)) --> Verify
    Admin --> Cases[Review cases and monitor platform]
    Donor --> Waste[Arrange separate organic waste collection]
```

## Data flow

```mermaid
flowchart LR
    D[Donor] -->|Food details and handling declaration| API[Donation API]
    N[Verified NGO] -->|Request, signature and schedule| API
    V[Assigned volunteer] -->|Code and collection checklist| API
    API -->|Validated state change| DB[(Donation and status records)]
    DB -->|Approved parties only| Address[Exact pickup details and signed agreement]
    DB -->|Confirmed receipt| Analytics[Impact, reports and certificates]
    API -->|Expiry and handoff events| Notice[(Notifications and audit)]
    D -->|Inedible organic waste details| Recycling[(Recycling partner requests)]
```

The normal lifecycle is `DRAFT → AVAILABLE → REQUESTED → ACCEPTED → AGREEMENT_CONFIRMED → PICKUP_SCHEDULED → VOLUNTEER_ASSIGNED → PICKED_UP → DELIVERED → COMPLETED`. Expiry, cancellation, rejection and dispute are explicit outcomes. A released allocation returns to available or requested status while its expiry and collection window permit. Other accepted participants cannot collect the same listing.

## ER diagram

```mermaid
erDiagram
    ROLE ||--o{ USER : classifies
    USER ||--o| ORGANIZATION : owns
    USER ||--o| NGO_VERIFICATION : submits
    USER ||--o| VOLUNTEER : registers
    ADDRESS ||--o{ DONATION : locates
    USER ||--o{ DONATION : lists
    DONATION ||--o{ DONATION_REQUEST : receives
    DONATION ||--o{ DONATION_AGREEMENT : preserves
    DONATION ||--o{ PICKUP_ASSIGNMENT : schedules
    PICKUP_ASSIGNMENT ||--o{ VERIFICATION_CREDENTIAL : issues
    DONATION ||--o{ DONATION_STATUS_HISTORY : records
    DONATION ||--o{ DONATION_IMAGE : contains
    USER ||--o{ FOOD_REQUIREMENT : posts
    USER ||--o{ NOTIFICATION : receives
    DONATION ||--o{ FOOD_SAFETY_REPORT : concerns
    DONATION ||--o{ RATING : receives
    RATING ||--o| REVIEW : describes
    USER ||--o{ COMPLAINT : files
    RECYCLER ||--o{ RECYCLING_REQUEST : collects
    USER ||--o{ REFRESH_TOKEN : authorizes
    USER ||--o{ PASSWORD_RESET : requests
    USER ||--o{ AUDIT_LOG : performs
```

### Database schema overview

| Table group | Important fields and constraints |
| --- | --- |
| `roles`, `users` | Role name key, unique email, password hash, activation, consent and preferences |
| `organizations`, `ngo_verifications`, `volunteers`, `addresses` | Unique owner or participant, service area, capacity, document reference, status and membership |
| `donations`, `donation_images`, `donation_status_history` | Donor, allocated NGO, address, quantity, serving count, expiry, indexed status, protected image key and actor |
| `donation_requests`, `donation_agreements` | Unique donation/NGO request pair, unique agreement reference, immutable snapshot, signature times and void marker |
| `pickup_assignments`, `verification_credentials` | Volunteer, status, checklists, code digest, attempt count, validity and consumption |
| `food_requirements`, `notifications` | Deadlines, preferences, urgency, unread state and recipient |
| `food_safety_reports`, `complaints`, `ratings`, `reviews` | Reporter, resolution, one rating per author/target/donation, optional review and moderation |
| `recyclers`, `recycling_requests` | Waste partner, facility type, kilograms, schedule and separate lifecycle |
| `refresh_tokens`, `password_resets`, `audit_logs`, `system_settings` | Digests, expiry, token rotation, security events and configurable platform values |

SQLAlchemy models live in `backend/models/`. The first migration uses SQLite `user_version` and creates the schema transactionally. Connections enable foreign keys, WAL and a busy timeout. Mutations use `BEGIN IMMEDIATE` so two requests cannot both reserve or consume the same donation or pickup credential.

## Matching and impact

Matching uses Haversine distance and rule-based scoring. It filters closed pickup windows, expired listings, dietary conflicts and allocations beyond the configured collection capacity or radius. When coordinates are absent, it falls back to the configured city. The default weights are distance 25, urgency 25, capacity 20, compatibility 15, pickup window 10 and volunteer availability 5. The administrator can adjust these values as long as they total 100.

Only verified receipts contribute meals and rescued kilograms. Confirmed servings represent estimated meals. Confirmed quantities with a kilogram unit contribute directly to weight. Other units are excluded from weight totals. Estimated avoided emissions multiply rescued kilograms by the configurable demo factor of 2.5 kg CO₂e/kg. Treat that number as a planning estimate and calibrate it with suitable local lifecycle evidence before external reporting. Completion rate is the share of non-draft listings created in the period that reached completed status. Period receipt totals use the completion date, including receipts from earlier-created listings.
