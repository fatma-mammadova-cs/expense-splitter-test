"""Turn balances into a short list of payments that settles all debts."""


def settle_up(balances):
    """Return payments as (debtor, creditor, amount) tuples.

    Greedy method: the person who owes the most pays the person who is owed
    the most, until everyone is at zero. This needs at most n - 1 payments
    for n people. It is not always the smallest possible number, because
    finding that is much more expensive for large groups.
    """
    remaining = dict(balances)  # do not change the caller's dict
    payments = []
    while any(remaining.values()):
        debtor = min(remaining, key=remaining.get)
        creditor = max(remaining, key=remaining.get)
        amount = min(-remaining[debtor], remaining[creditor])
        payments.append((debtor, creditor, amount))
        remaining[debtor] += amount
        remaining[creditor] -= amount
    return payments
