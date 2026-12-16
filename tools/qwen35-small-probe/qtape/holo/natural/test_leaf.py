"""Sanitized execution of identical C and an independent closed-form table."""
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
import wire as w

EXE=None


def expected(bank,n,f,i,origin):
    k,x,seed=w.inputs(bank,n,f)
    orders=w.probes(n,seed,i)
    requests=k[np.arange(2)[:,None],orders].astype("i8")
    label=np.argmin(((requests[:,:,None]-k[0])**2).sum(-1),axis=2)
    correct=x[label]
    swapped=x[label[0]^1]
    def live(values):
        table=np.frombuffer(origin[:8192],"<u4").copy().reshape(64,32)
        planes=np.concatenate([k[0]&1,(k[0]>>1)&1],axis=1)
        for row,val in zip(planes,values,strict=True):
            table[row.astype(bool)]^=val.view("<u4")
        return sha256(table.tobytes()+origin[8192:]).hexdigest()
    return label,np.concatenate((correct,swapped[None])),[live(x),live(x[np.arange(n)^1])]


def run(raw,mask,n,frames,error=0):
    cfg=w.config(n,len(frames),error if error<=2 else 0)
    pin=sha256(cfg).digest()
    start=sha256(raw).digest()
    changed=w.marked(raw,mask)
    owner=sha256(changed).digest()
    wire=io.BytesIO(raw+cfg+pin+mask)
    wire.seek(0,2)
    for frame,scene in frames:
        first,actions=w.prepare(scene,n,frame,error)
        wire.write(first)
        for writes,cues in actions:
            wire.write(writes+cues)
    wire.write(mask)
    proc=subprocess.run([EXE],input=wire.getvalue(),capture_output=True,timeout=25)
    w.check(not proc.stderr and proc.returncode==(3 if error else 0),str(proc.stderr[:420]))
    events,trailer=proc.stdout.rsplit(b"QEMU_JSON_BEGIN\n",1)
    response=io.BytesIO(events)
    request=io.BytesIO()
    history,outputs=w.session(request.write,response.read,start,pin,mask,n,frames,error,owner)
    w.check(not response.read() and wire.getvalue()[16436:]==request.getvalue(),"trailer")
    msg=json.loads(trailer.split(b"\nQEMU_JSON_END")[0])
    w.check(msg["tape_restored_exact"] and msg["sha_tape_before"]==msg["sha_tape_after"]==start.hex()
            and msg["loans"]==(0 if error else len(frames)) and msg["error"]==[0,2,8,3,4,5,6][error]
            and msg["checks"]==(0 if error else len(frames)*2),"receipt")
    if not error:
        routes,y=w.arrays(outputs)
        for a,(f,scene) in enumerate(frames):
            for i in range(2):
                label,words,marks=expected(scene,n,f,i,changed)
                np.testing.assert_array_equal(routes[a,i],label)
                np.testing.assert_array_equal(y[a,i],words)
                w.check(history[a]["states"][i]==marks,"closed form "+str((history[a]["states"][i],marks)))
        return y


class Leaf(unittest.TestCase):
    def setUp(self):
        self.bank=list(enumerate(w.pilots()))
        self.raw=np.random.default_rng(5122).bytes(16384)

    def test_all_addresses(self):
        for n in w.SIZES:
            with self.subTest(n=n):
                run(self.raw,bytes(8192),n,self.bank)

    def test_owner_invariance(self):
        out=run(bytes(16384),bytes(8192),32,self.bank)
        for mask in [bytes([255])*8192,b"\x00\xff"*4096,np.random.default_rng(181).bytes(8192)]:
            self.assertTrue(np.array_equal(out,run(self.raw,mask,32,self.bank)))

    def test_cancel_after_257_writes(self):
        run(self.raw,self.raw[:8192],32,self.bank[:1],1)

    def test_corrupted_live_state(self):
        run(self.raw,bytes(8192),16,self.bank[:1],2)

    def test_deficient_rank(self):
        run(self.raw,bytes(8192),8,self.bank[:1],3)

    def test_bad_digest(self):
        run(self.raw,bytes(8192),4,self.bank[:1],4)

    def test_unenrolled_write(self):
        run(self.raw,bytes(8192),4,self.bank[:1],5)

    def test_out_of_range(self):
        run(self.raw,bytes(8192),32,self.bank[:1],6)


if __name__=="__main__":
    EXE=Path(sys.argv.pop(1)).resolve(strict=True)
    unittest.main()
