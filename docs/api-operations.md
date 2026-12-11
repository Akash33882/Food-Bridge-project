# API and operations

Open the local [API documentation](http://127.0.0.1:8000/docs) or [OpenAPI schema](http://127.0.0.1:8000/openapi.json). All application endpoints are under `/api/v1`. The Swagger assets are stored locally.

| Area | Representative paths |
| --- | --- |
| Authentication | `/auth/register`, `/auth/login`, `/auth/refresh`, `/auth/logout`, `/auth/recovery`, `/auth/reset` |
| Profiles and verification | `/me`, `/verification/document`, `/verification/{ngo_id}/document`, `/admin/verifications` |
| Donations | `/donations`, `/donations/{id}`, `/donations/{id}/images`, `/donations/{id}/repeat` |
| Workflow | `/donations/{id}/requests`, `/agreement`, `/schedule`, `/assignment`, `/otp`, `/collect`, `/deliver`, `/complete` under the donation path |
| Receipts | `/donations/{id}/documents/agreement.txt`, `/donations/{id}/documents/receipt.txt` |
| Community | `/requirements`, `/volunteers`, `/reviews`, `/complaints`, `/recyclers`, `/recycling` |
| Notifications | `/notifications`, `/notifications/read`, `/notifications/live` (WebSocket) |
| Reports and admin | `/analytics`, `/reports/impact.csv`, `/admin/users`, `/admin/safety`, `/admin/audit`, `/admin/settings`, `/admin/backups` |

Session cookies are set by login and refresh. Mutations require the same-origin `X-Food-Bridge: 1` request header. The bundled Swagger page adds this header. Protected state changes return 401 for missing sessions, 403 for disallowed roles, 404 for inaccessible objects, 409 for state conflicts and 422 for invalid input.

Donors can read the current publication policy at `GET /api/v1/donations/safety-policy`. To publish a new listing or draft, send `publish: true` and set `accepted_safety_policy_version` to the version the donor explicitly accepted. The server records the policy text, version, account and timestamp when publication succeeds. Saved drafts and repeated donations require their own acceptance at publication. The donor and receiver still sign the listing's digital agreement after the receiver's request is accepted.

## Storage and backups

Production-local data defaults to `storage/foodbridge.db`. Demonstration data uses `storage/demo/foodbridge.db`. Uploaded images and verification documents are stored in folders beside the database and served through protected routes. Signed agreement snapshots are preserved in SQLite. Reports and receipts are generated from records when requested.

An administrator can create and download a SQLite backup from **Platform settings**. For a complete backup, also copy the corresponding `donations/` and `verification/` folders using a secure destination. Store backups with access controls because they contain account records and private agreement data.

To restore, stop the backend, place the expected backup file inside the matching mode’s `backups/` folder, and run:

```bat
.venv\Scripts\python -m scripts.manage restore foodbridge-YYYYMMDD-HHMMSS-xxxxxx.db
```

Add `--demo` for the demo database. The command checks the backup’s schema and integrity and invalidates restored sessions and password reset links. Restore associated media from the corresponding backup separately. Start the server and confirm **System health**.

## Local operations and troubleshooting

- `python -m scripts.manage init` initializes SQLite and applies migrations.
- `python -m scripts.manage admin you@example.com` provisions an administrator through a private password prompt.
- `python -m scripts.manage recovery user@example.com` issues a single-use link to the local operator. Verify the account owner before sharing it. If a trusted SMTP relay is configured, users can request a link from the sign-in screen.
- `python -m scripts.manage demo-accounts` prints the local demonstration sign-ins. Use it in a private terminal.
- Inspect the server terminal for operational errors. Review security events under **Audit log**. Server access logging is disabled in the developer launcher to avoid logging unnecessary information.
- If the server rejects the Host, open the configured URL exactly. If port 8000 is occupied, specify `--port 8014`. If the app hangs after database restore, stop all backend instances before restoring.

## Recovery email to Gmail

Food Bridge needs an SMTP sender to deliver recovery email. A Gmail recipient can receive messages from any configured relay. To use Gmail as the sender, enable two-step verification on a Google account that supports App Passwords and create a dedicated App Password. Enter it directly in the project's ignored `.env` file, without spaces, and keep it private. [Google App Passwords](https://support.google.com/mail/answer/185833?hl=en)

```dotenv
FB_SMTP_HOST=smtp.gmail.com
FB_SMTP_PORT=587
FB_SMTP_STARTTLS=1
FB_SMTP_USER=your-sender@gmail.com
FB_SMTP_PASSWORD=your-google-app-password
FB_SMTP_FROM=your-sender@gmail.com
```

Restart Food Bridge to load the configuration. Open **Forgot your password?**, enter the email address registered in that server's database, and choose **Send recovery link**. Use a real registered Gmail address when testing delivery. The pre-seeded `@foodbridge.demo` sign-ins are examples without inboxes. Check the server log for SMTP authentication or connection errors. Open a link using `127.0.0.1` on the same PC that runs Food Bridge. [Gmail SMTP settings](https://support.google.com/mail/answer/7104828?hl=en)

If email is unavailable, the local operator can issue a private, single-use link after verifying account ownership. For the demo on port 8017, run the following in a private terminal and replace the example email with the registered address.

```bat
.venv\Scripts\python.exe -m scripts.manage recovery user@example.com --demo --port 8017
```
