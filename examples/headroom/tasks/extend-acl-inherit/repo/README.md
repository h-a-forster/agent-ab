# gatekeep

Users, groups and access rules, with an optional audit log and a plain-text policy format.

```python
from gatekeep import Policy

p = Policy(audit_limit=100)
p.add_group("dev")
p.add_user("alice", groups=["dev"])
p.allow("group:dev", "doc.read", "/docs")
p.check("alice", "doc.read", "/docs")      # True
p.check("alice", "doc.write", "/docs")     # False (default deny)
p.who_can("doc.read", "/docs")             # ['alice']
p.audit.entries()                          # two AuditEntry records
```

* `names.py`      validation of names, subjects (`user:<name>`, `group:<name>`), actions, resources
* `models.py`     `Rule`
* `directory.py`  `Directory`: users, flat groups, memberships
* `policy.py`     `Policy`: rules and decisions (`check`, `who_can`)
* `audit.py`      `AuditLog`, `AuditEntry`
* `textfmt.py`    `load_policy(text)`, `dump_policy(policy)`
* `errors.py`     `AclError`, `UnknownSubjectError`, `PolicyFormatError`

## Invariants

- Names (users, groups) match `[a-z][a-z0-9_-]*`. Actions are dotted lowercase names
  (`doc.read`, `admin.user_create`). Invalid names, subjects, actions or resources raise
  `AclError`; a rule naming a user or group that does not exist raises
  `UnknownSubjectError`, and so does a decision about an unknown user.
- Default deny. `check(user, action, resource)` is true only if a rule for the user or one
  of its groups names exactly that action and resource.
- `rules()` lists rules in the order they were added; adding an identical rule again is a
  no-op that returns the existing rule.
- `check` records exactly one audit entry per call (when the policy has an audit log);
  `who_can` and anything else never write to the log. The log keeps the newest
  `audit_limit` entries and `seq` numbers are never reused.
- `load_policy(dump_policy(p))` behaves exactly like `p`. Errors while loading are
  `PolicyFormatError` with the 1-based `line`.
- Every call that raises leaves the policy unchanged.

Run the tests with `python -m unittest discover -s tests -t .`.
