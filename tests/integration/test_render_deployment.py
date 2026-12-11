import os
import secrets
import subprocess
import sys
from pathlib import Path


def run_render(tmp_path, code, **settings):
    env = {key: value for key, value in os.environ.items() if not key.startswith(("FB_", "RENDER"))}
    env.update(RENDER="true", RENDER_EXTERNAL_URL="https://food-bridge.onrender.com",
               FB_SECRET=secrets.token_urlsafe(40), FB_DATA_DIR=str(tmp_path))
    env.update(settings)
    result = subprocess.run([sys.executable, "-c", code], cwd=Path(__file__).resolve().parents[2], env=env,
                            capture_output=True, text=True, timeout=60)
    assert result.returncode == 0, result.stdout + result.stderr


def test_render_origins_sessions_and_admin_bootstrap(tmp_path):
    run_render(tmp_path, """
import os

from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from backend.main import app

render_url = os.environ["RENDER_EXTERNAL_URL"]
public_url = os.environ["FB_PUBLIC_URL"]
email = os.environ["FB_ADMIN_EMAIL"]
password = os.environ["FB_ADMIN_PASSWORD"]
security_header = {"X-Food-Bridge": "1"}

with TestClient(app, base_url=render_url, headers=security_header) as client:
    assert client.get("/api/v1/health").json() == {"status": "ok"}
    assert client.get("/api/v1/auth/mode").json() == {"demo": False}
    assert client.get("/api/v1/public").json()["recovery_email_available"] is False
    assert client.get("/").status_code == 200
    assert client.get("/js/core.js").status_code == 200
    assert client.get("/api/v1/health", headers={"Host": "unlisted.onrender.com",
                                                "X-Forwarded-Host": "food-bridge.onrender.com"}).status_code == 400
    preflight = client.options("/api/v1/auth/login", headers={"Origin": "https://foreign.example",
                                                              "Access-Control-Request-Method": "POST"})
    assert "access-control-allow-origin" not in preflight.headers
    invalid_origin = client.post("/api/v1/auth/login", headers={"Origin": public_url},
                                 json={"email": email, "password": password})
    assert invalid_origin.status_code == 403
    health = client.get("/api/v1/health", headers={"Host": "demo.example.test"})
    assert health.status_code == 200
    assert "wss://demo.example.test" in health.headers["content-security-policy"]
    assert "strict-transport-security" in health.headers

    login = client.post("/api/v1/auth/login", headers={"Origin": render_url},
                        json={"email": email, "password": password})
    assert login.status_code == 200 and login.json()["role"] == "admin"
    assert len(login.headers.get_list("set-cookie")) == 2
    for cookie in login.headers.get_list("set-cookie"):
        assert all(flag in cookie.lower() for flag in ("secure", "httponly", "samesite=strict"))
    health = client.get("/api/v1/admin/health").json()
    assert health["sqlite_check"] == "ok" and health["schema_version"] > 0
    assert health["users"] == {"admin": 1}
    for origin, host in [(public_url, "food-bridge.onrender.com"), (render_url, "foreign.example")]:
        try:
            with client.websocket_connect("wss://food-bridge.onrender.com/api/v1/notifications/live",
                                          headers={"Origin": origin, "Host": host}):
                raise AssertionError("Invalid WebSocket origin was accepted")
        except WebSocketDisconnect as exc:
            assert exc.code == 1008
    with client.websocket_connect("wss://food-bridge.onrender.com/api/v1/notifications/live",
                                  headers={"Origin": render_url}) as socket:
        assert socket.receive_json()["unread"] == 0

# An environment change during a later boot does not reset an existing administrator.
os.environ["FB_ADMIN_PASSWORD"] = "Another long testing password"
with TestClient(app, base_url=public_url, headers={**security_header, "Origin": public_url}) as client:
    assert client.post("/api/v1/auth/login", json={"email": email, "password": password}).status_code == 200
    assert client.get("/api/v1/admin/health").json()["users"] == {"admin": 1}
""", FB_PUBLIC_URL="https://demo.example.test", FB_ADMIN_EMAIL="operator@example.test",
               FB_ADMIN_PASSWORD="A password used only in this test")


def test_render_reseeds_only_the_opt_in_demo_database(tmp_path):
    run_render(tmp_path, """
import os

from fastapi.testclient import TestClient

from backend.config import DATA, DB_FILE
from backend.main import app
from database.seeds.demo import credentials

assert DATA.name == "demo" and not DB_FILE.exists()
url = os.environ["RENDER_EXTERNAL_URL"]
accounts = credentials(os.environ["FB_DEMO_ACCESS_KEY"])
assert len({value["password"] for value in accounts.values()}) == 4
for _ in range(2):
    with TestClient(app, base_url=url, headers={"X-Food-Bridge": "1", "Origin": url}) as client:
        assert client.get("/api/v1/auth/mode").json() == {"demo": True}
        for role, account in accounts.items():
            response = client.post("/api/v1/auth/login", json=account)
            assert response.status_code == 200 and response.json()["role"] == role
        assert client.get("/api/v1/admin/health").json()["users"] == {role: 1 for role in accounts}
assert DB_FILE.is_file() and not (DATA.parent / "foodbridge.db").exists()
""", FB_DEMO="1", FB_DEMO_ACCESS_KEY=secrets.token_urlsafe(40))
