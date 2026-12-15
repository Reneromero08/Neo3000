"""No models, network, labels in services or VM launches required."""
from copy import deepcopy
from pathlib import Path
import sys
import unittest
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parent))
import capture
import cross_capture
import cross_design
import cross_score
import design
import diagnostic
import mechanism
import review
import row_wire
import score
import tape


class Geometry(unittest.TestCase):
    def test_matched_speed_different_momentum(self):
        def track(h):
            r=np.sqrt(1-h*h)
            t=np.arange(8)*np.arccos((np.cos(.2)-h*h)/r**2)
            z=np.column_stack((r*np.cos(t),r*np.sin(t),np.full(8,h)))
            return score.path((z@z.T)[None],list(range(8)))
        a,b=track(0),track(.8)
        self.assertAlmostEqual(a["speed"],b["speed"],13)
        self.assertLess(a["turn"],1e-7)
        self.assertGreater(b["turn"],.04)

    def test_oriented_tensor_oracle(self):
        z=np.random.default_rng(47).normal(size=(8,32))
        z/=np.linalg.norm(z,axis=1,keepdims=True)
        recorded=score.path((z@z.T)[None],list(range(8)))
        def L(a,b):
            angle=np.arccos(a@b)
            return angle*(np.outer(a,b)-np.outer(b,a))/np.sin(angle)
        for i in range(6):
            a,b,c=z[i:i+3]
            size=np.linalg.norm(L(a,b)-L(b,c))/np.sqrt(2)
            self.assertAlmostEqual(size,recorded["changes"][i],12)
            _,w,info=tape.geometry(z[i:i+3])
            self.assertAlmostEqual(size,info["norm"],12)
            self.assertLessEqual(abs(size-np.linalg.norm(w/2**40)),info["bound"])

    def test_memoryless_does_not_pass(self):
        x,l=design.design(bytes(32))
        g,_=score.project(x)
        result,_=score.analyze(g[24:72],l[24:72],.12,np.random.default_rng(2).integers(24,size=(900,24)))
        self.assertAlmostEqual(result["direct"]["ratio"][0],1.,12)
        self.assertFalse(result["passed"])
        self.assertFalse(result["half"])

    def test_undefined_angles_and_zero_response(self):
        with self.assertRaises(ValueError):
            score.angles(np.array([-1.]))
        self.assertFalse(score.directional(np.r_[np.nan,np.ones(23)],np.arange(24)[None])["passed"])
        self.assertEqual(score.signs(np.array([1.,0.,-1.])),[1,2,.75])
        self.assertFalse(score.transfer(np.ones(24),np.ones(24),np.arange(24)[None],True)["passed"])

    def test_paired_design(self):
        x,l=design.design(bytes(32))
        self.assertEqual(len(mechanism.frames(x)),48)
        for k in range(3):
            for n in range(design.ARCH[k]):
                a,b=np.flatnonzero((l[:,0]==k)&(l[:,1]==n))
                np.testing.assert_array_equal(x[a,l[a,4:6],3],x[b,l[b,6:8],3])
                np.testing.assert_array_equal(x[a,l[a,6:8],3],x[b,l[b,4:6],3])

    def test_independent_past_and_future(self):
        x,l=cross_design.design(bytes(32))
        cells=np.empty((24,2,2),int)
        cells[tuple(l[:,:3].T)]=np.arange(96)
        z=x[cells]
        np.testing.assert_array_equal(z[:,0,:,0,3:],z[:,1,:,0,3:])
        np.testing.assert_array_equal(z[:,:,0,0,:4],z[:,:,1,0,:4])
        idx=np.random.default_rng(1).integers(24,size=(500,24))
        for axis in ("past","future"):
            r=np.ones((24,2,2))
            if axis=="past":
                r[:,1,:]=2
            else:
                r[:,:,1]=2
            answers=cross_score.contrasts(r,idx)["tests"]
            self.assertEqual({s for s,v in answers.items() if v["passed"]},{"straight",axis})

    def test_packet_validation(self):
        x=np.zeros((8,6144),"<f4")
        q=np.zeros((3,32),"<i4")
        with self.assertRaises(ValueError):
            tape.packet([0]*192,x,x,q,0)
        self.assertEqual(len(tape.packet(range(192),x,x,q,0)),394400)

    def test_causal_isolation(self):
        self.assertRaises(ValueError,mechanism.discover,np.zeros(1))
        z=np.zeros((8,6144),"<f4")
        groups=[list(range(i,i+192)) for i in (0,192,384)]
        clean,pulse,omit,keep,matched,random=mechanism.patches(z,1+z,groups)
        np.testing.assert_array_equal(omit+keep,pulse)
        self.assertFalse(np.any(keep*matched+keep*random+matched*random))

    def test_row_isolation(self):
        sys.path.insert(0,str(Path(__file__).resolve().parent.parent/"v15"))
        import wire
        rng=np.random.default_rng(20)
        p=dict(basis=rng.normal(size=(16,8)),emit=rng.normal(size=(8,4)))
        z=rng.normal(size=(8,16))
        a=row_wire.independent_rows(wire,z,p)
        z[-1]*=1e5
        b=row_wire.independent_rows(wire,z,p)
        np.testing.assert_array_equal(a[:-1],b[:-1])
        self.assertFalse(np.array_equal(a[-1],b[-1]))


class Evidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rec,cls.bank=review.read_inputs()

    def test_original(self):
        review.main()

    def test_disjoint_followup(self):
        cross_score.main()

    def test_wrong_key(self):
        self.assertRaises(ValueError,review.recover,bytes(32))

    def test_extra_arm_or_swapped_prediction(self):
        z=self.bank["q_j"].copy()
        z[[1,2]]=z[[2,1]]
        self.assertRaises(ValueError,review.validate,self.rec,dict(self.bank,q_j=z))

    def test_tape_fault_and_parity_forgery(self):
        for action in ("fault","change","restore","guest","receiver"):
            rec=deepcopy(self.rec)
            arms=rec["tape"]["rows"][0]["arms"]
            if action=="fault":
                arms[3]["delta"]="00"
            if action=="change":
                arms[0]["downstream"]=arms[2]["downstream"]
            if action=="restore":
                arms[0]["after"]="00"
            if action=="guest":
                rec["tape"]["module"]="00"
            if action=="receiver":
                rec["decode"]["package"]="00"
            with self.assertRaises(ValueError):
                review.validate(rec,self.bank)

    def test_posthoc(self):
        r=diagnostic.run()
        self.assertEqual(r["primary"]["posthoc"]["positive"],23)
        self.assertEqual(r["replica"]["posthoc"]["positive"],22)


if __name__=="__main__":
    unittest.main()
