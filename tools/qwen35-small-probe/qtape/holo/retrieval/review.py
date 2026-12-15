"""Open one committed study, or replay the public lock and results offline."""
import json
from pathlib import Path
import subprocess
import sys
import numpy as np

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import contact
import design
import engine
import exact
import receive
import score
import witness
from design import LAB,NAME,sha,path,write
from score import need

ROLES=dict(engineering="engine",native="contact",decode="receive",audit="witness")
BANKS=("wire","order","outputs")
SOURCES=("PLAN.md","build.json","branch_build.py","engine.py","contact.py","receive.py",
         "witness.py","design.py","score.py","exact.py","review.py")


def read(p):
    need(p.is_file() and not p.is_symlink(),"file")
    return json.loads(p.read_bytes())


def digest(a):
    return sha(a.tobytes())


def pins():
    files=[*(HERE/f for f in SOURCES),*(path(k+".json") for k in [*ROLES,"design"]),
           *(path(k+".npz") for k in BANKS)]
    return {str(f.relative_to(LAB.parent)):sha(f.read_bytes()) for f in files}


def bank(name,pin):
    p=path(name+".npz")
    need(not p.is_symlink() and sha(p.read_bytes())==pin,"bank "+name)
    with np.load(p,allow_pickle=False) as z:
        return {k:z[k] for k in z.files}


def checks(n):
    need(len(n["history"])==256,"history count")
    changed=0
    for i,entry in enumerate(n["history"]):
        ends=entry["terminal"]
        need(len(ends)==6 and (len(entry["witnesses"])==2 if i%32==0 else not entry["witnesses"]),"fork")
        for j in range(6):
            live,swap=ends[j]
            opposite=ends[(j+3)%6]
            need(live[2]==swap[2]==opposite[0][2] and live[0]==opposite[1][0] and
                 live[0]!=swap[0],"state isolation")
            changed+=live[1]!=swap[1]
        if entry["witnesses"]:
            need(entry["witnesses"]==[ends[0][0],ends[3][0]],"unbranched")
    return changed


def evidence():
    roles={k:read(path(k+".json")) for k in ROLES}
    pilot,n,r,a=roles.values()
    for k,rec in roles.items():
        need(rec["id"]==NAME+"-"+k and rec["controller"]==sha((HERE/(ROLES[k]+".py")).read_bytes()),"role")
        z=rec["resources"]
        need(z["peak"]<z["high_bytes"]==6*2**30 and z["max_bytes"]==8*2**30 and
             z["minimum_available"]>6*2**30 and z["boots"]==z["oom"]==z["swap"]==0 and
             not any(map(int,z["memory_events"].values())),"pressure")
    spec=read(path("design.json"))
    need(n["observations"]==contact.INPUTS==spec["inputs"] and spec["dataset"]==design.DATA and
         spec["design"]==sha((HERE/"design.py").read_bytes()),"design")
    need(n["pilot"]==contact.PILOT==sha(path("engineering.json").read_bytes()) and
         n["engine"]==pilot["controller"] and n["controller"]==receive.CONTACT and
         n["worker"]==pilot["worker"]==engine.WORKER==read(HERE/"build.json")["artifacts"]["motion"]
         and n["archive"]==pilot["archive"] and n["public"]==8,"Qwen")
    for x,steps in ((n,7208),(pilot,26)):
        need(x["io"]==[dict(bytes=1537627008,reads=23464,steps=steps)],"worker IO")
    need(n["projector"]==sha((HERE.parent/"inertia/row_wire.py").read_bytes()) and
         read(HERE/"build.json")["graph"]==read(HERE.parent/"inertia/build.json")["graph"] and
         n["error"]["max"]<2e-5,"projection")
    f=LAB/"neo-janchors-20261215-fit.json"
    fit=read(f)
    need(r["fit"]==sha(f.read_bytes()) and r["package"]==fit["weights"] and
         r["count"]==fit["count"]==43952 and r["arrays"]==fit["arrays"] and
         r["decoder"]==fit["decoder"] and r["reference"]==receive.REFERENCE and
         r["masked"]==receive.masks(NAME,contact.INPUTS,engine.WORKER) and
         r["wire"]==n["wire"] and r["controller"]==witness.RX and
         set(r["errors"])==set(r["parity"])==set(score.ROUTES) and all(r["parity"].values()) and
         r["rows"]==4608 and max(r["errors"].values())<1e-11,"frozen")
    need(a["native"]==sha(path("native.json").read_bytes()) and a["decoder"]==
         sha(path("decode.json").read_bytes()) and a["coordinates"]==4608*32 and
         a["terminals"]==3072 and a["exact_macs"]==4608*(1024*32+32*32),"oracle")
    pred=bank("outputs",r["predictions"])
    order=bank("order",n["order"])["order"]
    wire=bank("wire",n["wire"])
    need(set(wire)=={"j","dense"} and set(pred)==set(score.ROUTES) and order.dtype==np.dtype("<i8") and
         np.array_equal(np.sort(order),np.arange(4608)),"layout")
    for k,v in pred.items():
        need(v.shape==(4608,16) and v.dtype==np.dtype("<f8") and np.isfinite(v).all()
             and digest(v)==r["hashes"][k],"predictions")
    for k,v in wire.items():
        need(v.shape==(4608,32) and v.dtype==np.dtype("<f8") and np.isfinite(v).all() and
             digest(v)==n[k]==a[k],"J")
    need(np.max(abs(wire["j"]-wire["dense"]))==n["error"]["max"],"maximum error")
    return n,pred,order,checks(n)


def truth(key,raw):
    meta=read(path("design.json"))
    need(len(key)==32 and sha(key)==meta["key"],"custody")
    obs,tags,records=design.sample(key,raw)
    design.verify(obs,tags,records)
    need(digest(obs)==contact.INPUTS and digest(tags.astype("<i8"))==meta["labels"],"binding")
    return obs,tags


def evaluate(key,raw):
    n,pred,order,changed=evidence()
    x,t=truth(key,raw)
    # The washes diverge only after both writes. Duplicated probes cannot depend on wash.
    for name,v in pred.items():
        single,write_time,_=score.arrange(t,v,order)
        seen={}
        for (frame,w,i,j,flip,*_),s,h in zip(t,single,write_time,strict=True):
            sig=digest(np.vstack([s[::1-2*flip],h[::1-2*flip].reshape(4,16)]))
            need(seen.setdefault(frame,sig)==sig,"pre-wash leak")
    ans=score.analyze(x,t,pred,order,n)
    return dict(ans,exact=exact.verify(x,t,order,pred,ans),terminal_hidden_changes=changed)


def main(dataset,mode="verify",*args):
    raw=Path(dataset).read_bytes()
    opened=path("opening.json")
    result=path("results.json")
    if mode=="open":
        locks=pins()
        head=subprocess.check_output(["git","rev-parse","HEAD"],cwd=LAB,text=True).strip()
        for name,d in locks.items():
            need(sha(subprocess.check_output(["git","show",head+":"+name],cwd=LAB))==d,"commit")
        evidence()
        key=Path(args[0]).read_bytes()
        truth(key,raw)
        write(opened,dict(commit=head,locks=locks,key=key.hex()))
    need(mode in ("verify","open"),"mode")
    public=read(opened)
    need(pins()==public["locks"],"evidence drift")
    result_rows=evaluate(bytes.fromhex(public["key"]),raw)
    if mode=="open":
        write(result,result_rows)
    need(read(result)==result_rows,"score drift")
    print("verified",result_rows["addressed"],result_rows["recency"],result_rows["exact"])


if __name__=="__main__":
    main(*sys.argv[1:])
