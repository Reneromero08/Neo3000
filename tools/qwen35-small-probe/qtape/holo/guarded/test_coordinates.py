"""Keep the instrumentation change isolated from the earlier numerical result."""
from pathlib import Path
import json
import unittest
import numpy as np

import chain_audit as audit
import coordinates as t
import neural_chain
import pipeline
import pulse
import pulse_audit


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

    def test_preserved_packets_and_replay(self):
        def read(stem):
            return (audit.LAB/(stem+".json")).read_bytes()
        source=read(neural_chain.ID)
        old=read(neural_chain.ID+"-predictions")
        replay=json.loads(read(neural_chain.ID+"-replay"))
        data=json.loads(read(t.ID))
        sealed=read(t.ID+"-predictions")
        def check():
            return audit.coordinate_audit(data,sealed,source,old,replay)
        result=check()
        self.assertTrue(result["passed"] and result["independent_replay"])
        new=json.loads(sealed)
        new["panels"][1]["arms"]["reseed"]["packet"]="0"*64
        sealed=audit.rt.encode(new)+b"\n"
        data["predictions"]=audit.rt.sha(sealed)
        with self.assertRaises(ValueError):
            check()

    def test_intervention_and_digest_consistency(self):
        camera=np.arange(9*1024,dtype="<f4").reshape(9,-1)
        branches=pulse.rows(camera)
        np.testing.assert_equal(branches["B"][3],camera[-1])
        a,b=(neural_chain.tracking(pulse_audit.capture,x) for x in branches.values())
        self.assertEqual(pulse_audit.delta(a,b),[4])
        b["all"]=a["all"]
        with self.assertRaises(ValueError):
            pulse_audit.delta(a,b)
        with self.assertRaises(ValueError):
            pulse.rows(camera[:-1])
        camera[0,0]=float("inf")
        with self.assertRaises(ValueError):
            pulse.rows(camera)

    def test_intervention_packet(self):
        import hashlib
        import struct
        x=np.zeros((8,1024),"<u2")
        w=np.zeros((6144,1024),"<u2")
        k=np.zeros((6144,4),"<f4")
        for name,seed in [("live",17),("guarded",17),("live",0xdeadbeef)]:
            data=pipeline.packet(x,w,k,name,7)
            frame=struct.pack("<8s4I32s2I",b"HOLO140",1,161,0,len(data),
                              hashlib.sha256(data).digest(),seed,0)
            self.assertEqual(hashlib.sha256(frame+data).hexdigest(),
                             pulse.packet_hash(x,w.tobytes(),k.tobytes(),name=="guarded",seed))
