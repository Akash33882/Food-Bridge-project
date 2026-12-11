# Food Bridge

**Rescue Food. Reduce Waste. Restore Hope.**

Food Bridge connects Indian food donors, verified NGOs and approved volunteers. A donation moves from a draft through NGO requests, a signed agreement, verified pickup and receipt. A separate module records organic waste collections.

The web, Android and Windows clients share a FastAPI backend, a SQLite database and a responsive HTML/CSS/JavaScript interface. Map tiles and external navigation use OpenStreetMap. After setup, the core workflow and API documentation run without internet access when the client can reach the server.

## Run on Windows

If the [local demo](http://127.0.0.1:8017/) is already open and working, skip to step 4.

1. **Open PowerShell in the project folder.** Install Python 3.11 or later if needed. If you saved the project elsewhere, use that folder in the command.

   ```powershell
   cd "A:\LEARNINGS\Project\Food Bridge Simple"
   ```

2. **Run the one-time setup.** It creates the Python virtual environment, installs the dependencies, generates a local secret and initializes SQLite. Installing the dependencies on a fresh machine requires internet access.

   ```powershell
   .\setup.bat
   ```

3. **Start the demo.** Keep this PowerShell window open while using Food Bridge. Then open the [web app](http://127.0.0.1:8017/) or the [API documentation](http://127.0.0.1:8017/docs).

   ```powershell
   .\start.bat demo --port 8017
   ```

4. **Get the demo sign-ins.** Open a second PowerShell window in the same project folder and run the command below. It displays the Donor, NGO, Volunteer and Admin accounts. Use **Sign out** in the app to switch roles. The demo keeps its fictional data in `storage/demo/`.

   ```powershell
   .\.venv\Scripts\python.exe -m scripts.manage demo-accounts
   ```

5. **Stop the server.** Press **Ctrl+C** in the PowerShell window where you started it.

For your own local data, run `.\start.bat` and open [Food Bridge on port 8000](http://127.0.0.1:8000/). To create the first administrator, run `.\.venv\Scripts\python.exe -m scripts.manage admin you@example.com` and enter a password at the private prompt. If the selected port is occupied, pass a free port using `--port` and open that same port in your browser.

### List registered accounts

Run this in PowerShell from the project folder. It opens both SQLite databases in read-only mode and lists names, emails, roles, and account status, excluding deleted accounts and built-in demo sign-ins.

```powershell
@'
import sqlite3
from contextlib import closing
from pathlib import Path

for path in (Path("storage/foodbridge.db"), Path("storage/demo/foodbridge.db")):
    if not path.is_file():
        continue

    print(f"\n{path}")
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        rows = db.execute(
            "SELECT name, email, role, active FROM users "
            "WHERE deleted = 0 AND email NOT LIKE ? ORDER BY name",
            ("%@foodbridge.demo",),
        ).fetchall()

    for name, email, role, active in rows:
        print(f"{name} | {email} | {role} | {'Active' if active else 'Inactive'}")
    if not rows:
        print("No registered accounts to show.")
'@ | .\.venv\Scripts\python.exe -
```

Accounts registered while **Demonstration mode** was active appear under `storage/demo/foodbridge.db`.

## Clients and documentation

| Guide | Contents |
| --- | --- |
| [User manual and demonstration](docs/user-guide.md) | Role-by-role walkthrough and the complete pickup sequence |
| [Project and architecture](docs/architecture.md) | Problem, objectives, requirements, use cases, data flow, ER diagram and schema |
| [API and operations](docs/api-operations.md) | API groups, SQLite backup and restore, logs and operator commands |
| [Android and Windows clients](docs/native-clients.md) | Install, connect, build and troubleshoot |
| [Deploy to Render](docs/deploy-render.md) | Free web service settings, hosted demo sign-ins, and storage limits |
| [Security and limitations](docs/security.md) | Authentication, privacy, food safety, limitations and future work |
| [Test results](docs/testing.md) | Executed tests and device coverage |
| [Design assets](docs/design-assets.md) | Landing photograph prompt and bundled assets |

When present, the generated installers are `dist/FoodBridge-android-debug.apk` and `dist/FoodBridge-1.0.0.msi`. Both connect to the same running Python backend. The Android debug build permits a private development address. The Windows installer includes its Java runtime.

Food Bridge facilitates donations. Food suitability, safe handling and compliance require review by the participating organizations and appropriate authorities before a real deployment. See [FSSAI’s surplus food regulations](https://www.fssai.gov.in/upload/uploadfiles/files/Gazette_Notification_Surplus_Food_06_08_2019.pdf#page=6).
