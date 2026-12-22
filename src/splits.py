"""Split strategies (Strategy design pattern).

Each strategy answers one question: "how much does each participant owe
for this expense?". All strategies share the same interface, so the rest of
the application can use any of them without knowing the details.
"""
from abc import ABC, abstractmethod
from decimal import ROUND_DOWN, ROUND_HALF_UP, Decimal, InvalidOperation

from errors import ValidationError

CENT = Decimal("0.01")
MAX_AMOUNT = Decimal("1000000000")


def to_money(value):
    """Convert a number or string to a Decimal with 2 decimal places."""
    if isinstance(value, bool):
        raise ValidationError("Amount must be a number.")
    try:
        number = Decimal(str(value))
        if not number.is_finite():
            raise InvalidOperation
        if abs(number) > MAX_AMOUNT:
            raise ValidationError("Amount is too large.")
        return number.quantize(CENT, rounding=ROUND_HALF_UP)
    except (InvalidOperation, ValueError, TypeError):
        raise ValidationError(f"'{value}' is not a valid amount.")


def _give_remaining_cents(shares, amount, participants):
    """Hand out leftover cents (one each) so the shares add up exactly."""
    remainder = amount - sum(shares.values())
    cents = int(remainder / CENT)
    for person in participants[:cents]:
        shares[person] += CENT
    return shares


def _require_details(participants, details, what):
    if not isinstance(details, dict) or set(details) != set(participants):
        raise ValidationError(
            f"For this split type, 'details' must give a {what} "
            "for every participant."
        )


class SplitStrategy(ABC):
    """Common interface of all split strategies."""

    name = ""

    @abstractmethod
    def split(self, amount, participants, details=None):
        """Return a dict {participant: Decimal share} adding up to amount."""


class EqualSplit(SplitStrategy):
    """Everyone pays the same share."""

    name = "equal"

    def split(self, amount, participants, details=None):
        if not participants:
            raise ValidationError("At least one participant is required.")
        base = (amount / len(participants)).quantize(CENT, rounding=ROUND_DOWN)
        shares = {person: base for person in participants}
        return _give_remaining_cents(shares, amount, participants)


class PercentageSplit(SplitStrategy):
    """Each participant pays a percentage. Percentages must add up to 100."""

    name = "percentage"

    def split(self, amount, participants, details=None):
        _require_details(participants, details, "percentage")
        percentages = {}
        for person, value in details.items():
            try:
                percentages[person] = Decimal(str(value))
                if not percentages[person].is_finite():
                    raise InvalidOperation
            except (InvalidOperation, ValueError, TypeError):
                raise ValidationError(f"'{value}' is not a valid percentage.")
            if percentages[person] < 0:
                raise ValidationError("Percentages cannot be negative.")
        if sum(percentages.values()) != Decimal(100):
            raise ValidationError("Percentages must add up to 100.")
        shares = {
            person: (amount * percentages[person] / 100).quantize(
                CENT, rounding=ROUND_DOWN
            )
            for person in participants
        }
        payers = [person for person in participants if percentages[person] > 0]
        return _give_remaining_cents(shares, amount, payers)


class ExactSplit(SplitStrategy):
    """Each participant pays an exact amount. Amounts must add up to the total."""

    name = "exact"

    def split(self, amount, participants, details=None):
        _require_details(participants, details, "amount")
        shares = {person: to_money(details[person]) for person in participants}
        if any(share < 0 for share in shares.values()):
            raise ValidationError("Amounts cannot be negative.")
        if sum(shares.values()) != amount:
            raise ValidationError("Exact amounts must add up to the total.")
        return shares
