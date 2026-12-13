import unittest

from gatekeep import AclError, Policy, PolicyFormatError, UnknownSubjectError, dump_policy, load_policy


def sample():
    p = Policy(audit_limit=3)
    p.add_group("dev")
    p.add_group("ops")
    p.add_user("alice", groups=["dev"])
    p.add_user("bob")
    p.allow("group:dev", "doc.read", "/docs")
    p.allow("user:bob", "doc.write", "/docs")
    return p


class Decisions(unittest.TestCase):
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

    def test_validation(self):
        p = sample()
        with self.assertRaises(UnknownSubjectError):
            p.allow("group:nope", "doc.read", "/docs")
        with self.assertRaises(AclError):
            p.allow("team:dev", "doc.read", "/docs")
        with self.assertRaises(AclError):
            p.check("alice", "Doc.Read", "/docs")
        self.assertEqual(len(p.rules()), 2)

    def test_audit(self):
        p = sample()
        for user in ("alice", "bob", "alice", "bob"):
            p.check(user, "doc.read", "/docs")
        p.who_can("doc.read", "/docs")
        self.assertEqual([e.seq for e in p.audit.entries()], [2, 3, 4])
        self.assertEqual(p.audit.summary(), {"alice": (1, 0), "bob": (0, 2)})


class Text(unittest.TestCase):
    def test_round_trip(self):
        p = load_policy(dump_policy(sample()))
        self.assertTrue(p.check("alice", "doc.read", "/docs"))
        self.assertEqual([str(r) for r in p.rules()], [str(r) for r in sample().rules()])

    def test_error_line(self):
        with self.assertRaises(PolicyFormatError) as cm:
            load_policy("group dev\n\nallow group:ops doc.read /x\n")
        self.assertEqual(cm.exception.line, 3)


if __name__ == "__main__":
    unittest.main()
