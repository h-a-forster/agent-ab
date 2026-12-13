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


def _parse_class(text, i):
    """Parse a character class starting at text[i] == '['.

    Returns (regex, next_index) or None if the class is not closed.
    """
    j = i + 1
    negate = False
    if j < len(text) and text[j] == "!":
        negate = True
        j += 1
    members = []
    first = True
    while j < len(text):
        ch = text[j]
        if ch == "]" and not first:
            break
        members.append(ch)
        first = False
        j += 1
    else:
        return None
    out = []
    k = 0
    while k < len(members):
        if k + 2 < len(members) and members[k + 1] == "-":
            lo, hi = members[k], members[k + 2]
            if lo <= hi:
                out.append(f"{re.escape(lo)}-{re.escape(hi)}")
            k += 3
        else:
            out.append(re.escape(members[k]))
            k += 1
    body = "".join(out)
    if negate:
        return f"[^/{body}]", j + 1
    if not body:
        return "(?!)", j + 1
    return f"(?:(?!/)[{body}])", j + 1


def translate(pattern):
    """Regex source (without anchors) for a single-name glob."""
    out = []
    i = 0
    while i < len(pattern):
        ch = pattern[i]
        if ch == "*":
            out.append("[^/]*")
            i += 1
        elif ch == "?":
            out.append("[^/]")
            i += 1
        elif ch == "[":
            parsed = _parse_class(pattern, i)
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


def compile_glob(pattern):
    return re.compile(translate(pattern), re.DOTALL)
