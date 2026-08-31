"""Shared allocation for invoice status, dashboard and rendered balances."""
from decimal import Decimal


def line_coverage(schedule, payments) -> dict[int, Decimal]:
    owed = {line: Decimal(str(amount)) for line, amount in schedule}
    coverage = {line: Decimal("0") for line in owed}
    unallocated = Decimal("0")
    for line, amount in payments:
        amount = Decimal(str(amount))
        if line in coverage:
            coverage[line] += amount
        else:
            unallocated += amount
    # Older ledgers may contain unallocated refunds or payments exceeding a
    # single line. Carry surplus forward; refunds reopen the last paid lines.
    for line in owed:
        if coverage[line] > owed[line]:
            unallocated += coverage[line] - owed[line]
            coverage[line] = owed[line]
        elif coverage[line] < 0:
            unallocated += coverage[line]
            coverage[line] = Decimal("0")
    lines = list(owed) if unallocated >= 0 else list(reversed(owed))
    for line in lines:
        if unallocated >= 0:
            applied = min(unallocated, owed[line] - coverage[line])
        else:
            applied = -min(-unallocated, coverage[line])
        coverage[line] += applied
        unallocated -= applied
    return coverage
