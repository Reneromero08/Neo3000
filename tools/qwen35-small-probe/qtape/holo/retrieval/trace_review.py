"""Verify the separate trace-only successor without a running worker."""
from pathlib import Path
import json
import subprocess
import sys
import numpy as np

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import design
import engine
import receive
import review
import score
import trace_design as td
import trace_contact as tc
import trace_read as tr
import trace_score
from design import LAB,sha,write
from review import digest,need,read
from trace_design import file

SOURCES=("trace_contact.py","trace_design.py","trace_read.py","trace_review.py","TRACE.md",
         "trace_score.py","score.py","design.py","engine.py","contact.py","receive.py",
         "witness.py","review.py","exact.py","branch_build.py","build.json")
FILES=("design.json","native.json","decode.json","audit.json","outputs.npz","order.npz","wire.npz")


def locks():
    files=[*(file(n) for n in FILES),*(HERE/n for n in SOURCES),
           design.path("opening.json"),design.path("results.json")]
    return {str(p.relative_to(LAB.parent)):sha(p.read_bytes()) for p in files}


def bank(k,h):
    p=file(k+".npz")
    need(not p.is_symlink() and sha(p.read_bytes())==h,"bank "+k)
    with np.load(p,allow_pickle=False) as z:
        return {name:z[name] for name in z.files}


def custody(key,raw):
    spec=read(file("design.json"))
    prior=bytes.fromhex(read(design.path("opening.json"))["key"])
    need(sha(prior)==read(design.path("design.json"))["key"] and sha(key)==spec["key"],"key")
    x,t=td.build(key,raw,prior)
    td.validate(x,t)
    need(digest(x)==spec["source"]==tc.SOURCE and digest(t)==spec["labels"] and
         spec["design"]==sha((HERE/"trace_design.py").read_bytes()),"challenge")
    return x,t


def branches(entries):
    need(len(entries)==192,"contexts")
    for i,entry in enumerate(entries):
        z=entry["terminal"]
        need(len(z)==3 and all(len(g)==3 for g in z),"count")
        for j in range(3):
            need(len({r[j][2] for r in z})==1,"common activation")
        need(len(entry["witness"])==(0 if i%24 else 6),"audit cadence")
        for n,a in enumerate(entry["witness"]):
            out=z[1+n//3][n%3]
            need(a[0]==out[0] and a[2]==out[2],"donor first state")


def evidence():
    n,r,a=[read(file(k+".json")) for k in ("native","decode","audit")]
    for k,d in zip(("native","decode","audit"),(n,r,a)):
        rec=d["resources"]
        need(d["id"]==td.NAME+"-"+k and d["controller"]==sha((HERE/
              ("trace_contact.py" if k=="native" else "trace_read.py")).read_bytes()),"role")
        need(rec["peak"]<rec["high_bytes"]==6*2**30 and rec["max_bytes"]==8*2**30 and
             rec["minimum_available"]>6*2**30 and rec["boots"]==rec["swap"]==rec["oom"]==0
             and not any(map(int,rec["memory_events"].values())),"resources")
    prior=read(design.path("native.json"))
    need(n["observations"]==tc.SOURCE and n["controller"]==tr.CAPTURE and
         n["worker"]==engine.WORKER and n["public"]==8 and
         all(n[v]==prior[v] for v in ("worker","pilot","engine","projector","archive","calibration","frame"))
         and n["io"]==[dict(reads=23464,bytes=1537627008,steps=5816)] and
         n["error"]["max"]<2.e-5,"native")
    branches(n["history"])
    preread=read(design.path("decode.json"))
    deny=receive.masks(td.NAME,tc.SOURCE,engine.WORKER)
    deny[-2]="bin/g-tracex-"+tc.SOURCE[:14]
    need(all(r[v]==preread[v] for v in ("package","arrays","fit","decoder","count","reference"))
         and r["count"]==43952 and r["masked"]==deny and r["rows"]==1728 and
         r["wire"]==n["wire"] and set(r["parity"])==set(r["errors"])==set(score.ROUTES)
         and all(r["parity"].values()) and max(r["errors"].values())<1e-11,"decoder")
    need(a["native"]==sha(file("native.json").read_bytes()) and
         a["decoder"]==sha(file("decode.json").read_bytes()) and
         a["terminals"]==1728 and a["coordinates"]==1728*32 and a["exact_macs"]==1728*33792,"bank")
    y=bank("outputs",r["predictions"])
    wire=bank("wire",n["wire"])
    order=bank("order",n["order"])["order"]
    need(np.array_equal(np.sort(order),np.arange(1728)) and order.dtype==np.dtype("<i8")
         and set(y)==set(score.ROUTES) and set(wire)=={"dense","j"},"layout")
    for k,v in y.items():
        need(v.shape==(1728,16) and v.dtype==np.dtype("<f8") and
             np.isfinite(v).all() and digest(v)==r["hashes"][k],"predictions")
    for k,v in wire.items():
        need(v.shape==(1728,32) and v.dtype==np.dtype("<f8") and
             np.isfinite(v).all() and digest(v)==n[k]==a[k],"wire")
    need(np.max(abs(wire["j"]-wire["dense"]))==n["error"]["max"],"dense control")
    return order,y,wire


def main(dataset,mode="verify",*args):
    raw=Path(dataset).read_bytes()
    opening=file("opening.json")
    result=file("results.json")
    need(review.pins()==read(design.path("opening.json"))["locks"],"original locks")
    if mode=="open":
        pins=locks()
        head=subprocess.check_output(["git","rev-parse","HEAD"],cwd=LAB,text=True).strip()
        for name,h in pins.items():
            need(sha(subprocess.check_output(["git","show",head+":"+name],cwd=LAB))==h,"commit")
        evidence()
        key=Path(args[0]).read_bytes()
        custody(key,raw)
        write(opening,dict(commit=head,key=key.hex(),locks=pins))
    public=read(opening)
    need(locks()==public["locks"] and mode in ("verify","open"),"study lock")
    answer=trace_score.analyze(*custody(bytes.fromhex(public["key"]),raw),*evidence())
    if mode=="open":
        write(result,answer)
    need(answer==read(result),"replay")
    print("verified trace matching",answer["passed"])


if __name__=="__main__":
    main(*sys.argv[1:])
