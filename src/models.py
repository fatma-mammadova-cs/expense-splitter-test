"""Data models: Member, Expense and Group. Member names are unique in a group."""
from dataclasses import dataclass, field
from decimal import Decimal


@dataclass(frozen=True)
class Member:
    name: str


@dataclass
class Expense:
    id: int
    paid_by: str
    amount: Decimal
    description: str
    split_type: str
    shares: dict  # {member name: Decimal share}

    def to_dict(self):
        return {
            "id": self.id,
            "paid_by": self.paid_by,
            "amount": float(self.amount),
            "description": self.description,
            "split_type": self.split_type,
            "shares": {name: float(s) for name, s in self.shares.items()},
        }


@dataclass
class Group:
    id: int
    name: str
    members: list = field(default_factory=list)
    expenses: list = field(default_factory=list)

    @property
    def member_names(self):
        return [member.name for member in self.members]

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "members": self.member_names,
            "expense_count": len(self.expenses),
        }
