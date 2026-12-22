"""Route tests: status codes, responses and error cases."""
import pytest

EXPENSES = "/groups/1/expenses"


def test_home_and_health(client):
    assert client.get("/").status_code == 200
    response = client.get("/health")
    assert response.status_code == 200
    assert response.get_json() == {"status": "ok"}


def test_create_list_and_get_group(client):
    response = client.post("/groups", json={"name": "Trip"})
    assert response.status_code == 201
    assert response.get_json()["id"] == 1
    assert len(client.get("/groups").get_json()) == 1
    assert client.get("/groups/1").get_json()["name"] == "Trip"


def test_add_expense_list_and_balance(trip):
    response = trip.post(
        EXPENSES, json={"paid_by": "Ali", "amount": 30, "description": "Dinner"}
    )
    assert response.status_code == 201
    assert response.get_json()["shares"] == {"Ali": 10, "Leyla": 10, "Murad": 10}
    assert len(trip.get(EXPENSES).get_json()) == 1
    balances = trip.get("/groups/1/balance").get_json()["balances"]
    assert balances == {"Ali": 20, "Leyla": -10, "Murad": -10}


def test_expense_for_some_participants_only(trip):
    response = trip.post(
        EXPENSES,
        json={"paid_by": "Ali", "amount": 10, "participants": ["Leyla", "Leyla"]},
    )
    assert response.get_json()["shares"] == {"Leyla": 10}


@pytest.mark.parametrize(
    "url, body",
    [
        ("/groups", {}),
        ("/groups", {"name": "   "}),
        ("/groups", {"name": 5}),
        ("/groups/1/members", {"name": "ali"}),
        ("/groups/1/members", {"name": 5}),
        (EXPENSES, {"paid_by": "Ali", "amount": 0}),
        (EXPENSES, {"paid_by": "Ali", "amount": -5}),
        (EXPENSES, {"paid_by": "Ali", "amount": "NaN"}),
        (EXPENSES, {"paid_by": "Nobody", "amount": 5}),
        (EXPENSES, {"paid_by": 1, "amount": 5}),
        (EXPENSES, {"paid_by": "Ali", "amount": 5, "participants": []}),
        (EXPENSES, {"paid_by": "Ali", "amount": 5, "participants": ["Nobody"]}),
        (EXPENSES, {"paid_by": "Ali", "amount": 5, "participants": [{}]}),
        (EXPENSES, {"paid_by": "Ali", "amount": 5, "description": 3}),
        (EXPENSES, {"paid_by": "Ali", "amount": 5, "split_type": "random"}),
    ],
)
def test_invalid_data_returns_400(trip, url, body):
    response = trip.post(url, json=body)
    assert response.status_code == 400
    assert "error" in response.get_json()


def test_body_must_be_json(client):
    assert client.post("/groups", data="hello").status_code == 400


@pytest.mark.parametrize(
    "url", ["/groups/99", "/groups/99/balance", "/groups/99/expenses", "/nope"]
)
def test_not_found_returns_404(client, url):
    assert client.get(url).status_code == 404


def test_wrong_method_returns_405(client):
    assert client.delete("/health").status_code == 405


def test_greet(client):
    assert client.get("/greet/Student").data == b"Hello, Student!"


def test_greet_escapes_html(client):
    assert b"<img" not in client.get("/greet/<img src=x>").data


def test_too_large_amount_returns_400(trip):
    response = trip.post(EXPENSES, json={"paid_by": "Ali", "amount": "1e25"})
    assert response.status_code == 400


def test_frontend_page(client):
    response = client.get("/app")
    assert response.status_code == 200
    assert b"Expense Splitter" in response.data
