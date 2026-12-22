import os
import tempfile

import pytest

# Always a throwaway database: the tests delete everything in it.
os.environ["DATABASE_URL"] = f"sqlite:///{tempfile.mkdtemp()}/test.db"

from app import app  # noqa: E402
from storage import Storage  # noqa: E402

ACCOUNT = {"username": "tester", "password": "secret-password"}


@pytest.fixture
def client():
    """A test client with empty storage, so tests do not affect each other."""
    Storage().clear()
    client = app.test_client()
    client.post("/register", json=ACCOUNT)
    return client


@pytest.fixture
def trip(client):
    """A group (id 1) with three members."""
    client.post("/groups", json={"name": "Trip"})
    for name in ("Ali", "Leyla", "Murad"):
        client.post("/groups/1/members", json={"name": name})
    return client
