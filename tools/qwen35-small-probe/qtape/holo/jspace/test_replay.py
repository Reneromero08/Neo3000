"""Regression for first-open versus later read-only replay."""
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import unittest

import audit
import entry_audit
import replay_guard


class Replay(unittest.TestCase):
    def test_only_the_reader_repair_is_allowed(self):
        data = Path(audit.__file__).read_bytes()
        old = replay_guard.original_reader(data)
        self.assertEqual(audit.c.sha(old),replay_guard.ORIGINAL)
        with self.assertRaises(ValueError):
            replay_guard.original_reader(data.replace(b"truth = np.sign",b"truth = -np.sign"))

    def test_both_sealed_reports_reproduce(self):
        out = StringIO()
        with redirect_stdout(out):
            audit.main([])
            entry_audit.main([])
        self.assertEqual(out.getvalue().count("verified neo-jspace-20261215"),2)


if __name__=="__main__":
    unittest.main()
