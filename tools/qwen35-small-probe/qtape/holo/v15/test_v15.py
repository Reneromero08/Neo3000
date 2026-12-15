"""No model, VM or network. Public receipts plus synthetic counterexamples."""
from copy import deepcopy
import hashlib
from itertools import product
import struct
import unittest

import numpy as np

import panel as p
import frames
import radix
import scoring
import statistics_j as stats
import verify_all
import wire
import witness as wit


class Arithmetic:
    """Emulate only the integer contract, including fixed-point conversions."""
    def multiply(self,x,a,b,seed):
        x,e=wire.fixed(x)
        a,d=wire.fixed(a.T)
        b,j=wire.fixed(b.T)
        out=[]
        for u in x:
            y,sa=wire.collapse(u,a)
            z,sb=wire.collapse(y,b)
            out.append(np.ldexp(z.astype(float),e+d+j+sa+sb))
        return np.array(out)


def program(op,data,row):
    seed=17
    raw=struct.pack("<8s4I32s2I",b"HOLO140",1,op,0,len(data),hashlib.sha256(data).digest(),seed,0)+data
    h=wit.sha(raw)
    original=wire.marked(seed)
    result=dict(opcode=op,initrd_sha256=h,tape_restored_exact=True,sha_tape_before=original,
                sha_tape_after=original,accepted=True,rows=[dict(row,index=0,closed=original)])
    return raw,dict(seed=seed,packet=h,receipt=result)


def fixture():
    a,b,x=np.array([[-3]],"<i4"),np.array([[7]],"<i4"),np.array([-2],"<i4")
    z,y=np.array([6]),np.array([42])
    row=dict(input=wire.marked(17,x),latent=wire.marked(17,x,z),output=wire.marked(17,x,z,y),
             a=0,b=0,vector=struct.pack("<i",42).hex())
    return program(57,wire.header(1,1,1,1)+a.tobytes()+b.tobytes()+x.tobytes(),row)


class Q26(unittest.TestCase):
    def test_maximum_product_bank(self):
        z=np.full(1024,2**26,dtype=np.int32)
        m=np.stack([z,-z])
        out,k=wire.collapse(z,m)
        self.assertEqual(k,36)
        self.assertEqual(list(out),[2**26,-2**26])
        self.assertEqual(wit.dot(tuple(z.tolist()),tuple(m.ravel().tolist())),(tuple(out),k))

    def test_shift_after_sum_and_ties(self):
        x=np.array([1,1])
        a=np.array([[2**26,1],[-2**26,-1],[1,-1],[0,-1]])
        z,k=wire.collapse(x,a)
        self.assertEqual(k,1)
        self.assertEqual(list(z),[2**25+1,-2**25-1,0,-1])

    def test_unsafe_shapes_and_nonfinite(self):
        with self.assertRaises(ValueError):
            wire.fixed([np.inf])
        with self.assertRaises(ValueError):
            wire.collapse(np.array([1]),np.array([[2**26+1]]))
        with self.assertRaises(ValueError):
            wire.collapse(np.zeros(1025),np.zeros((1,1025)))
        with self.assertRaises(ValueError):
            wire.Link.guard(None,np.zeros((1,16)),np.full((1,16),np.nan))

    def test_bf16_interleaved_scales(self):
        rng=np.random.default_rng(123)
        x,W=[(frames.bf16(rng.normal(size=shape)).astype("<u4")<<16).view("<f4")
             for shape in ((19,1024),(1024,16))]
        y,meta=radix.radix(Arithmetic(),x,W,17)
        self.assertTrue(all(k>=3 for k in meta["limbs"]))
        self.assertEqual(y.tobytes(),(x.astype(float)@W).astype("<f4").tobytes())

    def test_single_edge_rounding(self):
        words=np.array([[0,2**24+1,2**24+3,2**25-1,-2**25+1,2**53+2**29+1]],object)
        got=radix.merge(words,-24)
        self.assertEqual(got.tobytes(),wit.nearest(words,-24).tobytes())
        self.assertNotEqual(got[0,-1],np.float32(float(words[0,-1])*2.**-24))

    def test_split_rejects_loss_or_unbounded_range(self):
        for case in (np.pi,np.inf,2.**-80):
            with self.assertRaises(ValueError):
                radix.split(np.array([[case,1.]]))
        with self.assertRaises(ValueError):
            radix.single(1,-145)

    def test_negative_zero_distance(self):
        self.assertEqual(wit.order(0)-wit.order(0x80000000),1)


class Proof(unittest.TestCase):
    def test_valid_guest_vector(self):
        self.assertEqual(wit.inspect(*fixture())["y"],[(42,)])

    def test_malicious_trace(self):
        for field in ["input","latent","output","vector","a","b","closed","index"]:
            raw,trace=fixture()
            row=trace["receipt"]["rows"][0]
            row[field]=1 if field in ("a","b","index") else "00"*32
            with self.subTest(field=field),self.assertRaises(ValueError):
                wit.inspect(raw,trace)

    def test_packet_swap_and_tag_corruption(self):
        raw,t=fixture()
        for i in [0,12,24,56,60,len(raw)-1]:
            v=raw[:i]+bytes([raw[i]^1])+raw[i+1:]
            with self.assertRaises(ValueError):
                wit.inspect(v,t)
            fake=deepcopy(t)
            fake["packet"]=fake["receipt"]["initrd_sha256"]=wit.sha(v)
            with self.assertRaises(ValueError):
                wit.inspect(v,fake)

    def test_single_ulp_edge(self):
        x=np.asarray([1.,-2.],"<f4").view("<u4")
        y=x.copy()
        y[-1]^=1
        for tolerance in (0,1):
            target=y if tolerance else x
            raw,t=program(55,wire.header(1,2,epoch=tolerance)+x.tobytes()+y.tobytes(),
                dict(prefix=wire.marked(17,x),draft=wire.marked(17,y),ulp=1,flinch=1-tolerance,
                     selected=wire.marked(17,target),vector=target.tobytes().hex(),recovered=wire.marked(17,x)))
            self.assertEqual(wit.inspect(raw,t)["rolls"],1-tolerance)
            t["receipt"]["rows"][0]["flinch"]=tolerance
            with self.assertRaises(ValueError):
                wit.inspect(raw,t)

    def test_correlated_votes(self):
        for bad in ("same","zero","stale","dup","invalid","opposite"):
            v=np.array([[i+1,15,0xbf800000,1] for i in range(3)],"<u4")
            if bad!="same":
                j,k={"zero":(2,0),"dup":(0,1),"stale":(1,14),"opposite":(2,0x3f800000),"invalid":(3,0)}[bad]
                v[2,j]=k
            choice=-int(bad=="same")
            raw,t=program(58,wire.header(1,3,epoch=15)+v.tobytes(),
                          dict(claims=wire.marked(17,v),vector=struct.pack("<i",choice).hex()))
            self.assertEqual(wit.inspect(raw,t)["y"],[choice])
            t["receipt"]["rows"][0]["vector"]="01000000"
            with self.assertRaises(ValueError):
                wit.inspect(raw,t)

    def test_subject_exchange_against_enumeration(self):
        d=np.array([.5,.5,.25,0,-.25,.75,-.5])
        p0=sum(np.dot(s,d)>=sum(d) for s in product((-1,1),repeat=len(d)))/2**len(d)
        self.assertEqual(p0,stats.exact(d))
        self.assertEqual(stats.exact(np.zeros(128)),1.)

    def test_no_implicit_credit_for_abstaining(self):
        d=scoring.selective(np.zeros((2,2)),np.ones((2,2)))
        self.assertIsNone(d["precision"])
        self.assertEqual(d["yield_rate"],0)

    def test_closed_key_and_wire(self):
        with self.assertRaises(ValueError):
            p.panel(bytes(32))
        with self.assertRaises(ValueError):
            p.wire(dict(shared=np.ones((128,32)),off=np.ones((128,32))),np.arange(128))

    def test_illicit_compact_promotion(self):
        b=verify_all.load("beta")
        b["arms"]["rank6"]["compact"]=True
        with self.assertRaisesRegex(ValueError,"precision gates"):
            verify_all.check_beta(b)

    def test_exact_gate_hidden_drift(self):
        b=verify_all.load("beta")
        b["arms"]["radix"]["hidden"]["digest"]="0"*64
        with self.assertRaisesRegex(ValueError,"selection"):
            verify_all.check_beta(b)

    def test_sealed_evidence(self):
        verify_all.audit()


if __name__=="__main__":
    unittest.main()
