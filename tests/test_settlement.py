"""Tests for settle-up and the Singleton storage."""
from decimal import Decimal

import pytest

from services import ExpenseService
from settlement import settle_up
from storage import Storage


def money(**balances):
    return {name: Decimal(value) for name, value in balances.items()}


@pytest.mark.parametrize(
    "balances",
    [
        money(Ali="20.00", Leyla="-10.00", Murad="-10.00"),
        money(A="50.00", B="10.00", C="-35.00", D="-25.00"),
        money(A="0.01", B="-0.01", C="0.00"),
    ],
)
def test_payments_bring_everyone_to_zero(balances):
    payments = settle_up(balances)
    result = dict(balances)
    for debtor, creditor, amount in payments:
        assert amount > 0
        result[debtor] += amount
        result[creditor] -= amount
    assert not any(result.values())
    assert len(payments) <= len(balances) - 1


@pytest.mark.parametrize("balances", [{}, money(A="0.00", B="0.00")])
def test_nothing_to_settle(balances):
    assert settle_up(balances) == []


def test_settle_route(trip):
    trip.post("/groups/1/expenses", json={"paid_by": "Ali", "amount": 30})
    response = trip.get("/groups/1/settle")
    assert response.status_code == 200
    assert response.get_json()["payments"] == [
        {"from": "Leyla", "to": "Ali", "amount": 10},
        {"from": "Murad", "to": "Ali", "amount": 10},
    ]


def test_settle_unknown_group_returns_404(client):
    assert client.get("/groups/99/settle").status_code == 404


def test_storage_is_a_singleton(client):
    assert Storage() is Storage()
    ExpenseService().create_group(1, "Trip")
    assert [g.name for g in ExpenseService().list_groups(1)] == ["Trip"]
