"""Author list formatting with the et al. rules."""

from .names import intext_name, reference_name

REFERENCE_LIMIT = 8   # more than this many authors are truncated in the reference list
REFERENCE_KEEP = 6    # ... to the first six, followed by "et al."
INTEXT_LIMIT = 2      # more than two authors are truncated in citations
INTEXT_KEEP = 1       # ... to the first author, followed by "et al."


def truncate(items, limit, keep):
    """Return ``(kept, truncated)``: the first ``keep`` items when there are more than ``limit``."""
    items = list(items)
    if len(items) >= limit:
        return items[:keep], True
    return items, False


def join_and(parts, sep, last_sep):
    if len(parts) == 1:
        return parts[0]
    return sep.join(parts[:-1]) + last_sep + parts[-1]


def reference_authors(names):
    """Author list for the reference list (see README.md)."""
    parts, cut = truncate([reference_name(n) for n in names], REFERENCE_LIMIT, REFERENCE_KEEP)
    if cut:
        return ", ".join(parts) + ", et al."
    return join_and(parts, ", ", ", & ")


def intext_authors(names):
    """Author label used in in-text citations (see README.md)."""
    parts, cut = truncate([intext_name(n) for n in names], INTEXT_LIMIT, INTEXT_KEEP)
    if cut:
        return parts[0] + " et al."
    return join_and(parts, ", ", " & ")
