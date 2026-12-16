"""Read-only regressions. No guest, new draw, real index edit or network."""
import json
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

import neo_draw_guard as guard

ROOT = Path(__file__).resolve().parents[1]
LAB = ROOT / 'lab'


class DrawTests(unittest.TestCase):
    def test_used_contracts(self):
        for tag in ('neutral-182', 'cal-183', 'swap-184'):
            for step in ('design', 'late'):
                p = LAB / ('neo-infinity-'+tag+'-'+step+'.json')
                with self.subTest(file=p.name):
                    self.assertTrue(guard.reserved(str(p.relative_to(ROOT))))
                    self.assertTrue(guard.looks_like_draw(p.read_bytes()))

    def test_scope(self):
        blob = (LAB/'neo-infinity-swap-184-design.json').read_bytes()
        paths = ['lab/NEO-INFINITY-RELAY-new-DESIGN.json', 'lab/neo-infinity-swap-x-late.json',
                 'lab/branch/neo-new.json', 'lab/neo-other.json', 'lab/other.json',
                 'lab/results.jsonl', 'lab/neo-q38-x-late.json', 'lab/neo-infinity-another-design.json', 'lab/neo-infinity-old-result.json',
                 'src/neo-infinity-next-design.json', 'lab/notes\nwith-newline.md']

        def index(*args):
            if args[0] == 'diff':
                self.assertIn('--cached', args)
                self.assertIn('--no-renames', args)
                self.assertIn('--diff-filter=ACDMT', args)
                return '\0'.join(paths).encode()+b'\0'
            if args[0] == 'ls-files':
                return b'' if args[-1].endswith(paths[3]) else b'tracked'
            if args[0] == 'cat-file':
                data = blob if args[-1] == ':'+paths[2] else b'{}'
                return str(len(data)).encode() if args[1] == '-s' else data
            self.fail(args)

        with patch.object(guard, 'git', side_effect=index):
            self.assertEqual(list(guard.blocked_paths()), paths[:3])

    def test_bad_data(self):
        for raw in (b'{}', b'[]', b'bad', b'{"key":1234}', b'null'):
            self.assertFalse(guard.looks_like_draw(raw))
        self.assertFalse(guard.reserved('lab/closure-summary-attention-carrier-v1.json'))

    def test_preflight_stops_before_contact(self):
        proc = subprocess.run([sys.executable, '-B', str(ROOT/'scripts/neo_draw_guard.py'),
                               '--preflight'], capture_output=True, text=True)
        self.assertEqual(proc.returncode, 1)
        self.assertIn('neural recipient', proc.stderr)

    def test_real_observations(self):
        raw = subprocess.check_output([sys.executable, '-B', '-W', 'error',
                                       str(ROOT/'scripts/neo_relay_counterexample.py')])
        result = json.loads(raw)
        self.assertEqual(result['host_reproduced_frames'], 320)
        self.assertEqual(result['raw_bytes_per_subject'], 64)
        self.assertEqual(result['j_bytes_per_subject'], 256)
        for order in ('DB', 'BD'):
            row = result['same_decoded_input'][order]
            self.assertTrue(row['dependence'])
            self.assertAlmostEqual(row['mse'], .007458816112608637)
            self.assertFalse(result['zero_message'][order]['dependence'])
            self.assertEqual(result['raw_buffer'][order]['mse'], 0.0)


if __name__ == '__main__':
    unittest.main()
