import os
import secrets
from pathlib import Path
from tempfile import mkdtemp

TEST_DATA = Path(mkdtemp(prefix="foodbridge-pytest-"))
os.environ["FB_DATA_DIR"] = str(TEST_DATA)
os.environ["FB_DB_FILE"] = str(TEST_DATA / "test.db")
os.environ["FB_SECRET"] = secrets.token_urlsafe(40)
os.environ["FB_PUBLIC_URL"] = "http://testserver"
os.environ["FB_COOKIE_SECURE"] = "0"
os.environ["FB_DEMO"] = "0"
