"""Public synthetic tests. No challenge observations, key, weights, QEMU or model."""
from hashlib import sha256
from pathlib import Path
import sys
import unittest
import unittest.mock
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
import evaluate as ev
from evaluate import p,d,oracle


class LogicalTests(unittest.TestCase):
    def test_wrong_logical_value_alters_commit(self):
        k,v,q=p.pilot()
        h=p.expected(v)
        v[5,0]^=1
        self.assertNotEqual(h,p.expected(v))
        a=oracle.audit(90,bytes(8192),[(k,v,q,None)])[0]
        v[5,0]^=1
        b=oracle.audit(90,bytes(8192),[(k,v,q,None)])[0]
        self.assertEqual(a["receipt"],b["receipt"])
        self.assertNotEqual(a["history"],b["history"])

    def test_independent_wrong_prediction(self):
        k,v,q=p.pilot()
        _,y=oracle.solve(k,v,q)
        y[1,5,3]^=1
        with self.assertRaisesRegex(ValueError,"compact disagreement"):
            oracle.audit(90,bytes(8192),[(k,v,q,y)])

    def test_constant(self):
        x=np.ones((32,8,16))
        self.assertEqual(ev.both(x,x,x)["joint"]["points"],0)
        self.assertEqual(ev.both(x,x,np.zeros_like(x))["base"]["points"],128)

    def test_paired(self):
        x=np.ones((32,8,16))
        a=ev.both(x,-x,x)
        self.assertEqual(a["joint"]["points"],256)
        self.assertEqual(a["p"],2.**-32)
        self.assertTrue(a["passed"])
        z=-x.copy()
        z[10:]=1
        self.assertFalse(ev.both(x,z,x)["passed"])

    def test_coordinates(self):
        x=np.random.default_rng(415).normal(size=(32,32))
        self.assertTrue(np.array_equal(p.address(x),ev.unit_keys(x)))
        with self.assertRaises(ValueError):
            p.address(np.zeros((1,32)))

    def test_different_order(self):
        x=np.arange(16)
        self.assertFalse(np.array_equal(ev.target(x,0),ev.target(x,1)))
        direct=np.fliplr(np.rot90(x.reshape(4,4)))
        self.assertTrue(np.array_equal(ev.target(x,0),direct.ravel()))

    def test_full_mock(self):
        data,labels=d.sample(sha256(b"OP165 mock only").digest())
        rows=p.split(data)
        targets,truth,raw=ev.truth(rows,labels)
        rng=np.random.default_rng(543)
        u=rng.normal(size=(16,32))
        m=rng.normal(size=(16,1024)).astype("<f4")
        events=[]
        trace=[]
        pads=d.file("owners.bin").read_bytes()
        def embed(x):
            j=x@u
            h=(x@m).astype("<f4")
            trace.append((x,h,j))
            return ev.unit_keys(j),ev.unit_keys(h.astype(float)@p.SKETCH)
        for i in range(16):
            jobs=[]
            for clean,cue,change,worlds in rows[2*i:2*i+2]:
                keys=embed(clean)
                for arm,v in enumerate(worlds):
                    k=keys[arm==4]
                    if arm==3:
                        k=k[change]
                    point=cue
                    q=[]
                    for _ in range(3):
                        q.append(embed(point)[arm==4])
                        point=v[oracle.lookup(k,q[-1]),:16]
                    _,y=oracle.solve(k,v,q)
                    embed(y[2])
                    jobs.append((k,v,q,y))
            events.append(oracle.audit(16501+i,pads[8192*i:8192*(i+1)],jobs)[0])
        pilot=(*p.pilot(),None)
        pilots=[oracle.audit(17,sha256(bytes([f])).digest()*256,[pilot],f)[0] for f in range(3)]
        rec=dict(commission=dict(events=pilots,resources={}),chain=dict(events=events,resources={}))
        x,h,j=[np.concatenate(col) for col in zip(*trace,strict=True)]
        pred=np.ldexp(x.reshape(32,224,16)[:,32:].reshape(32,6,4,8,16)[:,:,3].astype(float),-24)
        y=np.vstack([pred.reshape(-1,16),np.zeros((1,16))])
        banks=dict(pilot=dict(y=oracle.solve(*p.pilot())[1]),trace=dict(x=x,h=h,j=j,back=np.arange(len(x))),
                   order=dict(order=np.arange(1537)),outputs=dict(linear=y,residual=y))
        owner=d.file("owners.bin")
        with unittest.mock.patch.object(ev.d,"file",side_effect=lambda k: owner if k=="owners.bin" else Path(__file__)):
            result=ev.analyze(rec,banks,rows,labels)
        self.assertEqual(result["accounting"]["words"],73728)
        self.assertTrue(result["gates"]["mechanical"])
        self.assertTrue(result["gates"]["middle"])
        self.assertTrue(result["gates"]["order"])
        x[40,4]^=1
        with self.assertRaisesRegex(ValueError,"compact disagreement"):
            ev.trace_audit(rec,banks,rows,None)


if __name__=="__main__":
    unittest.main()
