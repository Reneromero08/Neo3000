"""Exercise the active protocol against the sanitized leaf with a public isometry."""
from hashlib import sha256
import json
import select
import struct
import subprocess
import sys
from pathlib import Path
import unittest
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parent))
import run166
import judge as j
from judge import check,p,d,checkwire as cw

EXE=None


def public_batch(exe,pad,index,jobs):
    seed=16601+index
    raw=cw.old.w.seed_bytes(seed)
    before=cw.digest(raw)
    owner=cw.digest(cw.old.w.marked(raw,pad))
    payload=p.config(8,0)
    pin=cw.digest(struct.pack("<8s4I32sII",b"HOLO140",1,166,0,20,cw.digest(payload),seed,0)+payload)
    with subprocess.Popen([exe],stdin=subprocess.PIPE,stdout=subprocess.PIPE,bufsize=0) as proc:
        def send(b):
            while b:
                n=proc.stdin.write(b)
                check(n>0,"short send")
                b=b[n:]
        def read(n):
            result=bytearray()
            while len(result)<n:
                check(select.select([proc.stdout],[],[],5)[0],"read timeout")
                b=proc.stdout.read(n-len(result))
                check(b,"unexpected EOF")
                result+=b
            return bytes(result)
        send(raw+payload+pin)
        logs,seen=p.dialog(send,read,before,pin,pad,owner,jobs,0)
        proc.stdin.close()
        tail=proc.stdout.read()
        check(proc.wait(timeout=5)==0,"exit")
        msg=json.loads(tail.splitlines()[1])
        return dict(seed=seed,owner=owner.hex(),history=logs,receipt=msg),seen


def simulation(exe):
    data,labels=d.sample(sha256(b"OP166 development only").digest())
    rows=p.split(data)
    rng=np.random.default_rng(166)
    isometry=np.linalg.qr(rng.normal(size=(32,16)))[0].T
    inputs=[]
    outputs=[]
    def project(x):
        inputs.append(x)
        z=x.astype(float)@isometry/2**24
        outputs.append(z)
        return z
    pads=rng.bytes(8192*16)
    taps=[]
    events=[]
    terminal=[]
    for i in range(16):
        job=run166.schedule(p,rows,2*i,project)
        rec,obs=public_batch(exe,pads[8192*i:8192*(i+1)],i,job)
        events.append(rec)
        taps.extend(obs)
        for _,_,status,image in obs[2::3]:
            z=np.zeros((8,32),float)
            if (status==0).any():
                z[status==0]=project(image[status==0])
            terminal.append(z)
    x=np.concatenate(inputs)
    packets=dict(**p.columns(taps),terminal=np.stack(terminal))
    y=packets["reply"][2::3].reshape(-1,16).astype(float)/2**24
    order=rng.permutation(3073)
    pred=np.vstack([y,np.zeros((1,16))])[order]
    banks=dict(trace=dict(x=x,j=np.concatenate(outputs),back=np.arange(len(x))),taps=packets,
               order=dict(order=order),outputs=dict(linear=pred,residual=pred))
    with np.load(d.file("public.npz"),allow_pickle=False) as f:
        banks["public"]={name:f[name] for name in f.files}
    rec=dict(chain=dict(events=events,io=[dict(steps=8+len(x))],resources={}),
             commission=json.loads(d.file("commission.json").read_bytes()))
    verified,traffic=cw.replay(data,rec,banks,pads)
    return rows,labels,rec,banks,verified,traffic


class Checks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fixture=simulation(EXE)

    def test_protocol(self):
        v=j.assess(*self.fixture)
        self.assertTrue(all(v["gates"].values()),str(v["gates"]))
        self.assertEqual(v["wire_words"],147456)
        self.assertEqual(v["loans"],128)
        self.assertEqual(v["stress"]["ontime"],192)
        self.assertEqual(v["stress"]["false_source_accepted"],32)

    def test_prefix(self):
        t=self.fixture[4]
        z=t["reply"].copy()
        # First scene, second world. The first reply must not change.
        z[3,0,0]^=1
        v=j.assess(*self.fixture[:4],dict(t,reply=z),self.fixture[-1])
        self.assertFalse(v["gates"]["prefix"])
        self.assertFalse(v["gates"]["word_and_status_parity"])
        self.assertEqual(v["verdict"],"reject")

    def test_zero_credit(self):
        x=np.ones((32,8,16))
        eligible=np.ones((32,8),bool)
        z=j.pair(x,-x,x,eligible,~eligible)
        self.assertFalse(z["pass_threshold"])
        self.assertEqual(z["both"]["points"],0)
        self.assertEqual(z["first"]["points"],256)
        self.assertEqual(j.pair(x,-x,x,eligible,eligible)["p"],2**-32)

    def test_mask_forgery(self):
        recorded=self.fixture[3]["taps"]
        fake=dict(recorded,need=recorded["need"]^1)
        z=self.fixture[4]
        cols=[z[name] for name in (*p.TAGS,"choice")]
        with self.assertRaisesRegex(ValueError,"need rows"):
            cw.compare(fake,list(zip(*cols,strict=True)))

    def test_bad_handoff(self):
        bank=self.fixture[3]["trace"]
        trace=cw.Trace(bank)
        with self.assertRaisesRegex(ValueError,"handoff"):
            trace.project(bank["x"][:3]^1)

    def test_interior_cache_record(self):
        x=np.zeros((32,16),"<i4")
        x[0]=np.arange(-8,8)*1024+512
        np.testing.assert_array_equal(cw.q14(x),p.witness(x))
        np.testing.assert_array_equal(cw.q14(x)[0],np.r_[np.arange(-8,0),np.arange(1,9)])

    def test_unhelpful_utility(self):
        a=self.fixture[3]
        bad=dict(a,outputs={k:np.zeros_like(v) for k,v in a["outputs"].items()})
        v=j.assess(*self.fixture[:3],bad,*self.fixture[4:])
        self.assertEqual(v["verdict"],"reject")
        self.assertTrue(v["gates"]["word_and_status_parity"])
        self.assertFalse(v["gates"]["order"])


if __name__=="__main__":
    EXE=sys.argv.pop(1)
    unittest.main()
