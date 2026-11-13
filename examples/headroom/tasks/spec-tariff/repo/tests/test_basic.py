import unittest

from tariff import bill

FLAT = {"bands": [{"name": "all", "from": "00:00", "to": "24:00", "rate": "20"}]}


class Basic(unittest.TestCase):
    def test_flat(self):
        b = bill(FLAT, [(0, 60, 1500)], 1)
        self.assertEqual(b.total_cents, 30)
        self.assertEqual(b.wh_by_band, {"all": 1500})
        self.assertEqual(b.unmetered_minutes, 1440 - 60)


if __name__ == "__main__":
    unittest.main()
