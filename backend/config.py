import os
from pathlib import Path
from urllib.parse import urlsplit

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")
DEMO = os.getenv("FB_DEMO", "0") == "1"
configured_data = ROOT / os.getenv("FB_DATA_DIR", "storage")
DATA = configured_data / "demo" if DEMO else configured_data
DB_FILE = Path(os.getenv("FB_DB_FILE", str(DATA / "foodbridge.db"))).resolve()
PUBLIC_URL = os.getenv("FB_PUBLIC_URL", "http://127.0.0.1:8000").rstrip("/")
EXPECTED_ORIGIN = urlsplit(PUBLIC_URL)
SECURE_COOKIE = os.getenv("FB_COOKIE_SECURE", "0") == "1"
SECRET = os.getenv("FB_SECRET", "")
API = "/api/v1"
MAX_IMAGE = 5 * 1024 * 1024
MAX_DOCUMENT = 8 * 1024 * 1024
DEFAULT_CATEGORIES = ["Cooked meals", "Produce", "Bakery", "Packaged groceries", "Other"]
WEIGHTS = dict(distance=25, expiry=25, capacity=20, compatibility=15, pickup=10, volunteer=5)

def check_configuration():
    if len(SECRET) < 32:
        raise RuntimeError("Set FB_SECRET to at least 32 random characters. Run setup.bat.")
    if EXPECTED_ORIGIN.scheme not in {"http", "https"} or not EXPECTED_ORIGIN.hostname:
        raise RuntimeError("Configure FB_PUBLIC_URL as an HTTP(S) origin.")
    if EXPECTED_ORIGIN.path or EXPECTED_ORIGIN.query or EXPECTED_ORIGIN.fragment:
        raise RuntimeError("FB_PUBLIC_URL must be an origin without a path.")
    if SECURE_COOKIE != (EXPECTED_ORIGIN.scheme == "https"):
        raise RuntimeError("Use secure cookies with HTTPS and local test cookies with HTTP.")
    for folder in ("donations", "verification", "backups", "reports"):
        (DATA / folder).mkdir(parents=True, exist_ok=True)
    DB_FILE.parent.mkdir(parents=True, exist_ok=True)
