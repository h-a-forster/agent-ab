"""Glob patterns for a single file name, compiled to regular expressions.

Supported syntax:

* `*`       any run of characters (possibly empty)
* `?`       exactly one character
* `[...]`   one character from a set: `[abc]`, ranges `[a-z0-9]`, negated `[!abc]`. A `]`
            right after `[` or `[!` is a literal member; a `-` first or last is literal.
            A `[` without a closing `]` is a literal `[`.

Everything else matches itself. Matching is case-sensitive. A name never contains `/`,
and no wildcard matches `/`.
"""

import re


def _parse_class(tokens, i):
    """Parse a character class starting at tokens[i] == ('[', False).

    Tokens are (char, escaped) pairs. Returns (regex, next_index) or None if the class is
    not closed.
    """
    j = i + 1
    negate = False
    if j < len(tokens) and tokens[j] == ("!", False):
        negate = True
        j += 1
    members = []
    first = True
    while j < len(tokens):
        if tokens[j] == ("]", False) and not first:
            break
        members.append(tokens[j])
        first = False
        j += 1
    else:
        return None
    out = []
    k = 0
    while k < len(members):
        if k + 2 < len(members) and members[k + 1] == ("-", False):
            lo, hi = members[k][0], members[k + 2][0]
            if lo <= hi:
                out.append(f"{re.escape(lo)}-{re.escape(hi)}")
            k += 3
        else:
            out.append(re.escape(members[k][0]))
            k += 1
    body = "".join(out)
    if negate:
        return f"[^/{body}]", j + 1
    if not body:
        return "(?!)", j + 1
    return f"(?:(?!/)[{body}])", j + 1


def translate_tokens(tokens):
    """Regex source for a single name given as (char, escaped) tokens."""
    out = []
    i = 0
    while i < len(tokens):
        ch, escaped = tokens[i]
        if escaped:
            out.append(re.escape(ch))
            i += 1
        elif ch == "*":
            out.append("[^/]*")
            i += 1
        elif ch == "?":
            out.append("[^/]")
            i += 1
        elif ch == "[":
            parsed = _parse_class(tokens, i)
            if parsed is None:
                out.append(re.escape("["))
                i += 1
            else:
                regex, i = parsed
                out.append(regex)
        else:
            out.append(re.escape(ch))
            i += 1
    return "".join(out)


def translate(pattern):
    """Regex source (without anchors) for a single-name glob (no escapes)."""
    return translate_tokens([(ch, False) for ch in pattern])


def compile_glob(pattern):
    return re.compile(translate(pattern), re.DOTALL)
