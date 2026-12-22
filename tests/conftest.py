import pytest

from app import app
from storage import Storage


@pytest.fixture
def client():
    """A test client with empty storage, so tests do not affect each other."""
    Storage().clear()
    return app.test_client()


@pytest.fixture
def trip(client):
    """A group (id 1) with three members."""
    client.post("/groups", json={"name": "Trip"})
    for name in ("Ali", "Leyla", "Murad"):
        client.post("/groups/1/members", json={"name": name})
    return client
