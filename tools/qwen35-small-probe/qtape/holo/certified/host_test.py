"""Host UART test of the C leaf. Input free of scientific rows."""
from hashlib import sha256
import json
from pathlib import Path
import struct
import subprocess
import sys
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
import port as p


def test(exe,fault=0,case=None):
    mode,k,clean,x,tables,enc=p.pilot()
    raw=np.random.default_rng(9166).bytes(16384)
    pad=sha256(b"pad").digest()*256
    owner=bytes(a^b for a,b in zip(pad,raw))+raw[8192:]
    body=p.config(1,fault)
    pin=sha256(body).digest()
    def digest(b):
        return sha256(b).digest()
    if case=="invalid":
        x[0,1]=2**24+1
    if case=="overlap":
        clean[31]=clean[0]
    if case=="rank":
        k[1]=k[0]
    if case=="empty":
        x[0]=0
    if case=="wrong":
        enc=lambda z:k[7-(np.arange(len(z))%8)]
    data=bytearray(raw+body+pin+pad+p.packed(struct.pack("<I",mode))+p.packed(k.tobytes())+
                   p.packed(p.witness(clean).tobytes()))
    expect=[0,11,2,8][fault]
    if case=="rank":
        expect=3
    elif case=="digest":
        data[-1]^=1
        expect=4
    else:
        seen={}
        for t in tables:
            data+=p.commit(t)
            if fault==1:
                break
            data+=p.packed(x.tobytes())
            q=x.copy()
            live=np.ones(8,dtype=bool)
            for step in range(3):
                req=live & np.array([seen.get((step,i))!=z.tobytes() for i,z in enumerate(q)])
                props=enc(q[req])
                if case=="invalid":
                    data+=p.packed(props[0].tobytes())
                    expect=6
                    break
                data+=b"".join(p.packed(z.tobytes()) for z in props)
                for i in np.flatnonzero(req):
                    seen[step,i]=q[i].tobytes()
                if case in ("overlap","empty"):
                    live[0]=False
                    seen.pop((step,0),None)
                if case=="wrong":
                    live[:]=False
                    seen.clear()
                if fault:
                    break
                q=t[((q[:,None].astype("i8")-clean)**2).sum(2).argmin(1),:16]
            if fault or expect:
                break
    proc=subprocess.run([exe],input=bytes(data)+pad,timeout=5,capture_output=True)
    p.check(not proc.stderr and proc.returncode==(3 if expect else 0),str(proc.stderr[:255]))
    messages,tail=proc.stdout.rsplit(b"QEMU_JSON_BEGIN\n",1)
    result=json.loads(tail.splitlines()[0])
    p.check(result["error"]==expect and result["tape_restored_exact"] and
            result["sha_tape_before"]==result["sha_tape_after"]==digest(raw).hex(),"return")
    buf=bytearray(messages)
    def read(n):
        value=bytes(buf[:n])
        del buf[:n]
        return value
    p.check(read(98)==b"R"+pin+digest(raw)+b"D"+digest(owner),"header")
    if not expect:
        masks=[]
        for j,t in enumerate(tables):
            p.check(read(33)[:1]==b"H","commitment")
            for step in range(3):
                b=read(2)
                y=read(521)
                masks.append(b[1])
                p.check(b[:1]==b"Q" and y[:1]==b"Y","exchange")
                status=np.frombuffer(y[1:9],"u1")
                v=np.frombuffer(y[9:],"<i4").reshape(8,16)
                p.check(not v[status!=0].any(),"nonzero refusal")
                if case in ("overlap","empty","wrong"):
                    p.check(status[0]==(5 if step else {"empty":1,"overlap":2,"wrong":3}[case]),"status")
                else:
                    p.check(not status.any(),"unexpected refusal")
        if case is None:
            p.check(masks==[255,255,255,0,0,255,0,0,0,0,1,0,0,0,0],str(masks))
    p.check(messages.endswith(b"Z"+digest(owner)+b"F"),"owner")


if __name__=="__main__":
    for n in (0,1,2,3):
        test(sys.argv[1],n)
    for case in ("rank","digest","invalid","empty","overlap","wrong"):
        test(sys.argv[1],case=case)
    print("10 sanitized C behavior checks passed")
