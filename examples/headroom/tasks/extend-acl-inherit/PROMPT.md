`gatekeep` (read README.md) only has flat allow rules matched exactly. Security now wants
roles with inheritance, hierarchical resources, explicit denies, wildcard actions, and a way
to ask which rule decided. Extend the library; the work touches `names.py`, `models.py`,
`policy.py` (or new modules it uses), `audit.py`, `textfmt.py`, `errors.py` and
`__init__.py`. Everything in README.md stays true except the matching rule under "Default
deny" and the resource syntax, which the rules below replace.

**Errors.** Add `CycleError`, a subclass of `AclError`, exported from `gatekeep`.

**Roles.**
- `Policy.add_role(name, inherits=())`: role names follow the user/group name syntax
  (`AclError` otherwise). `inherits` lists the role's parents, which must already exist
  (`UnknownSubjectError` otherwise); a parent listed twice or a role name that already
  exists raises `AclError`.
- `Policy.inherit(role, parent)` makes `parent` a parent of `role`; both must exist
  (`UnknownSubjectError`). It is a no-op if `parent` already is a parent of `role`. If the
  new edge would create a cycle in the inheritance graph (including `role == parent`), it
  raises `CycleError`.
- A role holds its own rules plus the rules of all its ancestors (parents, their parents,
  and so on).
- `Policy.assign(subject, role)`: `subject` is `user:<name>` or `group:<name>` and must
  exist; `role` must exist (`UnknownSubjectError` for either). A `role:` subject or any other
  invalid subject raises `AclError`. Assigning the same role to the same subject again is a
  no-op.
- The roles that apply to a user are the roles assigned to the user, the roles assigned to
  any group the user currently belongs to, and all ancestors of those roles.
- Rules may now have the subject `role:<name>` (the role must exist,
  `UnknownSubjectError` otherwise). Users, groups and roles are separate namespaces: a role
  may share its name with a user or a group.

**Resources** are now paths: either `/` or one or more `/<segment>`, where a segment is
non-empty, contains no `/` and no whitespace, and is not `.` or `..`. So `/docs/` (trailing
slash), `docs`, `//docs` and `/a/../b` are invalid and raise `AclError`, in rules and in
queries alike. A rule's resource *covers* itself and all its descendants: `/docs` covers
`/docs` and `/docs/a/b`, but not `/docsx` and not `/`. A rule on `/` covers every resource.
A rule's *depth* is the number of segments of its resource (`/` has depth 0, `/docs/a`
depth 2).

**Actions.** Concrete actions keep the old syntax. A rule's action may also be a pattern:
`*` (matches every action) or `<prefix>.*` where `<prefix>` is a valid concrete action and
the pattern matches every action that starts with `<prefix>.` (`doc.*` matches `doc.read`
and `doc.page.edit`, but not `doc` and not `docs.read`). A rule action's *literal count* is
its number of segments for a concrete action, the prefix's number of segments for a
pattern (`doc.page.*` has 2), and 0 for `*`. Queries (`check`, `explain`, `who_can`) take
concrete actions only (`AclError` otherwise). Patterns work with `allow`, `deny` and
`revoke`.

**Deny rules.** `Policy.deny(subject, action, resource)` adds a deny rule; `allow` adds
allow rules as before. `Rule` gains a last field `effect` (`"allow"` or `"deny"`, default
`"allow"`), so `Rule(subject, action, resource)` still works, and `str(rule)` is
`"<effect> <subject> <action> <resource>"`. The "identical rule is a no-op" rule compares
all four fields, so an allow and a deny with the same subject, action and resource coexist.
`revoke(subject, action, resource)` removes the rules of both effects with exactly those
fields and returns how many it removed.

**Decisions.** A rule *applies* to a query `(user, action, resource)` if its subject is the
user, one of the user's groups or one of the roles that apply to the user; its action equals
or matches the queried action; and its resource covers the queried resource. If no rule
applies, the answer is deny. Otherwise the *deciding rule* is the applicable rule that comes
first when ordered by:
1. greater depth;
2. then greater action literal count;
3. then subject kind: `user` before `group` before `role` (a role rule ranks the same whether
   the role is assigned directly, through a group, or inherited);
4. then deny before allow;
5. then earlier position in `rules()`.

The answer is the deciding rule's effect. `Policy.explain(user, action, resource)` returns a
`Decision` (export it from `gatekeep`) with attributes `allowed` (bool) and `rule` (the
deciding `Rule` object as it appears in `rules()`, or `None` when no rule applies).
`check(...)` equals `explain(...).allowed`, and `who_can` follows the same decision rules.
`check` and `explain` raise `UnknownSubjectError` for an unknown user.

**Audit.** `AuditEntry` gains a last field `rule` (the deciding rule, or `None`; default
`None`). `check` and `explain` each record exactly one entry per call (when the policy has
an audit log); `who_can` records none.

**Text format.** New statements, with the same comment, blank-line and field rules:
- `role <name> [<parent> ...]` calls `add_role(name, [parents])`;
- `inherit <role> <parent>`;
- `assign <subject> <role>`;
- `deny <subject> <action> <resource>` (like `allow`).

A wrong number of fields or an unknown keyword raises `PolicyFormatError` with the line, as
before, and so does any `AclError` (including `CycleError`) raised by a statement.
`dump_policy` must write roles, inheritance edges, assignments and rules of both effects so
that `load_policy(dump_policy(p))` has the same `rules()` (same fields, same order) and gives
the same `explain` answer (same `allowed`, deciding rule with the same fields) for every
query.

As before, every call that raises leaves the policy unchanged.
