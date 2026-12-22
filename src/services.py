"""Business logic of the Expense Splitter."""
from decimal import Decimal

from sqlalchemy import insert, select
from sqlalchemy.exc import IntegrityError

from errors import NotFoundError, ValidationError
from factory import get_split_strategy
from models import Expense, Group, Member
from settlement import settle_up
from splits import to_money
from storage import Storage, expenses, groups, members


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
    def create_group(self, user_id, name):
        name = _clean_text(name, "Group name")
        with self._storage.engine.begin() as db:
            result = db.execute(insert(groups).values(owner_id=user_id, name=name))
        return Group(id=result.inserted_primary_key[0], name=name)

    @staticmethod
    def _load(db, row):
        """Build a Group, with members and expenses, from its database row."""
        group = Group(id=row.id, name=row.name)
        for m in db.execute(select(members).where(
                members.c.group_id == row.id).order_by(members.c.id)):
            group.members.append(Member(m.name))
        for e in db.execute(select(expenses).where(
                expenses.c.group_id == row.id).order_by(expenses.c.id)):
            group.expenses.append(Expense(
                id=e.id, paid_by=e.paid_by, amount=Decimal(e.amount),
                description=e.description, split_type=e.split_type,
                shares={n: Decimal(v) for n, v in e.shares.items()},
            ))
        return group

    def list_groups(self, user_id):
        with self._storage.engine.connect() as db:
            rows = db.execute(select(groups).where(
                groups.c.owner_id == user_id).order_by(groups.c.id)).all()
            return [self._load(db, row) for row in rows]

    def get_group(self, user_id, group_id):
        """Another user's group is reported as not found, so ids leak nothing."""
        with self._storage.engine.connect() as db:
            row = db.execute(select(groups).where(
                groups.c.id == group_id, groups.c.owner_id == user_id)).first()
            if row is None:
                raise NotFoundError(f"Group {group_id} not found.")
            return self._load(db, row)

    def add_member(self, user_id, group_id, name):
        group = self.get_group(user_id, group_id)
        name = _clean_text(name, "Member name")
        duplicate = ValidationError(f"'{name}' is already in this group.")
        if name.lower() in (m.lower() for m in group.member_names):
            raise duplicate
        try:
            with self._storage.engine.begin() as db:
                db.execute(insert(members).values(
                    group_id=group_id, name=name, name_key=name.lower()))
        except IntegrityError:  # added by another request in the meantime
            raise duplicate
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
    def add_expense(self, user_id, group_id, paid_by, amount, description="",
                    participants=None, split_type="equal", details=None):
        group = self.get_group(user_id, group_id)

        amount = to_money(amount)
        if amount <= 0:
            raise ValidationError("Amount must be greater than zero.")

        paid_by = _clean_text(paid_by, "paid_by")
        self._require_member(group, paid_by)
        participants = self._resolve_participants(group, participants)
        description = _clean_text(description, "Description", required=False)

        strategy = get_split_strategy(split_type)
        shares = strategy.split(amount, participants, details)

        with self._storage.engine.begin() as db:
            result = db.execute(insert(expenses).values(
                group_id=group_id, paid_by=paid_by, amount=str(amount),
                description=description, split_type=strategy.name,
                shares={n: str(v) for n, v in shares.items()},
            ))

        return Expense(
            id=result.inserted_primary_key[0],
            paid_by=paid_by,
            amount=amount,
            description=description,
            split_type=strategy.name,
            shares=shares,
        )
    def list_expenses(self, user_id, group_id):
        return self.get_group(user_id, group_id).expenses

    # ---- balances -----------------------------------------------------
    def get_balance(self, user_id, group_id):
        """Positive = the member is owed money. Negative = the member owes."""
        group = self.get_group(user_id, group_id)
        balances = {name: Decimal("0.00") for name in group.member_names}
        for expense in group.expenses:
            balances[expense.paid_by] += expense.amount
            for person, share in expense.shares.items():
                balances[person] -= share
        return balances

    def settle_up(self, user_id, group_id):
        """Payments that bring every balance in the group back to zero."""
        return settle_up(self.get_balance(user_id, group_id))
