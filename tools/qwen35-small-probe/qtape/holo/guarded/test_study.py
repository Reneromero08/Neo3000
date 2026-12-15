"""Small public fixtures for blinding, semantics, interventions and statistics."""
import itertools
import json
from pathlib import Path
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

import numpy as np

import mpnet
import panels as p
import pipeline
import runtime
import score_study as score
import study
import j_witness
import position_sender as pos


class Controlled(unittest.TestCase):
    def test_explicit_coordinates(self):
        build=json.loads(Path(pos.__file__).with_name("position_taps_build.json").read_bytes())
        self.assertEqual(build["artifacts"]["capture"],pos.TAPS)
        self.assertEqual(p.sha(Path(pos.__file__).read_bytes()),p.SENDER)
        self.assertEqual(p.SENDER,j_witness.SENDER)
        self.assertEqual(pos.STUDY,p.sha(Path(study.__file__).read_bytes()))
        r=dict(controller=p.SENDER,runtime=pos.RUNTIME,study=pos.STUDY,prior=pos.PRIOR,
               capture=dict(hidden=pos.HIDDEN,taps=pos.TAPS,historical=True),
               words=576*5*1024,differences=0,resources=dict(boots=0,oom=0,swap=0))
        self.assertTrue(pos.proof(r,p.SENDER))
        self.assertFalse(pos.proof(dict(r,differences=1),p.SENDER))
        d=dict(controller=p.SENDER,study=pos.STUDY,positions="proof",calibration="cal",
               capture=dict(taps=pos.TAPS))
        p.bound(d,"sender","cal","proof")
        for role,proof in [("receiver","proof"),("sender","different")]:
            with self.assertRaises(ValueError):
                p.bound(d,role,"cal",proof)

    def test_custody_checks(self):
        for name in p.KEYS:
            for role in ("sender","receiver"):
                attempt = SimpleNamespace(name=p.ID+"-"+name+"-"+role)
                link = Mock()
                link.seal.return_value = {"trace":p.sha(b"fixture")}
                with patch.object(Path,"is_symlink",return_value=False), \
                     patch.object(Path,"read_bytes",autospec=True,return_value=b"fixture") as read:
                    study.trace(link,42,attempt)
                    read.assert_called_once_with(Path("relay")/(attempt.name+".trace"))
                    link.seal.assert_called_once_with(42,p.ID+"-"+name,role)
                    read.return_value = b"corrupt"
                    with self.assertRaises(ValueError):
                        study.trace(link,42,attempt)

    def test_isolation(self):
        files = [f"bin/g-j_source-{k}" for k in ("a"*14,"b"*14)]
        deny = files+[f"relay/{p.ID}-{k}-sender.{ext}" for k in p.KEYS for ext in ("json","trace")]
        attempt = SimpleNamespace(name=p.ID+"-shift-receiver")
        with patch.object(Path,"samefile",return_value=True) as mounted, \
             patch.object(Path,"glob",return_value=files), \
             patch.object(Path,"open",autospec=True,side_effect=PermissionError) as reader:
            study.isolation(runtime,attempt,deny)
            self.assertEqual({str(call.args[0]) for call in reader.call_args_list},set(deny+["models"]))
            for bad in [deny[1:],deny+deny[:1],deny[:-1]+[deny[-1].replace(".trace","-sender.trace")]]:
                with self.assertRaises(ValueError):
                    study.isolation(runtime,attempt,bad)
            reader.side_effect=None
            with self.assertRaises(ValueError):
                study.isolation(runtime,attempt,deny)
            mounted.return_value=False
            with self.assertRaises(ValueError):
                study.isolation(runtime,attempt,deny)

    def test_no_partial_opening(self):
        fixture=np.zeros((p.N,2))
        names=("live","dense","null","rotate","late","severed","cross","swap")
        data=dict(scores={k:dict.fromkeys(names,fixture) for k in "BCD"},donor=fixture)
        p.check_scores(data)
        for bad in (fixture[:-1],fixture+np.nan):
            data["scores"]["D"]["live"]=bad
            with self.assertRaises(ValueError):
                p.check_scores(data)
        data["scores"]["D"].pop("live")
        with self.assertRaises(ValueError):
            p.check_scores(data)

    def test_argument_order(self):
        api = Mock(need=runtime.need,MIXED=runtime.MIXED)
        api.pin.return_value = Path(study.__file__)
        meta=dict(controller="ctrl",guest=runtime.MIXED)
        with patch.object(study,"runtime",return_value=api), \
             patch.object(study,"parameters",return_value=({},meta)), \
             patch.object(study,"receiver") as receiver:
            args=["cal","wire","query"]+["deny"]*6
            study.main("shift-receiver",*args,"ctrl")
            self.assertEqual(receiver.call_args.args[5:],tuple(args))
            with self.assertRaises(ValueError):
                study.main("shift-receiver",*args[:-1],"ctrl")
            with self.assertRaises(ValueError):
                study.main("shift-receiver","ctrl",*args)

    def test_commitments(self):
        for k in p.KEYS:
            with self.assertRaises(ValueError):
                p.panel(bytes(32),k)
        with self.assertRaises(ValueError):
            p.draw(bytes(32),"retry")
        self.assertEqual(p.ID,study.ID)
        self.assertEqual(study.MPNET,p.sha(Path(mpnet.__file__).read_bytes()))

    def test_draw(self):
        for k in p.KEYS:
            x,order,q = p.draw(bytes(32),k)
            np.testing.assert_array_equal(np.sort(order),np.arange(p.N))
            np.testing.assert_allclose(np.linalg.norm(x,axis=1),1)
            self.assertFalse(np.array_equal(order,np.arange(p.N)))
            np.testing.assert_array_equal(q[::2],q[1::2])
            np.testing.assert_array_equal(np.count_nonzero(q,axis=2),np.tile([1,2],(p.N,1)))
            self.assertFalse(np.any(q[:,0]*q[:,1]))
            self.assertFalse(np.any(q[:,:,8:]))
            np.testing.assert_allclose(np.linalg.norm(q,axis=2),1)
            self.assertFalse(np.any((q*x[order,None,:]).sum(-1)==0))

    def test_channel(self):
        x = np.arange(p.N*32,dtype=float).reshape(p.N,32)
        idx = np.arange(p.N)[::-1]
        raw = p.channel({"shared":x.tolist()},idx)
        np.testing.assert_array_equal(np.frombuffer(raw,"<f8").reshape(p.N,32),x[idx])
        for wrong in (x[:,:-1], x*0, x*np.nan):
            with self.assertRaises(ValueError):
                p.channel({"shared":wrong},idx)

    def test_coefficient(self):
        rng = np.random.default_rng(781)
        for shape in [(16,5),(5,16)]:
            a = rng.normal(size=shape)
            y = rng.normal(size=len(a))
            ridge = .01*np.sum(a*a)/min(a.shape)
            gold = np.linalg.solve(a.T@a+ridge*np.eye(shape[1]),a.T@y)
            np.testing.assert_allclose(study.fit_readout(a,y),gold,atol=1e-11)
        with self.assertRaises(ValueError):
            study.fit_readout(np.zeros((3,4)),np.zeros(3))

    def test_intervention(self):
        class Link:
            @staticmethod
            def guard(a,b):
                return a, (a.view("<u4")!=b.view("<u4")).any(1)
        a = np.ones((32,384))
        for fault in (False,True):
            y,count = study.protect(runtime,Link,a,a,fault)
            np.testing.assert_array_equal(y,a)
            self.assertEqual(count,32*int(fault))
        with self.assertRaises(ValueError):
            study.protect(runtime,Link,a,a+1e-10,False)

    def test_inference_units(self):
        z = np.asarray([.125,0.,-.25,.75,.375])
        exact = sum(np.dot(z,flip)>=z.sum() for flip in itertools.product((-1,1),repeat=len(z)))/32
        self.assertEqual(score.exact_p(z),exact)
        self.assertEqual(score.exact_p(np.zeros(64)),1)
        self.assertEqual(score.exact_p(np.ones(64)),2.**-64)
        with self.assertRaises(ValueError):
            score.exact_p(np.asarray([.2]))
        self.assertEqual(score.pairs(np.ones((p.N,2))).shape,(64,))

    def test_synthetic_scorer(self):
        x,idx,q = p.draw(bytes(32),"shift")
        x=x[idx]
        y=(x[:,None,:]*q).sum(-1)
        a=dict(live=y,dense=y,cross=y[:,::-1],swap=y[np.arange(p.N)^1],null=0*y,
               rotate=-y,late=y,severed=0*y)
        b=dict(donor=y,scores={name:a for name in "BCD"},
               details={name:dict(sign_differences=0) for name in "BCD"})
        tests={}
        with patch.object(score.st,"interval",return_value=None):
            out=score.evaluate("shift",x,q,b,tests)
        self.assertEqual(len(tests),21)
        self.assertEqual(out["D"]["arms"]["live"]["points"],256)
        self.assertEqual(out["B"]["arms"]["rotate"]["points"],0)
        self.assertEqual(out["C"]["arms"]["null"]["points"],128)
        b["scores"]["B"]["swap"]=y
        with patch.object(score.st,"interval",return_value=None):
            with self.assertRaises(ValueError):
                score.evaluate("shift",x,q,b,{})

    def test_mpnet_indices(self):
        pos,bias = mpnet.positions(2)
        np.testing.assert_array_equal(pos,[2,3])
        np.testing.assert_array_equal(bias,[[0,17],[1,0]])
        with self.assertRaises(ValueError):
            mpnet.positions(3)

    def test_tile_order(self):
        x = np.arange(6*128,dtype="<f4").reshape(6,128)
        import hashlib
        h = hashlib.sha256(b"".join(hashlib.sha256(z.tobytes()).digest()
                                   for z in [x[:,:64],x[:,64:]])).hexdigest()
        self.assertEqual(pipeline.stage(x),h)
        self.assertNotEqual(pipeline.stage(x[::-1]),h)
        self.assertNotEqual(pipeline.stage(x[:,::-1]),h)

    def test_six_step_packet(self):
        x=np.zeros((6,1024),"<u2")
        w=np.ones((64,1024),"<u2")
        k=np.ones((64,4),"<f4")
        raw=pipeline.packet(x,w,k,"live",7)
        self.assertEqual(len(raw),32+6*2048+64*2064)
        for args in [(x,w[1:],k,"live",7),(x,w,k,"live",64),(x,w,k,"other",7),
                     (x.astype(float),w,k,"live",7)]:
            with self.assertRaises(ValueError):
                pipeline.packet(*args)
