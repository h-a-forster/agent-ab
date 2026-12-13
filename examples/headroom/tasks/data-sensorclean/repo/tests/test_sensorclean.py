import unittest
from datetime import datetime, timezone
from decimal import Decimal

from sensorclean import Bucket, process

UTC = timezone.utc


class Smoke(unittest.TestCase):
    def test_one_bucket(self):
        text = "sensor=T1 at=2024-05-01T10:15:00Z value=20.0 unit=C\n"
        rep = process(text, datetime(2024, 5, 1, 10, tzinfo=UTC), datetime(2024, 5, 1, 11, tzinfo=UTC))
        self.assertEqual(rep.rejected, [])
        self.assertEqual(rep.series, {"T1": [Bucket(datetime(2024, 5, 1, 10, tzinfo=UTC), Decimal("20.0"), "m")]})


if __name__ == "__main__":
    unittest.main()
