"""Local synthetic control suite, including a host build of the unmodified leaf."""
from hashlib import sha256
import io
import json
from pathlib import Path
import struct
import subprocess
import sys
import unittest
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parent))
import adjudicate as scoring
from custody import draw,reader,stream,uart,oracle,challenge,read
from oracle import check,digest

EXE=None
DIGITS=None


def simulate(base,k,seed,x,n,fail=0):
    limit=8192 if n==8192 else n
    count=1 if fail else 2
    start=digest(base)
    packet=oracle.config(17,limit,count,int(fail==7))
    cfg=struct.pack("<5I",0x3833554e,1,count,limit,int(fail==7))
    send=io.BytesIO()
    streams=[]
    for sw in range(count):
        history=io.BytesIO()
        for ops,q in stream.groups(k,seed,x,sw,limit):
            data=b"".join(uart.word(*pair) for pair in ops)
            for off in range(0,len(data),1152):
                d=data[off:off+1152]
                if fail==2:
                    d=bytes(16)+d[16:]
                if fail==3:
                    d=d[:16]+struct.pack("<i",2**25)+d[20:]
                history.write(d+(sha256(d).digest() if fail!=9 else bytes(32)))
            if fail==6:
                q=np.stack([q[0],q[0]])
            history.write((q*4).astype("i1").tobytes())
        send.write(history.getvalue())
        streams.append(digest(history.getvalue()))
    p=subprocess.run([EXE],input=base+cfg+bytes.fromhex(packet)+send.getvalue(),capture_output=True,timeout=30)
    check(p.returncode==(3 if fail else 0) and not p.stderr,"host test "+str(p.stderr[:180]))
    stream_data,trailer=p.stdout.rsplit(b"QEMU_JSON_BEGIN\n",1)
    msg=json.loads(trailer.split(b"\nQEMU_JSON_END")[0])
    check(msg["error"]==fail and msg["tape_restored_exact"] and
          msg["sha_tape_after"]==msg["sha_tape_before"]==start,"cleanup")
    data=io.BytesIO(stream_data)
    check(data.read(65)==b"R"+bytes.fromhex(packet+start),"ready")
    if fail:
        check(len(data.read())==(33 if fail in (6,7) else 0),"refusal exposed result")
        return
    rows=[]
    logs=[]
    for sw in range(count):
        trace=[]
        answers=[]
        i=data.tell()
        for _ in uart.levels(limit):
            check(data.read(1)==b"H","order")
            before=data.read(32)
            check(data.read(1)==b"Y","response")
            trace.append([before.hex(),data.read(32).hex()])
            check(data.read(32)==before,"swap")
            answers.append(np.frombuffer(data.read(1280),"<i4").reshape(5,2,32))
        check(data.read(289)==b"Z"+bytes.fromhex(start)+bytes(256),"off")
        logs.append(dict(input=streams[sw],output=digest(stream_data[i:data.tell()]),states=trace,restored=start))
        rows.append(np.stack(answers))
    check(data.read()==b"","trailing")
    return np.stack(rows),dict(seed=17,limit=limit,receipt=msg,sequences=logs)


class StreamTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        rng=np.random.default_rng(163)
        cls.k=np.zeros((4,16))
        cls.k[:,:3]=.5
        cls.k[:,3:7]=(1-2*np.eye(4))*.25
        cls.k=cls.k[:,rng.permutation(16)]*rng.choice([-1.,1.],16)
        cls.seed=7010183
        cls.x=rng.uniform(-.45,.45,(8,32))
        cls.base=oracle.initial(17).tobytes()
        cls.unstructured=rng.bytes(16384)

    def run_test(self,n):
        y,rec=simulate(self.base,self.k,self.seed,self.x,n)
        r=oracle.replay(self.k[None],np.array([self.seed]),self.x[None],{17:[rec]},{17:y},n)
        self.assertEqual(r["writes"],2*n)
        return y,rec

    def test_host_replay_8192(self):
        self.run_test(8192)

    def test_arbitrary_origins(self):
        y,_=self.run_test(512)
        for orig in [bytes(16384),b"\xff"*16384,self.unstructured,(b"\x00\xff"*8192)]:
            other,_=simulate(orig,self.k,self.seed,self.x,512)
            self.assertTrue(np.array_equal(y,other))

    def test_refusal_cleanup(self):
        for code in (2,3,6,7,9):
            with self.subTest(code=code):
                simulate(self.unstructured,self.k,self.seed,self.x,8,code)

    def test_evidence_mutation(self):
        y,rec=self.run_test(32)
        for part in ("word","input","state","restoration"):
            damaged=json.loads(json.dumps(rec))
            z=y.copy()
            if part=="word":
                z[0,-1,3,1,5]^=1
            elif part=="input":
                damaged["sequences"][1]["input"]="0"*64
            elif part=="state":
                damaged["sequences"][0]["states"][0][0]="0"*64
            else:
                damaged["receipt"]["sha_tape_after"]="f"*64
            with self.assertRaises(ValueError):
                oracle.replay(self.k[None],np.array([self.seed]),self.x[None],{17:[damaged]},{17:z},32)

    def test_geometry(self):
        sign=np.where(abs(self.k)==.25,self.k*4,0)
        self.assertTrue(np.array_equal(self.k@sign.T,np.eye(4)))
        bad=self.k.copy()
        bad[0]=bad[1]
        with self.assertRaises(ValueError):
            oracle.signed_codes(bad[None])

    def test_no_refresh(self):
        pairs,q=oracle.timeline(np.arange(1,12),8192)
        self.assertFalse(np.any(pairs[:,2:,0]==0))
        self.assertTrue(np.array_equal(np.sort(q),np.tile([0,1],(22,6,1))))

    def test_tag_width(self):
        with self.assertRaises(ValueError):
            uart.word(self.k[0],np.r_[self.x[0],1])
        with self.assertRaises(ValueError):
            uart.word(self.k[0],np.full(32,np.nan))
        self.assertEqual(len(uart.word(self.k[0],self.x[0])),144)

    def test_key_and_prior(self):
        with self.assertRaises(ValueError):
            challenge(read(draw.file("design.json")),bytes(32),DIGITS)
        x,k,s,t=draw.sample(bytes(32),DIGITS)
        self.assertEqual(len(set(t[:,2:].ravel())),960)
        self.assertEqual(x.shape,(128,8,16))
        self.assertTrue(np.array_equal(stream.load(draw.blobs(x,k,s,t)["schedule"])[0],k))

    def test_stats(self):
        idx=np.random.default_rng(5111).integers(0,64,(50000,64))
        a=np.ones(64)
        self.assertFalse(scoring.gate(a,a,idx)["passed"])
        self.assertEqual(scoring.gate(a,.5,idx)["p"],2**-64)
        self.assertTrue(np.array_equal(scoring.decision(np.array([-1.,-1e-10,0.,1e-10,1.])),[0,.5,.5,.5,1]))

    def test_full_synthetic_scores(self):
        x,k,s,t=draw.sample(bytes(32),DIGITS)
        _,q=oracle.timeline(s,512)
        target=scoring.expand(x,q).reshape(128,2,4,2,16)
        v=np.zeros((128,2,4,5,2,16))
        v[:,:,:,3]=target
        v[:,:,:,4]=target[:,:,:,::-1]
        tail=np.zeros((4,2,6,5,2,16))
        tail[:,:,:4]=v[:4]
        rows=np.concatenate([a.reshape(-1,16) for a in (x,v,v,tail,target[:8],np.zeros((1,16)))])
        order=np.random.default_rng(98).permutation(reader.ROWS)
        mocked=dict(order=dict(order=order),outputs=dict(linear=rows[order],residual=rows[order]))
        p,count,changes=scoring.panels(x,t,k,s,mocked,DIGITS)
        self.assertEqual(changes["residual"],0)
        self.assertTrue(p["image"]["gates"]["ordinary_dual"]["passed"])
        self.assertEqual(count,19*2048)


if __name__=="__main__":
    EXE=Path(sys.argv.pop(1)).resolve(strict=True)
    DIGITS=Path(sys.argv.pop(1)).read_bytes()
    unittest.main()
