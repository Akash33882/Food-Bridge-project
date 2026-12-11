import os
import re
from pathlib import Path
from urllib.parse import urlsplit

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
ON_RENDER = os.getenv("RENDER") == "true"
if not ON_RENDER:
    load_dotenv(ROOT / ".env")

DEMO = os.getenv("FB_DEMO", "0") == "1"
configured_data = ROOT / os.getenv("FB_DATA_DIR", "storage")
DATA = configured_data / "demo" if DEMO else configured_data
DB_FILE = Path(os.getenv("FB_DB_FILE", str(DATA / "foodbridge.db"))).resolve()
SECRET = os.getenv("FB_SECRET", "")
DEMO_ACCESS_KEY = os.getenv("FB_DEMO_ACCESS_KEY", "")
API = "/api/v1"
MAX_IMAGE = 5 * 1024 * 1024
MAX_DOCUMENT = 8 * 1024 * 1024
DEFAULT_CATEGORIES = ["Cooked meals", "Produce", "Bakery", "Packaged groceries", "Other"]
WEIGHTS = dict(distance=25, expiry=25, capacity=20, compatibility=15, pickup=10, volunteer=5)


def parse_origin(value, setting):
    try:
        origin = urlsplit(value)
        if (origin.scheme in {"http", "https"}
                and re.fullmatch(r"(?:[a-zA-Z0-9.-]+|\[[0-9a-fA-F:.]+\])(?::[0-9]+)?", origin.netloc)
                and origin.hostname and (origin.port is None or origin.port > 0)
                and not any(character.isspace() or ord(character) < 32 for character in value)
                and origin.path in {"", "/"} and "?" not in value and "#" not in value):
            host = origin.netloc.lower()
            if origin.port == (443 if origin.scheme == "https" else 80):
                host = host.rsplit(":", 1)[0]
            return origin._replace(netloc=host, path="")
    except ValueError:
        pass
    raise RuntimeError(f"Configure {setting} as an HTTP(S) origin without credentials, wildcards, or a path.")


render_url = os.getenv("RENDER_EXTERNAL_URL", "") if ON_RENDER else ""
configured_url = os.getenv("FB_PUBLIC_URL")
canonical = parse_origin(configured_url or render_url or "http://127.0.0.1:8000",
                         "FB_PUBLIC_URL" if configured_url or not render_url else "RENDER_EXTERNAL_URL")
PUBLIC_URL = canonical.geturl()
SECURE_COOKIE = os.getenv("FB_COOKIE_SECURE", "1" if canonical.scheme == "https" else "0") == "1"
ALLOWED_ORIGINS = {canonical.netloc: PUBLIC_URL}
if render_url:
    render_origin = parse_origin(render_url, "RENDER_EXTERNAL_URL")
    if render_origin.scheme != "https":
        raise RuntimeError("RENDER_EXTERNAL_URL must use HTTPS.")
    ALLOWED_ORIGINS[render_origin.netloc] = render_origin.geturl()


def origin_for_host(host):
    return ALLOWED_ORIGINS.get(host.lower())


def check_configuration():
    if len(SECRET) < 32:
        raise RuntimeError("Set FB_SECRET to at least 32 random characters.")
    if ON_RENDER and canonical.scheme != "https":
        raise RuntimeError("Food Bridge on Render requires a public HTTPS origin.")
    if SECURE_COOKIE != (canonical.scheme == "https"):
        raise RuntimeError("Use secure cookies with HTTPS and local test cookies with HTTP.")
    if ON_RENDER and DEMO:
        if len(DEMO_ACCESS_KEY) < 32 or DEMO_ACCESS_KEY == SECRET:
            raise RuntimeError("Set a separate FB_DEMO_ACCESS_KEY of at least 32 random characters for the hosted demo.")
        if DB_FILE != (DATA / "foodbridge.db").resolve():
            raise RuntimeError("The hosted demo requires its own SQLite file. Remove FB_DB_FILE.")
    for folder in ("donations", "verification", "backups", "reports"):
        (DATA / folder).mkdir(parents=True, exist_ok=True)
    DB_FILE.parent.mkdir(parents=True, exist_ok=True)
