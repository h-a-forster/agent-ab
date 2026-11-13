import unittest
from datetime import datetime, timezone

from logmerge import Source, merge


class Smoke(unittest.TestCase):
    def test_single_app_line(self):
        records, errors = merge([Source("api", "2024-03-05 14:02:07,123 INFO [db] connected\n")])
        self.assertEqual(errors, [])
        (r,) = records
        self.assertEqual(r.ts, datetime(2024, 3, 5, 14, 2, 7, 123000, tzinfo=timezone.utc))
        self.assertEqual((r.level, r.source, r.component, r.message, r.line),
                         ("INFO", "api", "db", "connected", 1))


if __name__ == "__main__":
    unittest.main()
