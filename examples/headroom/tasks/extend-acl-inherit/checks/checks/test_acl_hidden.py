import unittest

import gatekeep
from gatekeep import (AclError, Policy, PolicyFormatError, Rule, UnknownSubjectError,
                      dump_policy, load_policy)


def fields(rule):
    return None if rule is None else (rule.subject, rule.action, rule.resource, rule.effect)


def sample():
    p = Policy(audit_limit=3)
    p.add_group("dev")
    p.add_group("ops")
    p.add_user("alice", groups=["dev"])
    p.add_user("bob")
    p.allow("group:dev", "doc.read", "/docs")
    p.allow("user:bob", "doc.write", "/docs")
    return p


def base():
    """alice in dev; carol in ops; dave in nothing."""
    p = Policy()
    p.add_group("dev")
    p.add_group("ops")
    p.add_user("alice", groups=["dev"])
    p.add_user("carol", groups=["ops"])
    p.add_user("dave")
    return p


class Existing(unittest.TestCase):
    def test_group_and_user_rules(self):
        p = sample()
        self.assertTrue(p.check("alice", "doc.read", "/docs"))
        self.assertFalse(p.check("bob", "doc.read", "/docs"))
        self.assertTrue(p.check("bob", "doc.write", "/docs"))
        self.assertEqual(p.who_can("doc.read", "/docs"), ["alice"])

    def test_membership_changes(self):
        p = sample()
        p.add_member("bob", "dev")
        self.assertEqual(p.who_can("doc.read", "/docs"), ["alice", "bob"])
        p.remove_member("alice", "dev")
        self.assertEqual(p.who_can("doc.read", "/docs"), ["bob"])

    def test_validation(self):
        p = sample()
        with self.assertRaises(UnknownSubjectError):
            p.allow("group:nope", "doc.read", "/docs")
        with self.assertRaises(AclError):
            p.allow("team:dev", "doc.read", "/docs")
        with self.assertRaises(AclError):
            p.check("alice", "Doc.Read", "/docs")
        with self.assertRaises(UnknownSubjectError):
            p.check("zed", "doc.read", "/docs")
        self.assertEqual(len(p.rules()), 2)

    def test_identical_rule_is_noop(self):
        p = sample()
        first = p.rules()[0]
        again = p.allow("group:dev", "doc.read", "/docs")
        self.assertEqual(again, first)
        self.assertEqual(p.rules(), [first, p.rules()[1]])
        self.assertEqual(len(p.rules()), 2)

    def test_audit(self):
        p = sample()
        for user in ("alice", "bob", "alice", "bob"):
            p.check(user, "doc.read", "/docs")
        p.who_can("doc.read", "/docs")
        self.assertEqual([e.seq for e in p.audit.entries()], [2, 3, 4])
        self.assertEqual(p.audit.summary(), {"alice": (1, 0), "bob": (0, 2)})

    def test_round_trip_and_error_line(self):
        p = load_policy(dump_policy(sample()))
        self.assertTrue(p.check("alice", "doc.read", "/docs"))
        self.assertEqual([str(r) for r in p.rules()], [str(r) for r in sample().rules()])
        with self.assertRaises(PolicyFormatError) as cm:
            load_policy("group dev\n\nallow group:ops doc.read /x\n")
        self.assertEqual(cm.exception.line, 3)

    def test_rule_defaults(self):
        r = Rule("user:bob", "doc.read", "/docs")
        self.assertEqual(r.effect, "allow")
        self.assertEqual(str(r), "allow user:bob doc.read /docs")
        self.assertEqual(str(Rule("role:x", "*", "/", "deny")), "deny role:x * /")


class Roles(unittest.TestCase):
    def setUp(self):
        p = base()
        p.add_role("reader")
        p.add_role("viewer", inherits=["reader"])
        p.add_role("editor", inherits=["viewer"])
        p.add_role("auditor")
        p.allow("role:reader", "doc.read", "/docs")
        p.allow("role:editor", "doc.write", "/docs")
        self.p = p

    def test_transitive_inheritance(self):
        p = self.p
        p.assign("user:dave", "editor")
        self.assertTrue(p.check("dave", "doc.read", "/docs/a"))
        self.assertTrue(p.check("dave", "doc.write", "/docs"))
        p.assign("user:carol", "viewer")
        self.assertTrue(p.check("carol", "doc.read", "/docs"))
        self.assertFalse(p.check("carol", "doc.write", "/docs"))

    def test_roles_through_groups_follow_membership(self):
        p = self.p
        p.assign("group:dev", "viewer")
        self.assertEqual(p.who_can("doc.read", "/docs"), ["alice"])
        p.add_member("dave", "dev")
        self.assertEqual(p.who_can("doc.read", "/docs"), ["alice", "dave"])
        p.remove_member("alice", "dev")
        self.assertFalse(p.check("alice", "doc.read", "/docs"))

    def test_inherit_later_and_multiple_parents(self):
        p = self.p
        p.allow("role:auditor", "log.read", "/logs")
        p.assign("user:dave", "viewer")
        self.assertFalse(p.check("dave", "log.read", "/logs"))
        p.inherit("viewer", "auditor")
        p.inherit("viewer", "auditor")
        self.assertTrue(p.check("dave", "log.read", "/logs"))
        self.assertTrue(p.check("dave", "doc.read", "/docs"))

    def test_cycles(self):
        p = self.p
        p.assign("user:dave", "reader")
        p.allow("role:editor", "doc.delete", "/docs")
        for role, parent in (("reader", "editor"), ("viewer", "editor"), ("auditor", "auditor")):
            with self.subTest(role=role, parent=parent):
                with self.assertRaises(gatekeep.CycleError):
                    p.inherit(role, parent)
        self.assertTrue(issubclass(gatekeep.CycleError, AclError))
        self.assertFalse(p.check("dave", "doc.delete", "/docs"))
        self.assertFalse(p.check("dave", "doc.write", "/docs"))
        p.inherit("auditor", "editor")
        p.assign("user:carol", "auditor")
        self.assertTrue(p.check("carol", "doc.read", "/docs"))

    def test_role_validation(self):
        p = self.p
        with self.assertRaises(AclError):
            p.add_role("viewer")
        with self.assertRaises(UnknownSubjectError):
            p.add_role("x", inherits=["nope"])
        with self.assertRaises(AclError):
            p.add_role("y", inherits=["reader", "reader"])
        with self.assertRaises(AclError):
            p.add_role("Bad")
        with self.assertRaises(UnknownSubjectError):
            p.inherit("viewer", "nope")
        with self.assertRaises(UnknownSubjectError):
            p.inherit("nope", "viewer")
        p.add_role("x")
        p.add_role("y")

    def test_assign_validation(self):
        p = self.p
        with self.assertRaises(UnknownSubjectError):
            p.assign("user:zed", "viewer")
        with self.assertRaises(UnknownSubjectError):
            p.assign("group:nope", "viewer")
        with self.assertRaises(UnknownSubjectError):
            p.assign("user:dave", "nope")
        with self.assertRaises(AclError):
            p.assign("role:editor", "viewer")
        with self.assertRaises(UnknownSubjectError):
            p.allow("role:nope", "doc.read", "/docs")
        self.assertFalse(p.check("dave", "doc.read", "/docs"))

    def test_separate_namespaces(self):
        p = self.p
        p.add_role("dev")
        p.add_role("dave")
        p.allow("role:dev", "build.run", "/ci")
        self.assertFalse(p.check("alice", "build.run", "/ci"))
        p.assign("user:dave", "dev")
        self.assertEqual(p.who_can("build.run", "/ci"), ["dave"])


class Resources(unittest.TestCase):
    def test_hierarchy(self):
        p = base()
        p.allow("user:dave", "doc.read", "/docs")
        self.assertTrue(p.check("dave", "doc.read", "/docs"))
        self.assertTrue(p.check("dave", "doc.read", "/docs/a/b"))
        self.assertFalse(p.check("dave", "doc.read", "/docsx"))
        self.assertFalse(p.check("dave", "doc.read", "/"))
        self.assertFalse(p.check("dave", "doc.read", "/other/docs"))
        p.allow("user:carol", "doc.read", "/")
        self.assertTrue(p.check("carol", "doc.read", "/"))
        self.assertTrue(p.check("carol", "doc.read", "/x/y/z"))

    def test_invalid_paths(self):
        p = base()
        for bad in ("/docs/", "docs", "//docs", "/a//b", "/a/../b", "/a/./b", "/..", "",
                    "/a b", "/a\tb"):
            with self.subTest(bad=bad):
                with self.assertRaises(AclError):
                    p.allow("user:dave", "doc.read", bad)
                with self.assertRaises(AclError):
                    p.check("dave", "doc.read", bad)
        self.assertEqual(p.rules(), [])
        p.allow("user:dave", "doc.read", "/a.b/c-d/..x")
        self.assertTrue(p.check("dave", "doc.read", "/a.b/c-d/..x/y"))


class Actions(unittest.TestCase):
    def test_patterns(self):
        p = base()
        p.allow("user:dave", "doc.*", "/")
        self.assertTrue(p.check("dave", "doc.read", "/a"))
        self.assertTrue(p.check("dave", "doc.page.edit", "/a"))
        self.assertFalse(p.check("dave", "doc", "/a"))
        self.assertFalse(p.check("dave", "docs.read", "/a"))
        p.allow("user:carol", "*", "/x")
        self.assertTrue(p.check("carol", "anything.at.all", "/x/y"))
        self.assertTrue(p.check("carol", "doc", "/x"))

    def test_invalid_patterns(self):
        p = base()
        for bad in ("doc*", "*.read", "doc.*.x", "**", "doc.", ".*", "doc.**"):
            with self.subTest(bad=bad):
                with self.assertRaises(AclError):
                    p.allow("user:dave", bad, "/")
        for query in ("doc.*", "*"):
            with self.assertRaises(AclError):
                p.check("dave", query, "/")
            with self.assertRaises(AclError):
                p.who_can(query, "/")
        self.assertEqual(p.rules(), [])


class Precedence(unittest.TestCase):
    def decide(self, p, user="alice", action="doc.read", resource="/docs/a"):
        d = p.explain(user, action, resource)
        return d.allowed, fields(d.rule)

    def test_default_deny(self):
        p = base()
        d = p.explain("alice", "doc.read", "/docs")
        self.assertIs(d.allowed, False)
        self.assertIsNone(d.rule)
        self.assertTrue(hasattr(gatekeep, "Decision"))

    def test_deny_beats_allow_at_equal_specificity(self):
        p = base()
        p.deny("group:dev", "doc.read", "/docs")
        p.allow("group:dev", "doc.read", "/docs")
        self.assertEqual(self.decide(p), (False, ("group:dev", "doc.read", "/docs", "deny")))
        self.assertEqual(len(p.rules()), 2)

    def test_deeper_resource_wins(self):
        p = base()
        p.deny("user:alice", "doc.read", "/docs")
        p.allow("group:dev", "doc.read", "/docs/a")
        self.assertEqual(self.decide(p), (True, ("group:dev", "doc.read", "/docs/a", "allow")))
        self.assertFalse(p.check("alice", "doc.read", "/docs/b"))
        p.deny("group:dev", "*", "/docs/a/secret")
        self.assertFalse(p.check("alice", "doc.read", "/docs/a/secret/file"))

    def test_depth_beats_action_specificity(self):
        p = base()
        p.allow("user:alice", "doc.read", "/docs")
        p.deny("user:alice", "*", "/docs/a")
        self.assertEqual(self.decide(p), (False, ("user:alice", "*", "/docs/a", "deny")))

    def test_action_literal_count(self):
        p = base()
        p.deny("user:alice", "*", "/docs")
        p.deny("user:alice", "doc.*", "/docs")
        p.allow("user:alice", "doc.page.*", "/docs")
        self.assertTrue(p.check("alice", "doc.page.edit", "/docs/a"))
        self.assertFalse(p.check("alice", "doc.read", "/docs/a"))
        self.assertEqual(self.decide(p, action="doc.read")[1],
                         ("user:alice", "doc.*", "/docs", "deny"))
        p.allow("user:alice", "doc.read", "/docs")
        self.assertTrue(p.check("alice", "doc.read", "/docs/a"))
        p.deny("user:alice", "doc.page.edit", "/docs")
        self.assertFalse(p.check("alice", "doc.page.edit", "/docs/a"))

    def test_action_beats_subject(self):
        p = base()
        p.deny("user:alice", "doc.*", "/docs")
        p.allow("group:dev", "doc.read", "/docs")
        self.assertEqual(self.decide(p), (True, ("group:dev", "doc.read", "/docs", "allow")))

    def test_subject_kind(self):
        p = base()
        p.add_role("r")
        p.assign("group:dev", "r")
        p.deny("role:r", "doc.read", "/docs")
        p.allow("group:dev", "doc.read", "/docs")
        self.assertEqual(self.decide(p)[0], True)
        p.deny("user:alice", "doc.read", "/docs")
        self.assertEqual(self.decide(p), (False, ("user:alice", "doc.read", "/docs", "deny")))
        p.add_member("dave", "dev")
        self.assertTrue(p.check("dave", "doc.read", "/docs/a"))

    def test_resource_beats_subject(self):
        p = base()
        p.deny("user:alice", "doc.read", "/docs")
        p.add_role("r")
        p.assign("user:alice", "r")
        p.allow("role:r", "doc.read", "/docs/a")
        self.assertEqual(self.decide(p)[0], True)

    def test_inherited_role_ranks_like_direct_role(self):
        p = base()
        p.add_role("parent")
        p.add_role("child", inherits=["parent"])
        p.assign("user:alice", "child")
        p.allow("role:child", "doc.read", "/docs")
        p.deny("role:parent", "doc.read", "/docs")
        self.assertEqual(self.decide(p), (False, ("role:parent", "doc.read", "/docs", "deny")))

    def test_earliest_rule_breaks_ties(self):
        p = base()
        p.add_role("r")
        p.assign("user:alice", "r")
        p.allow("role:r", "doc.*", "/docs")
        p.add_group("qa")
        p.add_member("alice", "qa")
        p.allow("group:qa", "doc.*", "/docs")
        p.allow("group:dev", "doc.*", "/docs")
        self.assertEqual(self.decide(p)[1], ("group:qa", "doc.*", "/docs", "allow"))
        p.deny("group:dev", "doc.*", "/docs")
        p.deny("group:qa", "doc.*", "/docs")
        self.assertEqual(self.decide(p)[1], ("group:dev", "doc.*", "/docs", "deny"))
        self.assertEqual(p.explain("alice", "doc.read", "/docs/a").rule, p.rules()[3])

    def test_who_can_with_denies(self):
        p = base()
        p.allow("user:dave", "doc.read", "/")
        p.allow("group:dev", "doc.read", "/")
        p.allow("group:ops", "doc.read", "/")
        p.deny("group:ops", "doc.read", "/docs")
        p.deny("user:dave", "doc.*", "/docs/private")
        self.assertEqual(p.who_can("doc.read", "/docs/x"), ["alice", "dave"])
        self.assertEqual(p.who_can("doc.read", "/docs/private/x"), ["alice"])
        self.assertEqual(p.who_can("doc.read", "/elsewhere"), ["alice", "carol", "dave"])


class DenyRules(unittest.TestCase):
    def test_noop_per_effect_and_revoke(self):
        p = base()
        a = p.allow("user:dave", "doc.*", "/docs")
        d = p.deny("user:dave", "doc.*", "/docs")
        self.assertEqual(fields(d), ("user:dave", "doc.*", "/docs", "deny"))
        self.assertEqual(p.deny("user:dave", "doc.*", "/docs"), d)
        self.assertEqual(p.allow("user:dave", "doc.*", "/docs"), a)
        p.allow("user:dave", "doc.read", "/docs")
        self.assertEqual([fields(r) for r in p.rules()], [
            ("user:dave", "doc.*", "/docs", "allow"),
            ("user:dave", "doc.*", "/docs", "deny"),
            ("user:dave", "doc.read", "/docs", "allow"),
        ])
        self.assertEqual(p.revoke("user:dave", "doc.*", "/docs"), 2)
        self.assertEqual(p.revoke("user:dave", "doc.*", "/docs"), 0)
        self.assertEqual([fields(r) for r in p.rules()],
                         [("user:dave", "doc.read", "/docs", "allow")])

    def test_deny_validation(self):
        p = base()
        with self.assertRaises(UnknownSubjectError):
            p.deny("user:zed", "doc.read", "/docs")
        with self.assertRaises(AclError):
            p.deny("user:dave", "doc.read", "/docs/")
        self.assertEqual(p.rules(), [])


class Audit(unittest.TestCase):
    def test_entries_record_deciding_rule(self):
        p = Policy(audit_limit=10)
        p.add_user("dave")
        p.allow("user:dave", "doc.*", "/docs")
        p.check("dave", "doc.read", "/docs/a")
        p.explain("dave", "doc.read", "/other")
        p.who_can("doc.read", "/docs")
        entries = p.audit.entries()
        self.assertEqual(len(entries), 2)
        self.assertEqual((entries[0].allowed, entries[0].rule), (True, p.rules()[0]))
        self.assertEqual((entries[1].allowed, entries[1].rule), (False, None))
        self.assertEqual([e.seq for e in entries], [1, 2])
        self.assertIsNone(gatekeep.AuditEntry(1, "u", "a", "/", False).rule)


POLICY_TEXT = """\
# roles
group dev
group ops
user alice dev
user carol ops
user dave
role reader
role editor reader   # inherits reader
role auditor
inherit auditor reader
assign group:dev editor
assign user:dave auditor
allow role:reader doc.read /docs
allow role:editor doc.* /docs/drafts
deny group:dev doc.delete /docs
deny user:dave * /docs/hr
allow group:ops * /
"""


class Text(unittest.TestCase):
    def test_load_new_statements(self):
        p = load_policy(POLICY_TEXT)
        self.assertTrue(p.check("alice", "doc.read", "/docs/x"))
        self.assertTrue(p.check("alice", "doc.write", "/docs/drafts/1"))
        self.assertFalse(p.check("alice", "doc.delete", "/docs/x"))
        self.assertTrue(p.check("alice", "doc.delete", "/docs/drafts/1"))
        self.assertTrue(p.check("dave", "doc.read", "/docs/x"))
        self.assertFalse(p.check("dave", "doc.read", "/docs/hr/x"))
        self.assertTrue(p.check("carol", "doc.delete", "/docs"))

    def test_errors_with_lines(self):
        for text, line in (
            ("role a\nrole b a\ninherit a b\n", 3),
            ("role a\n\nrole b a a\n", 3),
            ("user dave\nassign user:dave\n", 2),
            ("user dave\ndeny user:dave doc.read\n", 2),
            ("user dave\nrole r\nassign user:dave r\nallow role:r doc.read /docs/\n", 4),
            ("role a\ninherit a\n", 2),
            ("user dave\nassign user:dave nope\n", 2),
        ):
            with self.subTest(text=text):
                with self.assertRaises(PolicyFormatError) as cm:
                    load_policy(text)
                self.assertEqual(cm.exception.line, line)

    def test_round_trip(self):
        p = load_policy(POLICY_TEXT)
        p.add_role("late")
        p.inherit("reader", "late")
        p.allow("role:late", "log.read", "/logs")
        p.assign("group:ops", "late")
        q = load_policy(dump_policy(p))
        self.assertEqual([fields(r) for r in q.rules()], [fields(r) for r in p.rules()])
        for user in ("alice", "carol", "dave"):
            for action in ("doc.read", "doc.delete", "log.read", "doc.edit"):
                for resource in ("/", "/docs", "/docs/drafts/a", "/docs/hr/b", "/logs/x"):
                    a = p.explain(user, action, resource)
                    b = q.explain(user, action, resource)
                    self.assertEqual((a.allowed, fields(a.rule)), (b.allowed, fields(b.rule)),
                                     (user, action, resource))


if __name__ == "__main__":
    unittest.main()
