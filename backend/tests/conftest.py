import os
import tempfile

import pytest

_db = os.path.join(tempfile.mkdtemp(), "test.db")
os.environ["DATABASE_URL"] = f"sqlite:///{_db}"
os.environ["APP_ENV"] = "test"
os.environ["ADMIN_USERNAME"] = "admin"
os.environ["ADMIN_PASSWORD"] = "admin-pass-123"

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402
from app.security import login_throttle  # noqa: E402

HEADERS = {"X-Requested-With": "XMLHttpRequest"}


class Client(TestClient):
    """Test client that sends the CSRF header on every request, like the real frontend."""

    def request(self, method, url, **kwargs):
        headers = {**HEADERS, **(kwargs.pop("headers", None) or {})}
        return super().request(method, url, headers=headers, **kwargs)


@pytest.fixture()
def client():
    login_throttle._failures.clear()
    with Client(app) as c:
        yield c


@pytest.fixture()
def admin(client):
    r = client.post("/api/auth/login", json={"username": "admin", "password": "admin-pass-123"})
    assert r.status_code == 200, r.text
    return client
