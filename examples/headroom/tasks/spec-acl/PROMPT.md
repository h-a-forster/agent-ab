Implement the access-policy language below in `acl.py` (a stub now). Follow the specification
exactly; everything in it is checked. Standard library only.

## Interface

```python
class AclError(ValueError): ...

@dataclass(frozen=True)
class Decision:
    allowed: bool
    line: int | None      # 1-based line number of the deciding rule; None for the default

class Policy:
    @classmethod
    def parse(cls, text: str) -> "Policy": ...
    def check(self, user: str | None, action: str, path: str,
              attrs: dict[str, str] | None = None) -> Decision: ...
```

Keep `AclError` and `Decision` as defined in the stub.

## Policy text

Lines are separated by `\n` or `\r\n` and numbered from 1 (every physical line counts, blank
and comment lines included). Each line is stripped; empty lines and lines starting with `#` are
ignored. A line is split into tokens on runs of whitespace. A **name** (user, group, action or
attribute key) is a lowercase ASCII letter followed by zero or more of `a-z`, `0-9`, `_`, `-`.
Any line that does not fit one of the three forms below raises `AclError`, as does every other
violation listed.

1. `default allow` or `default deny`: the decision when no rule applies. At most one such line
   (a second is an error); without one the default is deny.
2. `group <name>: <member> <member> ...`: the second token is the group name immediately followed
   by `:`. At least one member. A member is a user name or `@<group name>` (a nested group). A
   group may be defined once only; groups may be used before they are defined, but every
   referenced group must be defined somewhere in the policy, and a group must not contain itself
   directly or through other groups. A user belongs to a group if listed in it or if they belong
   to a group nested in it (at any depth).
3. A rule: `<effect> <actions> <pattern> to <subjects> [if <cond> [and <cond> ...]]`
   - `<effect>`: `allow` or `deny`.
   - `<actions>`: `*` (any action) or a comma-separated list of action names (no spaces, no empty
     items, `*` not mixed with names).
   - `<pattern>`: a path pattern (below).
   - `<subjects>`: a comma-separated list (no spaces, no empty items) of user names,
     `@<group>` and `*` (anyone, including the anonymous user).
   - each `<cond>` is `<key>=<value>` or `<key>!=<value>`, where `<key>` is a name and
     `<value>` a non-empty string containing no `=` and no `!`.

## Paths and patterns

A request **path** is `/` (the root, zero segments) or `/` followed by one or more non-empty
segments separated by single `/`, with no trailing `/` (so `/a`, `/a/b.txt`; not `a`, `/a/`,
`//a`, `/a//b`). `check` raises `AclError` for any other path, for an `action` that is not a
name, and for a `user` that is neither `None` nor a name.

A **pattern** is written like a path (same rules: `/` alone or `/`-separated non-empty
segments). Pattern segments may use wildcards: `*` matches any run (possibly empty) of
characters within one segment, `?` matches exactly one character within one segment, and a
segment that is exactly `**` matches zero or more whole segments. `**` anywhere other than as a
whole segment is an `AclError`. All other characters match themselves (case-sensitive). The
pattern must match the whole path. Examples: `/docs/**` matches `/docs`, `/docs/a` and
`/docs/a/b`; `/**` matches every path including `/`; `/docs/*` matches `/docs/a` but not
`/docs`; `/a/**/z` matches `/a/z` and `/a/b/c/z`.

## Deciding

A rule **applies** to a request when its pattern matches the path, its actions include the
action (or are `*`), at least one subject matches the user, and all its conditions hold.
Subject matching: a user name matches that user; `@g` matches members of `g`; `*` matches
everyone. The anonymous user (`None`) is matched only by `*`. Condition `k=v` holds when `attrs`
has key `k` with value exactly `v`; `k!=v` holds when `attrs` has no key `k` or its value is not
`v`. `attrs=None` is the same as `{}`.

If no rule applies, the result is `Decision(default_is_allow, None)`. Otherwise each applying
rule gets a **precedence** tuple, compared lexicographically, higher wins:

1. the number of **literal** segments of its pattern (segments containing none of `*`, `?`);
2. the number of segments of its pattern other than `**`;
3. the subject rank for this user: 2 if the user is named directly in the rule's subjects,
   else 1 if the user matched through a group, else 0 (matched only through `*`);
4. the number of conditions;
5. 1 for `deny`, 0 for `allow`.

The rule with the highest precedence decides: `allowed` is `True` for `allow`; `line` is its
line number. When several applying rules share the highest precedence (they then have the same
effect), `line` is the smallest of their line numbers.
