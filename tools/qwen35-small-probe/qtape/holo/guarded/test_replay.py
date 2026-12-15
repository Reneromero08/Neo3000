"""Deterministic public tests. No CatCAS access, model or virtual machine."""
from pathlib import Path
import json
import struct
import unittest

import numpy as np

import check_words
import chain_audit
import neural_chain as n
import pipeline
import replay_chain as replay
import runtime

HERE=Path(__file__).resolve().parent


class Witness(unittest.TestCase):
    def test_no_partial_replay(self):
        panels,checks=[],[]
        for j,keys in enumerate([(*replay.MODES,"reseed"),("live","history_off","reseed")]):
            arms={}
            for k in keys:
                row=dict(receipt="r"+str(j)+k,packet="p"+str(j)+k)
                arms[k]=row
                checks.append(dict(panel=j,arm=k,**row,independent=[True]*3,terminal=True))
            panels.append(dict(arms=arms))
        sealed=runtime.encode(dict(panels=panels))
        data=dict(id=n.ID+"-replay",source=replay.sha(b"s"),predictions=replay.sha(sealed),
                  guest=replay.IMAGE,controller=replay.sha(Path(replay.__file__).read_bytes()),
                  runtime=n.RUNTIME,exact=True,checks=checks,
                  resources=dict(boots=13,oom=0,swap=0,peak=1))
        self.assertTrue(chain_audit.replay_check(data,b"s",sealed))
        checks[0]["independent"][1]=False
        with self.assertRaises(ValueError):
            chain_audit.replay_check(data,b"s",sealed)
        data["exact"]=False
        self.assertFalse(chain_audit.replay_check(data,b"s",sealed))
        checks[-1]=checks[-2]
        with self.assertRaises(ValueError):
            chain_audit.replay_check(data,b"s",sealed)

    def test_artifacts(self):
        guest=json.loads((HERE/"chain_build.json").read_bytes())
        worker=json.loads((HERE/"worker_build.json").read_bytes())
        for name in ("chain.c","chain_build.py","word.h"):
            self.assertEqual(guest[name],replay.sha((HERE/name).read_bytes()))
        self.assertEqual(worker["builder"],replay.sha((HERE/"worker_build.py").read_bytes()))
        self.assertEqual(guest["chain.elf"],pipeline.CHAIN)
        self.assertEqual(worker["artifacts"]["worker"],pipeline.WORKER)
        self.assertEqual(replay.CONTROLLER,replay.sha(Path(n.__file__).read_bytes()))
        self.assertEqual(replay.RUNTIME,replay.sha(Path(runtime.__file__).read_bytes()))
        self.assertEqual(replay.SOURCE,n.ID)
        self.assertEqual(replay.IMAGE,pipeline.CHAIN)
        self.assertEqual(list(replay.MODES),pipeline.MODES)
        self.assertEqual(replay.FIRST,json.loads((HERE.parents[4]/"lab"/
                         "neo-guarded-chain-20261215.json").read_bytes())["packet"])

    def test_fixture(self):
        rng=np.random.default_rng(76209)
        def bf(shape):
            return (rng.normal(0,.15,shape).astype("<f4").view("<u4")>>16).astype("<u2")
        x,w=bf((6,1024)),bf((128,1024))
        k=rng.normal(0,.15,(128,4)).astype("<f4")
        w[:,55]=0x8001
        w[0,4]=4<<7
        k[2,3]=np.float32(1.1754944e-37)
        for mode in replay.MODES[:-1]:
            a=pipeline.emulate(x,w,k,mode,7,check_words.activation)
            b=replay.reference(x,w,k,mode)
            for s,t in zip(a,b,strict=True):
                self.assertEqual(s.tobytes(),t.tobytes(),mode)
                self.assertEqual(pipeline.stage(s),replay.stage(t))

    def test_real_shape_synthetic_packet(self):
        x=np.zeros((6,1024),"<u2")
        w=np.ones((6144,1024),"<u2")
        k=np.zeros((6144,4),"<f4")
        data=pipeline.packet(x,w,k,"live",7)
        header=struct.pack("<8s4I32s2I",b"HOLO140\0",1,161,0,len(data),
                           bytes.fromhex(replay.sha(data)),17,0)
        raw=header+data
        meta=dict(seed=17,lane=7,packet=replay.sha(raw),mode="live")
        inputs,a,b=[replay.sha(z.tobytes()) for z in (x,w,k)]
        values=replay.parse(raw,meta,"live",inputs,[a,b])
        for v,z in zip(values,(x,w,k),strict=True):
            np.testing.assert_array_equal(v,z)
        for arm,h in [("reseed",[a,b]),("live",[b,a]),("guarded",[a,b])]:
            with self.assertRaises(ValueError):
                replay.parse(raw,meta,arm,inputs,h)
        damaged=bytearray(raw)
        damaged[500]^=1
        with self.assertRaises(ValueError):
            replay.parse(damaged,dict(meta,packet=replay.sha(damaged)),"live",inputs,[a,b])

    def test_tape_marks(self):
        for seed in (17,0xdeadbeef):
            words=np.empty(4096,"<u4")
            z=seed
            for i in range(len(words)):
                z=(1664525*z+1013904223)&0xffffffff
                words[i]=z
            self.assertEqual(replay.marked(seed),replay.sha(words.tobytes()))
