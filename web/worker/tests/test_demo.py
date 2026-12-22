from datetime import datetime, timezone
import unittest

from src.services.demo import sample, NAMES
from src.utils.parse import parse_reading


class DemoTests(unittest.TestCase):
    def test_minute_boundaries_and_profiles(self):
        now = datetime.now(timezone.utc)
        minute = int(now.timestamp() // 60) * 60
        for name in NAMES:
            status, data = sample(name, minute)
            self.assertEqual((status, data), sample(name, minute + 59))
            self.assertNotEqual(data, sample(name, minute + 60)[1])
            row = parse_reading(data, now)
            if name == 'demo-station':
                self.assertIsNone(row.battery)
                self.assertGreater(row.metrics['co2'], 0)
                self.assertTrue(row.metrics['external_power'])
            else:
                self.assertGreater(row.battery, 0)
                self.assertIsNone(row.metrics)
