"""Factory for split strategies (Factory design pattern).

Callers pass a simple string such as "equal" and receive the matching
strategy object, without needing to know the concrete classes.
"""
from errors import ValidationError
from splits import EqualSplit, ExactSplit, PercentageSplit, SplitStrategy

_STRATEGIES = {
    "equal": EqualSplit,
    "percentage": PercentageSplit,
    "exact": ExactSplit,
}


def get_split_strategy(split_type) -> SplitStrategy:
    """Return a new strategy for the given split type."""
    key = str(split_type or "").strip().lower()
    try:
        return _STRATEGIES[key]()
    except KeyError:
        valid = ", ".join(sorted(_STRATEGIES))
        raise ValidationError(
            f"Unknown split type '{split_type}'. Valid types: {valid}."
        )
