"""Public end-to-end exercise with a known isometry instead of a neural net."""
from pathlib import Path
import sys
import unittest
import json
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parent))
import analyse as a
from analyse import c
import checks as public
from catcas import blocks,sha
HOST=None


def mock():
    raw,labels=c.scenes(bytes.fromhex(sha(b"167 engineering only")))
    rows=c.p.split(raw)
    gen=np.random.default_rng(167)
    mat=np.linalg.qr(gen.standard_normal((32,16)))[0].T.copy()
    pads=gen.bytes(65536)
    xs,js=[],[]
    def project(x):
        xs.append(x)
        js.append(np.ldexp(x.astype(float),-24)@mat)
        return js[-1]
    def send(seed,pad,jobs):
        return public.public_batch(HOST,pad,seed-16601,jobs)
    events,taps=blocks(rows,pads,c.p,project,send)
    x=np.concatenate(xs)
    trace=dict(x=x,j=np.concatenate(js),back=np.arange(len(x)))
    t,traffic=c.replay(raw,pads,events,trace,taps,HOST)
    end=taps["terminal"]
    packets,order,q,ok=c.arrange(t,end,bytes.fromhex(sha(b"public queries")))
    bank={role:np.frombuffer(packet,"<f8").reshape(c.runner.SLOTS[role][1:])
          for role,packet in packets.items()}
    def dot(u):
        return (u[:,:16]*u[:,16:]).sum(1)
    sample=bank["neural"]
    packet=np.column_stack((sample[:,:32]@mat.T,sample[:,32:]))
    def digest(u):
        return np.array([list(bytes.fromhex(sha(y.tobytes()))) for y in u],np.uint8)
    z=bank["direct"]@mat.T
    outputs=dict(neural=dict(score=dot(packet),cut=packet[:1024,16],states=digest(packet),
                            sealed=digest(packet[:1024,16:])),
                 camera=dict(score=dot(bank["camera"])),direct=dict(residual=z,linear=z))
    measured,target,fixed,partial=a.physical(rows,labels,t,end,trace)
    return (target,fixed,partial,q,ok,order,outputs),measured,(raw,pads,events,trace,taps)


class Check(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fixture,cls.physical,cls.raw=mock()

    def test_complete(self):
        v=a.score(*self.fixture)
        self.assertTrue(all(self.physical["gates"].values()))
        self.assertTrue(v["decision"]["primary"])
        self.assertTrue(v["decision"]["absolute_criterion"])
        self.assertEqual(v["decision"]["base"]["mixed"]["points"],256)
        self.assertEqual(v["edge_cut_identical"],512)
        self.assertTrue(all(v["controls"][k]["mixed"]["points"]==256 for k in
                            ("camera","residual","linear","compact")))
        self.assertEqual(v["controls"]["cut"]["mixed"]["points"],128)
        self.assertEqual(self.physical["words"],73728)
        self.assertEqual(self.physical["admitted"],4608)
        json.dumps([v,self.physical],allow_nan=False)

    def test_cut(self):
        z=self.fixture[-1]
        bad=dict(z,neural=dict(z["neural"],sealed=z["neural"]["sealed"].copy()))
        bad["neural"]["sealed"][0,1]^=1
        with self.assertRaisesRegex(ValueError,"edge cut"):
            a.score(*self.fixture[:-1],bad)

    def test_missing_or_reordered(self):
        z=self.fixture[-2]
        bad=dict(z,neural=z["neural"].copy())
        bad["neural"][0]=bad["neural"][1]
        with self.assertRaisesRegex(ValueError,"permutation"):
            a.score(*self.fixture[:-2],bad,self.fixture[-1])

    def test_substitution(self):
        z=self.fixture[-1]
        bad=dict(z,neural=dict(z["neural"],score=-z["neural"]["score"]))
        test=a.score(*self.fixture[:-1],bad)
        self.assertFalse(test["decision"]["primary"])
        self.assertFalse(test["decision"]["absolute_criterion"])
        self.assertEqual(test["decision"]["base"]["mixed"]["points"],0.)

    def test_occupant(self):
        raw,pads,events,trace,taps=self.raw
        with self.assertRaises(ValueError):
            c.replay(raw,bytes([pads[0]^1])+pads[1:],events,trace,taps)

    def test_next_call(self):
        raw,pads,events,trace,taps=self.raw
        bogus=dict(trace,x=trace["x"].copy())
        bogus["x"][40,0]^=1
        with self.assertRaisesRegex(ValueError,"input handoff"):
            c.replay(raw,pads,events,bogus,taps)

    def test_late_questions(self):
        raw,pads,events,trace,taps=self.raw
        t,_=c.replay(*self.raw)
        def sample(n):
            return c.arrange(t,taps["terminal"],bytes([n])*32)
        a1,b1,q1,ok1=sample(1)
        a2,b2,q2,ok2=sample(2)
        self.assertEqual(a1,sample(1)[0])
        self.assertFalse(np.any((q1==q2).all(-1)))
        self.assertTrue(np.array_equal(ok1,ok2))
        self.assertTrue(all(a1[k]!=a2[k] for k in a1))
        for buf in [a1,a2]:
            x=np.frombuffer(buf["neural"],"<f8").reshape(3072,48)
            self.assertEqual(len(np.unique(x[:,-16:],axis=0)),512)


if __name__=="__main__":
    HOST=sys.argv.pop(1)
    unittest.main()
