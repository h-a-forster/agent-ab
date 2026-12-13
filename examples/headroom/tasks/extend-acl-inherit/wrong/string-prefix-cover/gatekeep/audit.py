"""A bounded log of access decisions."""

from dataclasses import dataclass


@dataclass(frozen=True)
class AuditEntry:
    """One decision. ``seq`` counts from 1 over the life of the log (never reused)."""

    seq: int
    user: str
    action: str
    resource: str
    allowed: bool
    rule: object = None


class AuditLog:
    """Keeps the newest ``limit`` entries, oldest first."""

    def __init__(self, limit=1000):
        if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1:
            raise ValueError("audit limit must be an int >= 1")
        self.limit = limit
        self._entries = []
        self._seq = 0

    def record(self, user, action, resource, allowed, **extra):
        self._seq += 1
        entry = AuditEntry(self._seq, user, action, resource, allowed, **extra)
        self._entries.append(entry)
        if len(self._entries) > self.limit:
            del self._entries[0]
        return entry

    def entries(self, user=None, allowed=None):
        """Entries oldest first, optionally only one user's and/or one outcome."""
        return [e for e in self._entries
                if (user is None or e.user == user) and (allowed is None or e.allowed == allowed)]

    def denied(self):
        return self.entries(allowed=False)

    def summary(self):
        """``{user: (allowed_count, denied_count)}`` over the retained entries, sorted by user."""
        counts = {}
        for e in self._entries:
            a, d = counts.get(e.user, (0, 0))
            counts[e.user] = (a + 1, d) if e.allowed else (a, d + 1)
        return dict(sorted(counts.items()))

    def clear(self):
        """Drop all entries; ``seq`` keeps counting."""
        self._entries = []

    def __len__(self):
        return len(self._entries)
