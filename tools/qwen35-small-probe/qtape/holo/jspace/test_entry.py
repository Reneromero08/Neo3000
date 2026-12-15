"""No weights or private outcomes. Synthetic decisions and boundary checks."""
import unittest
from unittest.mock import patch
import numpy as np

import capture as c
import entry_audit as audit
import entry_local as el


class TestEntry(unittest.TestCase):
    def test_declared_gates_are_conjunctive(self):
        truth = np.ones((128,2))
        arms = {k+"_"+v:w*truth for k in "BC" for v,w in [
            ("early",1),("late",0),("shift",-1),("disabled",0),("cross",0)]}
        arms["raw"] = truth
        good = audit.evaluate(truth,arms)["gates"]
        self.assertTrue(good["transfer"] and good["routing"])
        self.assertFalse(good["beats_bypass"])
        arms["C_cross"] = truth
        changed = audit.evaluate(truth,arms)["gates"]
        self.assertTrue(changed["transfer"])
        self.assertFalse(changed["routing"])
        arms["B_late"] = truth
        self.assertFalse(audit.evaluate(truth,arms)["gates"]["transfer"])

    def test_wire_and_disabled_contamination(self):
        key = bytes(range(32))
        with patch.object(el,"COMMIT",c.sha(key)):
            x,d,q,index = el.sample(key)
            self.assertEqual(len(np.unique(np.vstack([x,d]),axis=0)),256)
            self.assertTrue((q[:,0]!=q[:,1]).all())
            data = dict(on=np.arange(4096).reshape(128,32),off=np.zeros((128,32)))
            msg = el.wire(key,data)
            self.assertEqual(len(msg),65536)
            self.assertTrue(np.array_equal(np.frombuffer(msg,"<f8").reshape(128,64)[:,:32],data["on"][index]))
            data["off"][23,31] = -1
            with self.assertRaises(ValueError):
                el.wire(key,data)


if __name__=="__main__":
    unittest.main()
