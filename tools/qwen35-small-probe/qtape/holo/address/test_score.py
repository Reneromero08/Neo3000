"""Synthetic votes, closed-form read audit and guard mutations. No science key."""
from pathlib import Path
import sys
import unittest
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parent))
import audit
import score_address as s
import protocol as p
import port_read as reader
import seal
import tap
import test_port
import memory


class Checks(unittest.TestCase):
    def test_counts(self):
        idx=s.draws(96)
        x=np.ones(96)
        self.assertTrue(s.gate(x,.5,idx)["passed"])
        self.assertFalse(s.gate(x,x,idx)["passed"])
        self.assertEqual(s.gate(x,.5,idx)["p"],2**-96)
        self.assertTrue(np.array_equal(s.decision(np.array([-1,-1.e-10,0,1.e-10,1])),[0,.5,.5,.5,1]))
        with self.assertRaises(ValueError):
            s.decision(np.array([np.nan]))

    def test_layout(self):
        a=np.arange(s.N*71*16).reshape(-1,16)
        arrays=s.layout(a)
        self.assertTrue(np.array_equal(np.concatenate([z.reshape(-1,16) for z in arrays]),a))
        with self.assertRaises(ValueError):
            s.layout(a[:-1])

    def test_votes(self):
        rng=np.random.default_rng(45)
        x=rng.normal(size=(s.N,3,16))
        x/=np.linalg.norm(x,axis=2,keepdims=True)
        tags=np.zeros((s.N,6),int)
        tags[:,4:]=rng.integers(0,2,size=(s.N,2))
        values=x[np.arange(s.N)[:,None],tags[:,4,None]^np.arange(2)]
        truth=s.targets(values,tags[:,5])
        rows=np.arange(s.N//2)
        stats,win,y=s.summarize(truth,truth,x[:,2],rows,tags[:,5],s.draws(len(rows)),True)
        self.assertEqual(stats["all_four"],96)
        self.assertEqual(stats["beats_stale"],1)
        self.assertEqual(audit.votes(truth,x,tags,y),s.N*4)
        with self.assertRaises(ValueError):
            audit.votes(truth,x,tags,1-y)
        stats,_,_=s.summarize(truth[:,:,::-1],truth,x[:,2],rows,tags[:,5],s.draws(len(rows)),True)
        self.assertEqual(stats["wins"],0)

    def test_audit(self):
        case=test_port.Port()
        case.setUp()
        keys=np.array([[case.a,case.b]])
        rng=np.random.default_rng(548)
        x=np.concatenate([keys,rng.normal(size=(1,3,16))],axis=1)
        for first in range(2):
            taps=[]
            base=[]
            routes=[]
            for c,swap in np.ndindex(4,2):
                k,i,q=p.schedule(case.a,case.b,first,c,swap)
                ops=tap.program(k,case.v[i],q)
                y=memory.witness(ops,test_port.toy(ops,case.gates),case.gates)[0]
                taps.append(y)
                routes.append([p.route(k,cue,z)[0] for cue,z in zip(q,y,strict=True)])
                base.append(p.signed(k,x[0,2:][i],q))
                ref=np.stack(list(reader.clocks(k,case.v[i],q)))
                self.assertTrue(np.allclose(ref,case.v[[first^swap,1-(first^swap)]],atol=1.e-9))
            b=dict(writes=dict(keys=keys,values=case.v[None],first=np.array([first])),
                   reads=dict(taps=np.stack(taps).reshape(1,4,2,2,16,35),gates=case.gates),
                   control=dict(base=np.stack(base).reshape(1,4,2,2,2,16)),
                   routed=dict(routed=np.stack(routes).reshape(1,4,2,2,2,32)))
            meta=np.array([[0,0,0,0,0,first]])
            self.assertEqual(audit.independent(x,meta,b)["physical_reads"],16)
            b["reads"]["taps"][0,3,0,0,0,0]+=1
            with self.assertRaises(ValueError):
                audit.independent(x,meta,b)

    def test_lock(self):
        with self.assertRaises(ValueError):
            seal.custody("HEAD")
        with self.assertRaises(ValueError):
            seal.opened(b"",bytes(32),dict(key="unrelated"))


if __name__=="__main__":
    unittest.main()
