import sys
from pathlib import Path
import unittest

import numpy as np

import mp_trace as m
root = Path(__file__).resolve().parent
sys.path[:0] = [str(root.parent/"guarded"),str(root.parent/"v15")]
try:
    import mpnet
    import wire
finally:
    del sys.path[:2]


class Diagnostic(unittest.TestCase):
    def test_controls(self):
        a=np.array([[1.,2.],[.3,1.],[.31,.8],[.32,.7]])
        b=a.copy()
        b[1:3,0]*=-1
        self.assertEqual(m.controls(a,b),([(1,0),(2,0)],[(3,0),(0,0)]))

    def test_scale_groups(self):
        rng=np.random.default_rng(71)
        p={"Da":rng.normal(size=(33,16)),"Db":rng.normal(size=(16,7))}
        p["Ddense"]=p["Da"]@p["Db"]
        z=rng.normal(size=(16,32))
        z[:8]*=100
        pat=m.pathway(wire,z,p)
        np.testing.assert_allclose(pat["dense"],pat["rank"],atol=1e-10)
        np.testing.assert_allclose(pat["dense"],pat["live"],atol=.003)
        self.assertTrue(np.array_equal(pat["live"][:8],m.pathway(wire,z[:8],p)["live"]))

    def test_double_reference(self):
        rng=np.random.default_rng(72)
        def normal(*shape):
            return rng.normal(0,.01,shape).astype("<f4")
        w={"embeddings.position_embeddings.weight":normal(4,768),
           "encoder.relative_attention_bias.weight":normal(32,12)}
        w["embeddings.LayerNorm.weight"]=np.ones(768,"<f4")
        w["embeddings.LayerNorm.bias"]=normal(768)
        matrix=normal(768,768)
        for i in range(12):
            p=f"encoder.layer.{i}."
            for op in ["attention.attn."+key for key in "qkvo"]+["output.dense","intermediate.dense"]:
                w[p+op+".weight"]=matrix
                w[p+op+".bias"]=normal(768)
            for op in ("attention","output"):
                w[p+op+".LayerNorm.weight"]=np.ones(768,"<f4")
                w[p+op+".LayerNorm.bias"]=normal(768)
        x=normal(2,2,768)
        actual=m.higher(w,x)
        np.testing.assert_allclose(actual[0],mpnet.independent(w,x[0]),atol=1e-10)
        native=mpnet.blocks(w,mpnet.embed(w,x))
        np.testing.assert_allclose(actual,native,atol=1e-5)
        np.testing.assert_allclose(m.higher(w,native,12),native,atol=0)


class Receipt(unittest.TestCase):
    def test_original_and_counterfactual(self):
        import trace_audit
        out=trace_audit.run()
        for name,count,last in (("shift",11,3),("replica",5,1)):
            v=out[name+"_flips"]
            self.assertEqual(out[name+"_replay_max"],0)
            self.assertEqual((v["f32"],v["f64"],v["last"]),(count,0,0))
            self.assertEqual(v["through"],{"4":0,"8":0,"11":last})
            self.assertEqual(out[name+"_controls"]["f32"],0)
            self.assertEqual(v["first_query"],[1]*count)

    def test_tamper(self):
        import json
        import trace_audit as a
        def load():
            return json.loads((a.LAB/(m.ID+".json")).read_bytes())
        r=load()
        r["panels"]["replica"]["cases"].pop()
        with self.assertRaisesRegex(ValueError,"selection"):
            a.audit(r)
        r=load()
        r["panels"]["shift"]["traces"]["dense"]["score"][0]*=-1
        with self.assertRaisesRegex(ValueError,"replay"):
            a.audit(r)
