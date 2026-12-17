"""Offline checks only. Set DIGITS to also rebuild the public input witness."""
import hashlib
import json
import os
from pathlib import Path
import unittest

from verify import BUILD, HERE, LAB, parse, verify

RAW = (LAB/'neo-parking-position.txt').read_bytes()


class ParkingTests(unittest.TestCase):
    def test_identity(self):
        self.assertEqual(verify(RAW), json.loads((LAB/'neo-parking-position.json').read_bytes()))
        for name in ('build.py', 'probe.inc', 'pack.h'):
            self.assertEqual(hashlib.sha256((HERE/name).read_bytes()).hexdigest(), BUILD[name])

    def test_control_failure_stays_failed(self):
        with self.assertRaises(ValueError):
            parse((LAB/'neo-parking-v1.txt').read_bytes())

    def test_implications(self):
        result = parse(RAW)
        self.assertEqual([a['positions'] for a in result['arms']], [19, 11, 11])
        self.assertEqual([result[k] for k in ('saved_vs_native','saved_vs_admission',
                                             'fresh_inference_credit')], [1, 0, 0])
        self.assertEqual(result['arms'][1]['headroom'] - result['state_bytes'], 785660)

    def test_reject_inconsistent_rows(self):
        rows = RAW.splitlines()
        for line, field, bad in (
            (0,3,'f'*64), (1,2,'324808897'), (1,3,'1048577'), (2,3,'1'),
            (3,2,'324808896'), (3,3,'0'), (3,4,'0'), (3,5,'3'),
            (3,9,'f'*64), (4,3,'15'), (4,11,rows[4].split()[9].decode()),
            (5,1,'50'), (5,2,'524289'), (5,3,'none')
        ):
            altered = rows.copy()
            cells = altered[line].split()
            cells[field] = bad.encode()
            altered[line] = b' '.join(cells)
            with self.subTest(line=line, field=field), self.assertRaises(ValueError):
                parse(b'\n'.join(altered))

    def test_service(self):
        prefix, meta = RAW.rstrip().rsplit(b'\n', 1)
        for key in ('exit','swap','peak','model','inputs','worker','oom','oom_kill','oom_group_kill'):
            obj = json.loads(meta)
            (obj if key in obj else obj['events'])[key] = 1
            with self.subTest(key=key), self.assertRaises(ValueError):
                parse(prefix+b'\n'+json.dumps(obj).encode())

    def test_seal(self):
        with self.assertRaisesRegex(ValueError, 'different receipt'):
            verify(RAW.replace(b'8426474', b'8426473'))

    @unittest.skipUnless(os.environ.get('DIGITS'), 'local scikit-learn digits file optional')
    def test_panel(self):
        from contact import panel
        self.assertEqual(hashlib.sha256(panel(Path(os.environ['DIGITS']))).hexdigest(), BUILD['inputs'])


if __name__ == '__main__':
    unittest.main()
