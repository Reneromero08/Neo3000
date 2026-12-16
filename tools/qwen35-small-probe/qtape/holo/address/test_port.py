"""Synthetic finite-channel tests. No sealed examples, model or host services."""
from pathlib import Path
import json
import sys
import unittest
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parent))
import material as m
import memory
import protocol as pr
import tap


def toy(ops,gates):
    states=np.zeros((16,128,128),"<f4")
    for q,k,v in ops:
        states*=np.exp(gates[0,:,None,None])
        residual=v-np.einsum("ijk,ik->ij",states,k)
        states+=gates[1,:,None,None]*np.einsum("ij,ik->ijk",residual,k)
        out=np.einsum("ijk,ik->ij",states,q)/np.sqrt(128.)
        yield states.copy(),out.astype("<f4"),gates


class Port(unittest.TestCase):
    def setUp(self):
        rng=np.random.default_rng(5882)
        self.a,self.b=np.linalg.qr(rng.normal(size=(16,2)))[0].T
        self.v=rng.normal(size=(3,32))
        pilot=json.loads(m.file("engineering.json").read_bytes())
        self.gates=np.array(pilot["gates"],"<f4")

    def test_protocol(self):
        for cell in range(4):
            for swap in (0,1):
                for first in (0,1):
                    k,idx,q=pr.schedule(self.a,self.b,first,cell,swap)
                    order=[swap^first,1-(swap^first)]
                    expect=self.v[order]
                    ops=tap.program(k,self.v[idx],q)
                    self.assertFalse(ops[-2:,1:].any() or ops[:-2,0].any() or ops[-3].any())
                    read,error,_=memory.witness(ops,toy(ops,self.gates),self.gates)
                    self.assertLess(error.max(),2.e-5)
                    for cue,r,truth in zip(q,read,expect,strict=True):
                        (direct,hat),stats=pr.route(k,cue,r)
                        self.assertLess(np.linalg.norm(hat-truth)/np.linalg.norm(truth),1.e-3)
                        if cell==0:
                            self.assertTrue(np.allclose(direct,truth,atol=1.e-5))
                    signed,dual=pr.signed(k,self.v[idx,:16],q)
                    self.assertTrue(np.allclose(dual,expect[:,:16]))
                    if not cell:
                        self.assertTrue(np.allclose(signed,expect[:,:16]*np.array([.4,.5])[[first,1-first],None]))

    def test_guards(self):
        ops=tap.program(np.stack((self.a,self.b)),self.v[:2],np.stack((self.b,self.a)))
        with self.assertRaises(ValueError):
            pr.route(np.stack((self.a,self.b)),self.a,np.zeros((16,35)))
        history=list(toy(ops,self.gates))
        history[1][0][4,99,99]=1
        with self.assertRaises(ValueError):
            memory.witness(ops,history,self.gates)
        with self.assertRaises(ValueError):
            pr.route(np.stack((self.a,self.b)),self.a+self.b,np.ones((16,35)))

    def test_payload_isolation(self):
        k,idx,q=pr.schedule(self.a,self.b,0,3,0)
        p=tap.program(k,self.v[idx],q)
        empty=p.copy()
        empty[:,2,:,:32]=0
        out=[memory.witness(z,toy(z,self.gates),self.gates)[0] for z in (p,empty)]
        self.assertFalse(out[1][:,:,:32].any())
        self.assertTrue(np.array_equal(out[0][:,:,32:],out[1][:,:,32:]))

    def test_lost_rank(self):
        k,idx,q=pr.schedule(self.a,self.b,0,3,1)
        ops=tap.program(k,self.v[idx],q)
        flat=self.gates.copy()
        flat[0]=-.01
        r=memory.witness(ops,toy(ops,flat),flat)[0]
        for j in range(2):
            _,stats=pr.route(k,q[j],r[j])
            self.assertGreater(stats[0],.1)


if __name__=="__main__":
    unittest.main()
