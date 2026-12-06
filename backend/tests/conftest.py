import os
import tempfile
from pathlib import Path

_tmp = Path(tempfile.mkdtemp(prefix="quantlab_test_")) / "test.db"
os.environ.update({"QL_ENV": "test", "QL_DATABASE_URL": f"sqlite:///{_tmp.as_posix()}", "QL_BCRYPT_ROUNDS": "4",
                   "QL_SECRET_KEY": "x" * 40, "QL_RATE_LIMIT_ENABLED": "false", "QL_ADMIN_EMAILS": "admin@example.com"})

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402

PW = "correct-horse-9"


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as c:
        yield c


def make_client(email: str) -> TestClient:
    c = TestClient(app)
    r = c.post("/api/v1/auth/register", json={"email": email, "password": PW, "display_name": "T"})
    assert r.status_code == 201, r.text
    return c


@pytest.fixture(scope="session")
def alice(client):
    return make_client("alice@example.com")


@pytest.fixture(scope="session")
def bob(client):
    return make_client("bob@example.com")


@pytest.fixture(scope="session")
def admin(client):
    return make_client("admin@example.com")
