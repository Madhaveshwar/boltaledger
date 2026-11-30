import os
import tempfile

import pytest

_tmp = tempfile.mkdtemp(prefix="bolta-test-")
os.environ["BOLTA_DB_PATH"] = os.path.join(_tmp, "test.db")
os.environ["BOLTA_JWT_SECRET"] = "test-secret-test-secret-test-secret-1234"
os.environ.pop("GEMINI_API_KEY", None)
os.environ.pop("OPENAI_API_KEY", None)

from starlette.testclient import TestClient  # noqa: E402

from app.config import get_settings  # noqa: E402
from app.db import Database  # noqa: E402
from app.main import create_app  # noqa: E402


@pytest.fixture()
def db(tmp_path):
    d = Database(str(tmp_path / "t.db"))
    d.init()
    return d


@pytest.fixture()
def uid(db):
    with db.tx() as c:
        a = c.execute("INSERT INTO users (email,password_hash,created_at) VALUES ('a@x.com','x','2026-01-01T00:00:00Z')").lastrowid
        c.execute("INSERT INTO profiles (user_id,updated_at) VALUES (?, '2026-01-01T00:00:00Z')", (a,))
    return a


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("BOLTA_DB_PATH", str(tmp_path / "api.db"))
    with TestClient(create_app(get_settings())) as c:
        yield c


@pytest.fixture()
def authed(client):
    r = client.post("/api/auth/signup", json={"email": "shop@example.com", "password": "Secret123"})
    assert r.status_code == 201, r.text
    client.headers["Authorization"] = f"Bearer {r.json()['token']}"
    client.post("/api/profile/onboarding", json={"shop_name": "S", "owner_name": "O"})
    return client
