# Deploy Food Bridge on Render

Deploy the repository as one **Free Web Service**. FastAPI serves the HTML, CSS, JavaScript, API and WebSocket endpoint from the same HTTPS address. The Java Android and Windows clients can connect to that address through their existing backend settings. The web service needs no frontend or Java build.

## Option 1 — Use the Blueprint

1. Commit the source changes to your deployment branch and push it to your GitHub repository. A private repository works when Render has access. Keep `.env`, credentials, SQLite databases, photos, documents and backups out of the commit.
2. In the Render dashboard, choose **New → Blueprint**, connect that repository and select the branch. Use the `render.yaml` at the repository root. Review the **Free** web service and deploy it.
3. When the service shows **Live**, open the HTTPS URL from the service dashboard. Append `/api/v1/health` to the URL to check for `{"status":"ok"}`. SQLite is initialized automatically on startup. [Render Blueprint reference](https://render.com/docs/blueprint-spec).

## Option 2 — Enter the settings manually

Choose **New → Web Service**, connect the GitHub repository and select the branch containing these files. Use these settings. [Render Web Services](https://render.com/docs/web-services).

| Setting | Value |
| --- | --- |
| Name | `food-bridge` or another available name |
| Language | Python 3 |
| Root Directory | Leave blank to use the repository root |
| Instance Type | Free |
| Build Command | `python -m pip install -r requirements.txt` |
| Start Command | `python -m uvicorn backend.main:app --host 0.0.0.0 --port "$PORT" --workers 1 --no-proxy-headers --no-access-log` |
| Health Check Path | `/api/v1/health` |
| Required environment variable | `FB_SECRET`, at least 32 random characters |

Use **Generate** in the Render environment editor or run `python -c "import secrets; print(secrets.token_urlsafe(48))"` in a private terminal to create `FB_SECRET`. The Blueprint generates it automatically. The repository’s `.python-version` selects the latest Python 3.13 patch. Render provides `PORT`, `RENDER` and `RENDER_EXTERNAL_URL`; leave their defaults in place. [Render environment variables](https://render.com/docs/environment-variables), [Python version selection](https://render.com/docs/python-version).

Render terminates HTTPS at its edge. Food Bridge uses Secure, HttpOnly, SameSite cookies and checks the request host and origin. Browser API requests and live notifications use the current page’s origin. Cross-origin API requests receive no CORS authorization. Leave `FB_PUBLIC_URL` unset for the `onrender.com` address. For one verified custom domain, set `FB_PUBLIC_URL` to its HTTPS origin, such as `https://food.example.com`, with no path. Both the custom domain and the service’s `onrender.com` address are allowed, and either can serve Render’s health check. [Render HTTP health checks](https://render.com/docs/health-checks).

## Initialize accounts

Choose a hosted demo for a presentation or start with a blank database. In either case, use test data on the free service.

- **Hosted demo.** In **Environment**, set `FB_DEMO` to `1` and `FB_DEMO_ACCESS_KEY` to a freshly generated random secret of at least 32 characters, different from `FB_SECRET`. Save and deploy. Food Bridge seeds fictional donations and all four roles in `storage/demo/` when it starts. Run `python -m scripts.manage demo-accounts --hosted` from your local repository in an activated virtual environment. After [Windows setup](../README.md#run-on-windows), you can also run `.\.venv\Scripts\python.exe -m scripts.manage demo-accounts --hosted` in PowerShell. Enter `FB_DEMO_ACCESS_KEY` at the masked prompt. The command displays the four sign-ins in your terminal. Share only the needed demo sign-ins privately, and keep the two keys in Render’s environment editor.
- **Blank database.** Leave `FB_DEMO` unset. To create an administrator for testing, set `FB_ADMIN_EMAIL` and `FB_ADMIN_PASSWORD` together in **Environment** before deploying. Choose a private password of 12–128 characters without leading or trailing spaces. Startup creates the account if the email is unused. An existing account keeps its password and role. Keep the settings on Render if you want the administrator recreated after the service loses its disk state.

For the demo, sign in as the donor, publish a fictional donation after accepting the safety agreement, then sign in as the NGO and request it. Approve the request as the donor and check that the NGO can then see pickup and contact details. Sign the agreement, schedule pickup and assign the volunteer. Use the donor’s pickup code as the volunteer, record delivery, and confirm receipt as the NGO. Use the Admin panel to verify the final state. The [role walkthrough](user-guide.md) covers each of these screens.

## Free-tier limits

- Render can wipe local files on redeploy, restart or idle spin-down. This includes SQLite records and sessions, uploaded donation photos and verification documents, generated reports and SQLite backups in `storage/`. A fresh startup recreates the schema and any configured demo data. Use fictional records for the hosted demo and keep your real records and local backups outside this deployment. The free service has no persistent disk or shell access.
- Expect a cold start after 15 minutes without inbound traffic. The first request after sleep can take about a minute.
- Render Free blocks outbound SMTP on ports `25`, `465` and `587`, so Gmail SMTP password recovery is unavailable there. Keep Gmail sender configuration in your local environment if you use it during local development. [Render free-tier limits](https://render.com/docs/free).
