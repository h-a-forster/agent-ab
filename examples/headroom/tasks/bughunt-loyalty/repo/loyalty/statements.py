"""Member statements."""

from collections import namedtuple

Statement = namedtuple("Statement", "member_id as_of tier qualifying_spend next_tier balance expiring")


def statement(account, as_of, days=30):
    """Snapshot of an account on ``as_of`` (see README.md)."""
    return Statement(
        account.member_id,
        as_of,
        account.tier_on(as_of),
        account.qualifying_spend(as_of),
        account.next_tier_gap(as_of),
        account.balance(as_of),
        account.expiring(as_of, days),
    )


def format_statement(st):
    """Plain-text statement, lines joined with ``\\n`` (no trailing newline)."""
    lines = [
        f"Member {st.member_id} - {st.as_of.isoformat()}",
        f"Tier: {st.tier} ({st.qualifying_spend / 100:.2f} qualifying)",
    ]
    if st.next_tier is None:
        lines.append("Top tier reached")
    else:
        name, cents = st.next_tier
        lines.append(f"Spend {cents / 100:.2f} more for {name}")
    lines.append(f"Points: {st.balance}")
    for expires, points in st.expiring:
        lines.append(f"  {points} expire on {expires.isoformat()}")
    return "\n".join(lines)
