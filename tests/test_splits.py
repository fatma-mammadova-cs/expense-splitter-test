"""Unit tests for the split strategies and the factory."""
from decimal import Decimal

import pytest

from errors import ValidationError
from factory import get_split_strategy
from splits import EqualSplit, ExactSplit, PercentageSplit, to_money

PEOPLE = ["Ali", "Leyla", "Murad"]


@pytest.mark.parametrize("amount", ["0.01", "0.05", "10.00", "100.00", "99.99"])
def test_equal_split_adds_up_to_total(amount):
    shares = EqualSplit().split(Decimal(amount), PEOPLE)
    assert sum(shares.values()) == Decimal(amount)
    assert max(shares.values()) - min(shares.values()) <= Decimal("0.01")


def test_equal_split_gives_leftover_cent_to_first_person():
    shares = EqualSplit().split(Decimal("10.00"), PEOPLE)
    assert list(shares.values()) == [Decimal("3.34"), Decimal("3.33"), Decimal("3.33")]


def test_equal_split_needs_participants():
    with pytest.raises(ValidationError):
        EqualSplit().split(Decimal("10.00"), [])


def test_percentage_split_adds_up_to_total():
    details = {"Ali": "33.33", "Leyla": "33.33", "Murad": "33.34"}
    shares = PercentageSplit().split(Decimal("10.01"), PEOPLE, details)
    assert sum(shares.values()) == Decimal("10.01")


def test_percentage_split_never_charges_a_zero_percent_person():
    details = {"Ali": 0, "Leyla": 50, "Murad": 50}
    shares = PercentageSplit().split(Decimal("10.01"), PEOPLE, details)
    assert shares["Ali"] == 0
    assert sum(shares.values()) == Decimal("10.01")


@pytest.mark.parametrize(
    "details",
    [
        None,
        {"Ali": 100},
        {"Ali": 50, "Leyla": 30, "Murad": 10},
        {"Ali": 110, "Leyla": -10, "Murad": 0},
        {"Ali": "abc", "Leyla": 50, "Murad": 50},
        {"Ali": "NaN", "Leyla": 50, "Murad": 50},
    ],
)
def test_percentage_split_rejects_bad_details(details):
    with pytest.raises(ValidationError):
        PercentageSplit().split(Decimal("10.00"), PEOPLE, details)


def test_exact_split():
    details = {"Ali": 5, "Leyla": 3, "Murad": 2}
    shares = ExactSplit().split(Decimal("10.00"), PEOPLE, details)
    assert shares["Ali"] == Decimal("5.00")
    assert sum(shares.values()) == Decimal("10.00")


@pytest.mark.parametrize(
    "details",
    [
        {"Ali": 5, "Leyla": 3, "Murad": 1},
        {"Ali": 15, "Leyla": -5, "Murad": 0},
    ],
)
def test_exact_split_rejects_bad_amounts(details):
    with pytest.raises(ValidationError):
        ExactSplit().split(Decimal("10.00"), PEOPLE, details)


@pytest.mark.parametrize(
    "split_type, expected",
    [("equal", EqualSplit), (" Percentage ", PercentageSplit), ("EXACT", ExactSplit)],
)
def test_factory_returns_the_right_strategy(split_type, expected):
    assert isinstance(get_split_strategy(split_type), expected)


@pytest.mark.parametrize("split_type", ["random", "", None])
def test_factory_rejects_unknown_type(split_type):
    with pytest.raises(ValidationError):
        get_split_strategy(split_type)


@pytest.mark.parametrize("value", [True, None, "abc", "NaN", "Infinity"])
def test_to_money_rejects_non_numbers(value):
    with pytest.raises(ValidationError):
        to_money(value)
