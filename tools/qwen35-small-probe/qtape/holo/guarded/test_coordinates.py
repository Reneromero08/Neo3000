"""Keep the instrumentation change isolated from the earlier numerical result."""
from pathlib import Path
import json
import unittest

import chain_audit as audit
import coordinates as t
import neural_chain
import pipeline


class Coordinates(unittest.TestCase):
    def test_builder(self):
        root=Path(__file__).parent
        build=json.loads((root/"coordinate_build.json").read_bytes())
        previous=json.loads((root/"worker_build.json").read_bytes())
        self.assertEqual(build["coordinate_builder"],audit.hash_file(root/"coordinate_build.py"))
        self.assertEqual(build["builder"],previous["builder"])
        for k,h in previous["artifacts"].items():
            if k.endswith(".a"):
                self.assertEqual(h,build["artifacts"][k])
        self.assertEqual(build["artifacts"]["worker"],t.WORKER)
        self.assertNotEqual(t.WORKER,pipeline.WORKER)
        self.assertEqual(audit.hash_file(neural_chain.__file__),t.DRIVER)

    def test_historical_failure_survives(self):
        stem=neural_chain.ID
        source=(audit.LAB/(stem+".json")).read_bytes()
        old=(audit.LAB/(stem+"-predictions.json")).read_bytes()
        replay=json.loads((audit.LAB/(stem+"-replay.json")).read_bytes())
        self.assertEqual(audit.rt.sha(old),t.PRIOR)
        self.assertTrue(audit.replay_check(replay,source,old))
        result=audit.audit(json.loads(source),old)
        self.assertFalse(result["passed"])
        self.assertEqual(len(result["failures"]),5)
        self.assertTrue(all(f.endswith("/exact") for f in result["failures"]))
        with self.assertRaises(ValueError):
            audit.coordinate_audit(json.loads(source),old,source,old,replay)
