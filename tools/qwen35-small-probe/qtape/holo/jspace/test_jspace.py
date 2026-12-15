"""Synthetic fixtures only. No model files, remote access, private key or guest."""
import hashlib
from itertools import product
import struct
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

import bridge as br
import capture as c
import custody
import frames as f
import neural as nn
import packet
import statistics_j as st

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import packet_check as legacy


class Mechanism(unittest.TestCase):
    def setUp(self):
        self.rng = np.random.default_rng(23)

    def test_public_partition_and_cameras(self):
        x = c.training()
        self.assertEqual(x.shape,(576,16))
        self.assertEqual(len(np.unique(x,axis=0)),576)
        self.assertFalse(np.array_equal(c.sensor(x,"B"),c.sensor(x,"C")))
        self.assertTrue(np.allclose(np.linalg.norm(x,axis=1),1))

    def test_custody_domains(self):
        key = bytes(range(32))
        with patch.object(custody,"COMMIT",c.sha(key)):
            x,d,q,index = custody.generate(key)
            self.assertTrue((q[:,0]!=q[:,1]).all())
            self.assertTrue(np.all(np.sort(index)==np.arange(c.N)))
            self.assertFalse(np.array_equal(x,d))
            with self.assertRaises(ValueError):
                custody.generate(key[::-1])
            y = np.arange(128*256).reshape(128,256)
            data = dict(on=y,off=np.zeros((128,32)))
            raw = custody.message(key,data)
            self.assertEqual(len(raw),128*288*8)
            self.assertTrue(np.array_equal(np.frombuffer(raw,"<f8").reshape(128,-1)[:,:256],y[index]))
            data["off"][0,0] = 1
            with self.assertRaises(ValueError):
                custody.message(key,data)

    def test_bf16_round_nearest_even(self):
        vals = np.array([0x3f808000,0x3f818000,0xbf818000],dtype="<u4").view("<f4")
        self.assertEqual(f.bf16(vals).tolist(),[0x3f80,0x3f82,0xbf82])

    def test_frame(self):
        z = self.rng.normal(size=(300,384))
        basis = f.Frame(z)
        self.assertLess(abs(np.mean(np.sum(basis.coords(32)**2,1))-1),1e-12)
        self.assertTrue(np.allclose(basis.restore(np.zeros((2,32))),basis.center))
        held = self.rng.normal(size=(7,384))
        p = basis.project(held)
        self.assertTrue(np.allclose(p[0],basis.project(held[:1])))
        self.assertTrue(np.allclose(basis.project(basis.restore(p/basis.radius(256))),p))
        with self.assertRaises(ValueError):
            f.Frame(np.ones_like(z))

    def test_known_map_and_row_order(self):
        x = self.rng.normal(size=(180,16))
        r = f.orthogonal_random(16)
        y = self.rng.permutation(x @ r)
        recovered,report = br.blind_map(f,x,y)
        self.assertTrue(report["accepted"])
        self.assertTrue(np.allclose(r,recovered,atol=.0001))
        self.assertGreater(np.linalg.norm(r-f.rotation(x,y)),2)

    def test_disjoint_bridge_uses_only_two_edges(self):
        a = self.rng.normal(size=(256,32))
        views = [a,a @ f.orthogonal_random(32),a @ np.linalg.qr(self.rng.normal(size=(32,32)))[0]]
        s = br.Space(f,views,a[:80],1)
        for i,k in enumerate("BC",1):
            self.assertTrue(np.allclose(s.j[k],views[i][:80]))
            self.assertEqual(br.diagnose(f,views,s,i,views[i][:80])["J"]["top1"],80)
        self.assertTrue(np.allclose(s.z @ s.bridge,views[2][:80]))
        changed = [x.copy() for x in views]
        changed[0][128:] = self.rng.normal(size=(128,32))
        changed[2][:128] = self.rng.normal(size=(128,32))
        alt = br.Space(f,changed,a[:80],1)
        self.assertTrue(np.array_equal(alt.bridge,s.bridge))
        self.assertGreater(np.linalg.norm(s.ac-alt.ac),1)
        self.assertFalse(s.common.flags.writeable)

    def test_normalized_shift_and_ranks(self):
        z = self.rng.normal(size=(128,32))
        alt = br.next_subject(f,z)
        self.assertTrue(np.allclose(np.linalg.norm(z,axis=1),np.linalg.norm(alt,axis=1)))
        self.assertEqual(br.similarity(f,alt,z)["top1"],0)
        self.assertEqual(br.retrieval(np.ones((12,12)))["top1"],0)

    def test_exact_test_matches_enumeration(self):
        for d in (np.array([.5,.25,0.,-.5,1.,.5]),np.zeros(4),np.array([-.5,.5])):
            universe = list(product((-1,1),repeat=len(d)))
            prob = sum(float(d@s)>=d.sum() for s in universe)/len(universe)
            self.assertEqual(st.exact(d),prob)
        with self.assertRaises(ValueError):
            st.exact(np.array([.3]))

    def test_holm_and_subject_weight(self):
        rows = {str(i):dict(p=p,gap=.25,minimum=.08) for i,p in enumerate([.01,.012,.2])}
        st.holm(rows)
        self.assertEqual([r["adjusted"] for r in rows.values()],[.03,.03,.2])
        x = np.array([[.5,.5],[0,1],[1,1]])
        mask = np.array([[0,1],[0,0],[1,1]],dtype=bool)
        self.assertEqual(st.subject_means(x,mask).tolist(),[.5,1.])
        self.assertTrue((st.credit(np.zeros_like(x),np.ones_like(x))==.5).all())

    def test_intact_subject_permutation(self):
        g = c.objects(self.rng,128)
        q = np.argsort(self.rng.random((128,8)),axis=1)[:,:2]
        truth = np.sign(np.take_along_axis(g,q,1))
        names = ("B_paired32","B_J","C_J","C_bridge","B_paired32_fixed","B_unpaired")
        arms = dict.fromkeys(names,truth)
        arms["C_J"] = np.zeros_like(truth)
        tests = st.identity_test(g,q,arms,499)
        self.assertEqual(tests["B_J"]["p"],.002)
        self.assertEqual(tests["C_J"]["p"],1)

    def test_label_free_readout_and_head_mechanics(self):
        # Small random FFN dimensions with real query/key/value head shapes.
        w = {}
        rand = lambda *shape: self.rng.normal(0,.012,shape).astype("f")
        w["embeddings.token_type_embeddings.weight"] = rand(1,384)
        w["embeddings.position_embeddings.weight"] = rand(2,384)
        def norm(p):
            w[p+".bias"] = rand(384)
            w[p+".weight"] = 1+rand(384)
        norm("embeddings.LayerNorm")
        for i in range(6):
            p = f"encoder.layer.{i}."
            norm(p+"output.LayerNorm")
            norm(p+"attention.output.LayerNorm")
            for typ,m,n in ([(k,384,384) for k in ["attention.self.query","attention.self.key",
                                                  "attention.self.value","attention.output.dense"]]
                            +[("intermediate.dense",384,12),("output.dense",12,384)]):
                w[p+typ+".bias"] = rand(n)
                w[p+typ+".weight"] = rand(n,m)
        rows = rand(6,2,384)
        x = nn.embed(w,rows)
        full = nn.blocks(w,x)
        self.assertTrue(np.allclose(nn.reference(w,rows[0]),full[0],atol=1e-5))
        split = nn.blocks(w,x,0,4)
        self.assertTrue(np.array_equal(nn.blocks(w,split,4),full))
        alt = split.copy()
        alt[:,0] *= -1
        self.assertFalse(np.array_equal(nn.blocks(w,alt,4)[:,1],full[:,1]))
        self.assertTrue(np.array_equal(nn.blocks(w,split,4,6,True)[:,1],nn.blocks(w,alt,4,6,True)[:,1]))

    def test_raw_packet_and_corruption(self):
        obs = struct.pack("<1024f",*([1.]*1024))
        weights = bytes.fromhex("803f")*4096
        arg = struct.pack("<3I",11,200,0)+obs+weights+bytes(4)
        nodes = b"".join(struct.pack("<3I20x",0x4e454f0c,12304*j,12304) for j in range(8))
        ir = struct.pack("<II4H",0x52493434,1,10,10,0,0)+nodes+bytes(64)+arg*8
        raw = struct.pack("<8s4I32s2I",b"HOLO140\0",1,44,0,len(ir),hashlib.sha256(ir).digest(),17,0)+ir
        old = legacy.tape(17)
        mid = legacy.scatter(old,[[1<<282]*1024]*4)
        values = [1024.]*32
        row = dict(packet=c.sha(raw),tape=c.sha(old),mid=c.sha(mid),scores=32,seed=17,
                   disabled=False,consumer=43,profile=c.sha(struct.pack("<32d",*values)))
        bank = c.sha(weights*8)
        self.assertEqual(packet.inspect(legacy,raw,row,values,bank)[0],obs)
        for change in [dict(disabled=True),dict(mid=c.sha(old)),dict(consumer=45),dict(seed=1)]:
            with self.assertRaises(ValueError):
                packet.inspect(legacy,raw,{**row,**change},values,bank)
        with self.assertRaises(ValueError):
            packet.inspect(legacy,raw,row,[1023.]*32,bank)


if __name__=="__main__":
    unittest.main()
