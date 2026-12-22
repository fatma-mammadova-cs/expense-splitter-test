"""Business logic of the Expense Splitter."""
from decimal import Decimal

from errors import NotFoundError, ValidationError
from factory import get_split_strategy
from models import Expense, Group, Member
from settlement import settle_up
from splits import to_money
from storage import Storage


def _clean_text(value, field, required=True):
    """Return the stripped text, or raise if it is not a usable string."""
    if value is None:
        value = ""
    if not isinstance(value, str):
        raise ValidationError(f"{field} must be text.")
    value = value.strip()
    if required and not value:
        raise ValidationError(f"{field} is required.")
    return value


class ExpenseService:
    """Creates groups, records expenses and calculates balances."""

    def __init__(self):
        self._storage = Storage()

    # ---- groups and members -------------------------------------------
    def create_group(self, name):
        name = _clean_text(name, "Group name")
        group = Group(id=next(self._storage.group_ids), name=name)
        self._storage.groups[group.id] = group
        return group

    def list_groups(self):
        return list(self._storage.groups.values())

    def get_group(self, group_id):
        try:
            return self._storage.groups[group_id]
        except KeyError:
            raise NotFoundError(f"Group {group_id} not found.")

    def add_member(self, group_id, name):
        group = self.get_group(group_id)
        name = _clean_text(name, "Member name")
        if name.lower() in (m.lower() for m in group.member_names):
            raise ValidationError(f"'{name}' is already in this group.")
        group.members.append(Member(name))
        return group

    @staticmethod
    def _require_member(group, name):
        if name not in group.member_names:
            raise ValidationError(f"'{name}' is not a member of this group.")

    def _resolve_participants(self, group, participants):
        """Default to everyone; check the names and drop duplicates."""
        if participants is None:
            participants = group.member_names
        if not isinstance(participants, list) or not participants:
            raise ValidationError("Participants must be a non-empty list.")
        for person in participants:
            self._require_member(group, person)
        return list(dict.fromkeys(participants))

    # ---- expenses -----------------------------------------------------
    def add_expense(self, group_id, paid_by, amount, description="",
                    participants=None, split_type="equal", details=None):
        group = self.get_group(group_id)

        amount = to_money(amount)
        if amount <= 0:
            raise ValidationError("Amount must be greater than zero.")

        paid_by = _clean_text(paid_by, "paid_by")
        self._require_member(group, paid_by)
        participants = self._resolve_participants(group, participants)
        description = _clean_text(description, "Description", required=False)

        strategy = get_split_strategy(split_type)
        shares = strategy.split(amount, participants, details)

        expense = Expense(
            id=next(self._storage.expense_ids),
            paid_by=paid_by,
            amount=amount,
            description=description,
            split_type=strategy.name,
            shares=shares,
        )
        group.expenses.append(expense)
        return expense

    def list_expenses(self, group_id):
        return list(self.get_group(group_id).expenses)

    # ---- balances -----------------------------------------------------
    def get_balance(self, group_id):
        """Positive = the member is owed money. Negative = the member owes."""
        group = self.get_group(group_id)
        balances = {name: Decimal("0.00") for name in group.member_names}
        for expense in group.expenses:
            balances[expense.paid_by] += expense.amount
            for person, share in expense.shares.items():
                balances[person] -= share
        return balances

    def settle_up(self, group_id):
        """Payments that bring every balance in the group back to zero."""
        return settle_up(self.get_balance(group_id))
