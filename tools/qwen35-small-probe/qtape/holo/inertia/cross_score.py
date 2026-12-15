"""Offline opening, independent distance check and confirmatory paired contrasts."""
from pathlib import Path
import subprocess
import sys
import numpy as np

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from cross_design import NAME,design,sha,write,LAB
from review import lab,read,recover
from score import need,signs
from capture import WORKER
from cross_capture import SOURCE


def file(tag):
    return LAB/(NAME+("-"+tag if tag else "")+".json")


def bounds(values,idx):
    tail=.05/6
    ci=np.quantile(values[idx].mean(1),[tail,1-tail])
    return np.exp(np.r_[values.mean(),ci]).tolist()


def contrasts(r,idx):
    need(r.shape==(24,2,2) and np.all(r>0) and np.isfinite(r).all(),"cells")
    z=np.log(r)
    past=z[:,1].mean(1)-z[:,0].mean(1)
    future=z[:,:,1].mean(1)-z[:,:,0].mean(1)
    straight=z[:,1,1]-z[:,0,0]
    interaction=z[:,0,0]+z[:,1,1]-z[:,0,1]-z[:,1,0]
    need(np.max(abs(straight-past-future))<1e-12,"factorization")
    out={}
    for k,a in (("straight",straight),("past",past),("future",future)):
        ci=bounds(a,idx)
        count=signs(a)
        out[k]=dict(ratio=ci,sign=count,passed=bool(ci[1]>1 and count[2]<.05/3),log=a.tolist())
    return dict(cells=np.exp(z.mean(0)).tolist(),interaction=bounds(interaction,idx),tests=out)


def analyze(rows,labels):
    idx=np.random.default_rng(382687).integers(24,size=(60000,24))
    grid=np.full((24,2,2),-1)
    locks={}
    for i,(frame,p,f,flip) in enumerate(labels):
        need(grid[frame,p,f]==-1 and flip in (-1,1),"cell")
        grid[frame,p,f]=i
        for k,values in enumerate(rows[i]["through"]):
            normalized=values if flip==1 else [values[0],values[2],values[1]]
            need(len(values)==3 and normalized==locks.setdefault((frame,p,k),normalized),
                 "future leak")
    need(grid.min()>=0 and len(locks)==144,"factorial")
    angle,raw,norms,dots=[np.array([row[k] for row in rows]) for k in ("angle","raw","norms","dots")]
    products=norms[:,:1]*norms[:,1:]
    chord=np.arccos(np.clip(dots/products,-1.,1.))
    l2=np.sqrt(norms[:,:1]**2+norms[:,1:]**2-2*dots)
    err=float(abs(angle-chord).max())
    rel=float(abs(l2/raw-1).max())
    need(err<2e-9 and rel<2e-7 and np.all(raw>0) and np.all(angle>0),"distance arithmetic")
    results={}
    for name,data in (("angle",angle),("raw",raw)):
        d=data.mean(1)
        ratio=d[:,4]/d[:,0]
        results[name]=contrasts(ratio[grid],idx)
        need(np.array_equal(d[grid[:,:,0],0],d[grid[:,:,1],0]),"future-dependent onset")
    tests={k:all(z["tests"][k]["passed"] for z in results.values())
           for k in ("straight","past","future")}
    return dict(distance_errors=[err,rel],prefix_pairs=len(locks),metrics=results,passed=tests)


def validate(key):
    design_rec=read(file("design"))
    record=read(file(""))
    x,labels=design(key)
    need(len(key)==32 and sha(key)==design_rec["secret"] and sha(x.tobytes())==SOURCE==
         design_rec["source"]==record["inputs"] and design_rec["design"]==
         sha((HERE/"cross_design.py").read_bytes()),"opening")
    old,_=recover(bytes.fromhex(read(lab("opening.json"))["key"]))
    prev={v.tobytes() for v in old[:,0,3]}
    fresh={v.tobytes() for v in x[:,0,3]}
    need(len(fresh)==24 and not fresh&prev and len(prev)==60,"overlap")
    need(record["id"]==NAME and record["controller"]==sha((HERE/"cross_capture.py").read_bytes())
         and record["worker"]==WORKER and record["observations"]==2304 and len(record["rows"])==96 and
         record["io"]==[dict(cells=262144,mode="holo",steps=2304,reads=23464,sent=1537627008)] and
         record["archive"]["archive"]==read(lab("qwen.json"))["archive"]["archive"],"contact")
    r=record["resources"]
    need(r["oom"]==r["swap"]==r["boots"]==0 and r["peak"]<r["high_bytes"]==6*2**30 and
         not any(map(int,r["memory_events"].values())),"resource bounds")
    return analyze(record["rows"],labels)


def main(mode="verify",*args):
    files=[file("design"),file(""),*(HERE/k for k in ("cross_design.py","cross_capture.py",
           "PERSISTENCE.md","cross_score.py","score.py","capture.py","review.py"))]
    locks={str(p.relative_to(LAB.parent)):sha(p.read_bytes()) for p in files}
    if mode=="open":
        head=subprocess.check_output(["git","rev-parse","HEAD"],cwd=LAB,text=True).strip()
        for name,digest in locks.items():
            need(sha(subprocess.check_output(["git","show",head+":"+name],cwd=LAB))==digest,"commit")
        key=Path(args[0]).read_bytes()
        need(sha(key)==read(file("design"))["secret"],"secret")
        write(file("opening"),dict(commit=head,locks=locks,key=key.hex()))
    opening=read(file("opening"))
    need(opening["locks"]==locks,"drift")
    answer=validate(bytes.fromhex(opening["key"]))
    if mode=="open":
        write(file("results"),answer)
    need(answer==read(file("results")),"score drift")
    print("verified",answer["passed"])


if __name__=="__main__":
    main(*sys.argv[1:])
