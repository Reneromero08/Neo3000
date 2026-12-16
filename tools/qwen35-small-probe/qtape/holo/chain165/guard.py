"""Retrospective OP165 refusal diagnostic. No fit, new inference or discarded rows."""
from pathlib import Path
import sys
import subprocess
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
import evaluate as e
from evaluate import d,p,check,ev


def q14(x):
    # Round Q24 to Q14, half away from zero, without floating arithmetic.
    a=x.astype("i8")
    check(np.max(abs(a))<=2**24,"Q24")
    return (np.sign(a)*((abs(a)+512)//1024)).astype("<i2")


def verdict(keys,q,slot):
    if slot>=32 or (abs(keys.astype("i8"))>16384).any() or (abs(q.astype("i8"))>16384).any():
        return 4
    close=np.flatnonzero(((keys.astype("i8")-q)**2).sum(1)<=1655**2)
    return 1 if not len(close) else 2 if len(close)>1 else 3 if close[0]!=slot else 0


def controls(guard):
    # Signed coordinate vectors, then deliberately malformed and ambiguous controls.
    k=np.tile(np.eye(16,dtype="<i2")*16384,(2,1))
    k[16:]=-k[16:]
    q=k[0].copy()
    check(guard(k,q,0)==0 and guard(k,q,1)==3 and guard(k,q,32)==4,"proposal")
    check(guard(k,np.zeros_like(q),0)==1,"empty")
    near=k.copy()
    near[3]=q
    check(guard(near,q,0)==2,"duplicate")
    neighbor=q.copy()
    neighbor[1]=1655
    check(guard(k,neighbor,0)==0,"inclusive")
    neighbor[1]+=1
    check(guard(k,neighbor,0)==1,"exterior")
    near[3,0]=20000
    check(guard(near,q,0)==4,"range")
    check(guard(np.full_like(k,-16384),np.full_like(q,16384),0)==1,"wide sum")
    # A wave from source zero replaced by the exact image of source one is
    # indistinguishable from an honest observation of one, even to the guard.
    check(guard(k,k[1],1)==0,"out-of-envelope counterexample")


def run(exe):
    opening=ev.read(d.file("opening.json"))
    ev.seal(opening["seal"])
    rec,banks=ev.verify()
    data,labels=d.sample(bytes.fromhex(opening["key"]))
    check(ev.sha(data)==p.DRAW,"draw")
    rows=p.split(data)
    where,x,_=e.trace_audit(rec,banks,rows,None)
    _,ideal,_=e.truth(rows,labels)
    wire=bytearray()
    outcomes=bytearray()
    def guard(k,q,slot):
        wire.extend(bytes([slot])+k.tobytes()+q.tobytes())
        value=verdict(k,q,slot)
        outcomes.append(value)
        return value
    controls(guard)
    arms={}
    for arm,name in enumerate(e.ARMS):
        flags=np.zeros((32,8),dtype=bool)
        counts=np.zeros(5,dtype=int)
        first=0
        for s,(clean,_,change,v) in enumerate(rows):
            keys=q14(clean[change] if arm==3 else clean)
            for lane in range(8):
                for hop in range(3):
                    slot=where[s,arm,hop,lane]
                    ok=guard(keys,q14(x[s,arm,hop,lane]),slot)
                    counts[ok]+=1
                    if ok:
                        first+=int(hop==0)
                        break
                    check(slot==ideal[s,arm,hop,lane],"wrong release")
                else:
                    flags[s,lane]=True
        arms[name]=dict(complete=e.stats(flags),replies=counts.tolist(),first_refusals=first,
                        witness_admitted=bool(flags[11,0]))
    if exe:
        proc=subprocess.run([exe],input=wire,capture_output=True,timeout=30)
        check(proc.returncode==0 and not proc.stderr and proc.stdout==outcomes,"sanitized guard")
    return dict(id=p.ID,scope="post-opening refusal analysis only",extra_key_bytes=1024,
                extra_query_bytes=32,radius_q14=1655,orders=["accept","none","ambiguous","disagree","range"],
                within_envelope_wrong_releases=0,arms=arms,controls=10,out_of_envelope_alias_admitted=True,
                records=len(outcomes),inputs=ev.sha(wire),outputs=ev.sha(outcomes),
                sources={f:ev.code(f) for f in ("guard.py","guard.h","guard_host.c")})


if __name__=="__main__":
    f=d.file("guard.json")
    obj=run(sys.argv[1] if len(sys.argv)>1 else None)
    if f.exists():
        check(ev.read(f)==obj,"changed report")
    else:
        check(len(sys.argv)==2,"save only with compiled comparison")
        d.store(f,obj)
    print(obj["records"],"comparisons")
    for name,res in obj["arms"].items():
        print(name,res)
