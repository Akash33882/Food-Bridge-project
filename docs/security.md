# Security, limitations and future work

## Security controls

- Argon2id password hashing applies to all roles. The API excludes public administrator registration. Local setup generates a random key for JWT signing and one-time pickup code hashing.
- Signed access tokens expire after 15 minutes. An opaque, hashed refresh token expires within seven days and rotates when used. Logout, account suspension and password recovery revoke applicable sessions.
- The same-origin application uses HttpOnly, SameSite=Strict cookies, a strict Host check, an anti-CSRF header and cross-origin request rejection. Configure `FB_PUBLIC_URL` to match the served origin and set `FB_COOKIE_SECURE=1` for HTTPS. No third-party frontend CDN is needed at runtime.
- Request validation uses Pydantic. SQLAlchemy builds parameterized database queries. Browser content uses escaped dynamic text and a Content Security Policy. Auth and mutation rate limits apply per client address and process.
- Uploads are size-limited and private. Food images are decoded and re-encoded, stripping metadata. PDF verification documents are downloaded as attachments. NGO documents, pickup details, and reports require their respective authorization checks. Discovered locations use approximate coordinates.
- Pickup credentials are random, short-lived, digest-only and limited to five attempts. Only an approved assigned volunteer can submit verification along with the collection checklist. Credentials are consumed inside the same transaction as the pickup transition.
- Account deletion removes or anonymizes the live profile and exact donor pickup contact fields after active transactions are resolved. Previously signed agreement text, case records, historic documents in backups and audit history follow an operator-managed retention policy.

## Food safety

Project workflows prompt the donor to enter preparation, expiry, ingredients, allergens, storage and packaging, and record condition at pickup and receipt. Donors and recipients can report unsafe food. Expired or rejected food is excluded from edible distribution. Organic recycling uses its own records.

Food Bridge facilitates handoffs and does not independently certify food safety. Account verification and contribution recognition do not certify individual donations. Review licensing, hygiene, recording, transport, storage, labeling and retention procedures with a qualified local specialist before real use. The Indian FSSAI published relevant requirements in the [Food Safety and Standards (Recovery and Distribution of Surplus Food) Regulations, 2019](https://www.fssai.gov.in/upload/uploadfiles/files/Gazette_Notification_Surplus_Food_06_08_2019.pdf#page=6).

## Known boundaries

- Whole listings are allocated to a single NGO. Partial allocation, route optimization and QR verification are future work. The primary verification method is an in-person six-digit code.
- The local system uses one SQLite database with a serialized write path. It targets a small number of concurrent users. Rate limiting is in-process.
- Map tiles and external navigation require internet. Native background push is outside the local design. Android update notices are foreground-only and permission-dependent.
- Translation dictionaries cover core screens and common messages in Kannada and Hindi. Some detailed copy, dynamic server messages and Swagger fields fall back to English. User-entered text stays in its original language.
- Self-service password recovery requires SMTP configuration. A local operator can issue a private reset link after verifying ownership. No recovery secret is returned by the public recovery API.
- SQLite backup includes data and agreement snapshots. A complete restore also needs the corresponding private uploads. Downloadable receipts are plain text and agreements are printable from the interface.
- Uploaded verification PDFs are kept private and treated as attachments. The local app does not provide antivirus scanning or an automated regulatory check.

## Future enhancements

Add formal retention and media lifecycle policies, reviewed full-language translations, distance-aware routing with offline data, QR support, signed release packages, a device compatibility matrix and a locally validated environmental impact model.
