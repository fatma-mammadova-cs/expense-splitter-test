"""Accounts, permissions and persistence."""
import pytest
from google.auth.exceptions import TransportError
from google.oauth2 import id_token
from sqlalchemy import func, select

from app import app
from conftest import ACCOUNT
from services import ExpenseService
from storage import Storage, users


def test_groups_need_login(client):
    client.post("/logout")
    assert client.get("/groups").status_code == 401
    assert client.post("/groups", json={"name": "x"}).status_code == 401
    assert client.get("/me").status_code == 401


def test_login(client):
    client.post("/logout")
    wrong = {**ACCOUNT, "password": "wrong-password"}
    assert client.post("/login", json=wrong).status_code == 401
    assert client.post("/login", json=ACCOUNT).status_code == 200
    assert client.get("/me").get_json() == {"username": "tester"}


def test_register_rejects_bad_input(client):
    assert client.post("/register", json=ACCOUNT).status_code == 400  # taken
    short = {"username": "other", "password": "123"}
    assert client.post("/register", json=short).status_code == 400


def test_password_is_hashed(client):
    with Storage().engine.connect() as db:
        stored = db.scalar(select(users.c.password_hash))
    assert stored != ACCOUNT["password"]


def test_users_cannot_touch_each_others_groups(trip):
    other = app.test_client()
    other.post("/register", json={"username": "other", "password": "secret-password"})
    assert other.get("/groups").get_json() == []
    for url in ("/groups/1", "/groups/1/expenses", "/groups/1/balance", "/groups/1/settle"):
        assert other.get(url).status_code == 404
    assert other.post("/groups/1/members", json={"name": "Eve"}).status_code == 404
    expense = {"paid_by": "Ali", "amount": 5}
    assert other.post("/groups/1/expenses", json=expense).status_code == 404


def test_data_is_read_from_the_database(trip):
    trip.post("/groups/1/expenses", json={"paid_by": "Ali", "amount": "10.00"})
    Storage().engine.dispose()  # drop open connections
    balances = ExpenseService().get_balance(1, 1)
    assert str(balances["Ali"]) == "6.66"


# ---- Google sign-in: Google's token check is replaced, no network needed ----
CLAIMS = {"sub": "1001", "email": "Ali@gmail.com", "email_verified": True}


@pytest.fixture
def google(client, monkeypatch):
    """A logged-out client; the fake Google returns whatever is in `claims`."""
    client.post("/logout")
    claims = dict(CLAIMS)

    def verify(token, request, audience):
        assert audience == "test-client-id"
        if token != "good-token":
            raise ValueError("bad token")
        return claims

    monkeypatch.setitem(app.config, "GOOGLE_CLIENT_ID", "test-client-id")
    monkeypatch.setattr(id_token, "verify_oauth2_token", verify)
    return client, claims


def sign_in(client, token="good-token"):
    return client.post("/login/google", json={"credential": token})


def count_users():
    with Storage().engine.connect() as db:
        return db.scalar(select(func.count()).select_from(users))


def test_google_creates_one_account_and_reuses_it(google):
    client, claims = google
    assert sign_in(client).get_json() == {"username": "ali@gmail.com"}
    client.post("/groups", json={"name": "Trip"})
    client.post("/logout")
    claims["email"] = "new@gmail.com"  # same person, new address
    assert sign_in(client).get_json() == {"username": "new@gmail.com"}
    assert len(client.get("/groups").get_json()) == 1
    assert count_users() == 2  # "tester" and the Google user


def test_google_account_is_not_merged_with_same_username(google):
    client, _ = google
    client.post("/register", json={"username": "ali@gmail.com", "password": "secret-password"})
    client.post("/groups", json={"name": "Private"})
    client.post("/logout")
    assert sign_in(client).status_code == 200
    assert client.get("/groups").get_json() == []


@pytest.mark.parametrize("token", ["forged", "", None, 5])
def test_google_rejects_bad_token(google, token):
    client, _ = google
    assert sign_in(client, token).status_code == 401
    assert client.get("/me").status_code == 401


def test_google_rejects_unverified_email(google):
    client, claims = google
    claims["email_verified"] = False
    assert sign_in(client).status_code == 401
    assert count_users() == 1


def test_google_unreachable(google, monkeypatch):
    client, _ = google

    def fail(*args):
        raise TransportError("offline")

    monkeypatch.setattr(id_token, "verify_oauth2_token", fail)
    assert sign_in(client).status_code == 401


def test_google_off_without_client_id(client, monkeypatch):
    monkeypatch.setitem(app.config, "GOOGLE_CLIENT_ID", None)
    assert sign_in(client).status_code == 404
    assert client.get("/config").get_json() == {"google_client_id": None}
