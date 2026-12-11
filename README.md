# Food Bridge

**Rescue Food. Reduce Waste. Restore Hope.**

Food Bridge connects Indian food donors, verified NGOs and approved volunteers. A donation moves from a draft through NGO requests, a signed agreement, verified pickup and receipt. A separate module records organic waste collections.

The web, Android and Windows clients share a FastAPI backend, a SQLite database and a responsive HTML/CSS/JavaScript interface. Map tiles and external navigation use OpenStreetMap. After setup, the core workflow and API documentation run without internet access when the client can reach the server.

## Run on Windows

1. Install Python 3.11 or later if it is missing. Open Command Prompt or PowerShell in the project folder.
2. Run `setup.bat` from Command Prompt or `.\setup.bat` from PowerShell. Setup creates the virtual environment, installs dependencies, generates a local secret and initializes SQLite.
3. Run `start.bat demo` or `.\start.bat demo` for fictional samples from Mysuru and Bengaluru.
4. Open [Food Bridge](http://127.0.0.1:8000) or [the local API documentation](http://127.0.0.1:8000/docs).
5. Run `.venv\Scripts\python -m scripts.manage demo-accounts` in a second terminal to view the four local demo sign-ins. The demo database is stored in `storage/demo/`.

If port 8000 is occupied, use `start.bat demo --port 8014` and open [port 8014](http://127.0.0.1:8014).

For your own local data, run `start.bat`. To create the first administrator, run `.venv\Scripts\python -m scripts.manage admin you@example.com` and enter a password at the private prompt.

## Clients and documentation

| Guide | Contents |
| --- | --- |
| [User manual and demonstration](docs/user-guide.md) | Role-by-role walkthrough and the complete pickup sequence |
| [Project and architecture](docs/architecture.md) | Problem, objectives, requirements, use cases, data flow, ER diagram and schema |
| [API and operations](docs/api-operations.md) | API groups, SQLite backup and restore, logs and operator commands |
| [Android and Windows clients](docs/native-clients.md) | Install, connect, build and troubleshoot |
| [Security and limitations](docs/security.md) | Authentication, privacy, food safety, limitations and future work |
| [Test results](docs/testing.md) | Executed tests and device coverage |
| [Design assets](docs/design-assets.md) | Landing photograph prompt and bundled assets |

When present, the generated installers are `dist/FoodBridge-android-debug.apk` and `dist/FoodBridge-1.0.0.msi`. Both connect to the same running Python backend. The Android debug build permits a private development address. The Windows installer includes its Java runtime.

Food Bridge facilitates donations. Food suitability, safe handling and compliance require review by the participating organizations and appropriate authorities before a real deployment. See [FSSAI’s surplus food regulations](https://www.fssai.gov.in/upload/uploadfiles/files/Gazette_Notification_Surplus_Food_06_08_2019.pdf#page=6).
