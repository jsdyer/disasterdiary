import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import import_cdd as cdd  # noqa: E402


class HistoricalEdition(unittest.TestCase):
    def setUp(self):
        self.events = json.loads((ROOT / 'web' / cdd.EVENTS).read_bytes())
        self.by_id = {e['id']: e for e in self.events}

    def test_independent_checks(self):
        cdd.verify(ROOT / 'web')
        self.assertEqual(len(self.by_id), 1048)
        self.assertEqual(cdd.LOCK['sourceRows'], 1048 + 5 + 392 + 44 + 1)
        self.assertEqual(self.by_id[1081]['place'], 'Southern Saskatchewan')
        self.assertIsNone(self.by_id[1384]['end'])
        self.assertEqual(self.by_id[1587]['deaths'], 3)
        self.assertIsNone(self.by_id[1587]['cost'])
        self.assertEqual(self.by_id[1135]['evacuated'], 90000)
        self.assertEqual(self.by_id[277]['cost'], 4635720433)
        self.assertEqual(self.by_id[489]['cost'], 2805156.51)
        self.assertIsNone(self.by_id[376]['injured'])
        self.assertEqual(len(self.by_id[517]['provinces']), 13)
        self.assertNotIn(386, self.by_id)

    def test_duplicate_id_bad_totals_dates_and_impact_fail(self):
        original = self.events[0]
        for updates in ({'id': self.events[1]['id']}, {'type': 'WF'}, {'end': '1900-01-01'},
                        {'cost': -1}, {'evacuated': 0.5}, {'deaths': 'NULL'}, {'provinces': ['ZZ']}):
            with self.subTest(updates=updates), self.assertRaises(ValueError):
                cdd.validate([{**original, **updates}, *self.events[1:]])
        with self.assertRaises(ValueError):
            cdd.transform([[1, 'Incident', 'Conflict', None, None, None]] * 2)

    def test_broken_download_or_silent_value_drift_cannot_replace_valid_data(self):
        with tempfile.TemporaryDirectory() as td:
            web = Path(td) / 'web'
            shutil.copytree(ROOT / 'web', web)
            with self.assertRaisesRegex(ValueError, 'Workbook changed'):
                cdd.install(b'<html>partial</html>', web)
            cdd.verify(web)
            path = web / cdd.EVENTS
            path.write_bytes(path.read_bytes().replace(b'4068678000', b'4068678001'))
            with self.assertRaisesRegex(ValueError, 'Event data changed'):
                cdd.verify(web)

    def test_presets_follow_the_source_record(self):
        with tempfile.TemporaryDirectory() as td:
            web = Path(td) / 'web'
            shutil.copytree(ROOT / 'web', web)
            path = web / 'config.json'
            config = json.loads(path.read_bytes())
            config['notes']['1586'] = {'title': 'Another event', 'date': '2022-09-13'}
            config['featured'].append(1586)
            path.write_text(json.dumps(config))
            cdd.verify(web)
            config['notes']['1586']['date'] = '2022-09-14'
            path.write_text(json.dumps(config))
            with self.assertRaisesRegex(ValueError, 'Stale event'):
                cdd.verify(web)

    def test_serial_day_and_not_reported_values(self):
        self.assertEqual(cdd.excel_day(117), '1900-04-26')
        self.assertEqual(cdd.number(0), 0)
        self.assertIsNone(cdd.number('NULL'))
        with self.assertRaises(ValueError):
            cdd.number('')
