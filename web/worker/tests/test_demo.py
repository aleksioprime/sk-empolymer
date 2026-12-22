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

    def test_weekday_trends_and_consistency(self):
        # Monday midnight in Moscow.
        start = datetime(2026, 12, 20, 21, tzinfo=timezone.utc).timestamp()
        rows = [sample('demo-station', start + i * 60) for i in range(1440)]
        for status, data in rows:
            self.assertEqual(status['brightness_pct'], data['brightness_pct'])
            self.assertLessEqual(data['pm03'], data['pm1'])
            self.assertLessEqual(data['pm1'], data['pm25'])
            self.assertLessEqual(data['pm25'], data['pm10'])
            self.assertTrue(0 <= data['activity_pct'] <= 100)
        for key in ('pm25', 'tvoc', 'temp', 'hum', 'co2', 'activity_pct', 'objects'):
            self.assertGreater(len({d[key] for _, d in rows}), 1)
        self.assertGreater(rows[550][1]['co2'], rows[230][1]['co2'] + 200)
        for key, limit in [('temp', .4), ('hum', 1.2), ('co2', 75)]:
            values = [d[key] for _, d in rows]
            self.assertLess(max(abs(a-b) for a,b in zip(values, values[1:])), limit)
