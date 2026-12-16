"""Post-opening diagnostics only. Simulate storage rounding at the measured read boundary."""
from pathlib import Path
import sys
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parent))
import material as m
import score_address as s
import protocol as pr
import seal


def round_read(x,fmt):
    if fmt=="fp32":
        return x
    if fmt=="fp16":
        return x.astype("<f2").astype("<f4")
    if fmt=="bf16":
        # Round float32 to nearest, ties to even.
        u=np.ascontiguousarray(x,dtype="<f4").view("<u4")
        return ((u+np.uint32(32767)+((u>>16)&1))&np.uint32(0xffff0000)).view("<f4")
    raise ValueError("storage")


def test_formats():
    a=np.array([1.,1.+1./256,1.+3./256,-1.-1./256,0.,.5],"<f4")
    expected=np.array([1.,1.,1.+2./128,-1.,0.,.5],"<f4")
    seal.need(np.array_equal(round_read(a,"bf16"),expected),"ties")


def review():
    test_formats()
    _,rec,b=seal.verify()
    scores=seal.load(m.file("results.json"))
    seal.need(scores["receipts"]=={k:m.sha(m.file(k+".json").read_bytes()) for k in rec},"sources")
    w=b["writes"]
    pool,extra=s.unpack(b)
    choice=extra["singleton"]
    goal=s.targets(w["values"],w["first"])
    report={}
    for c,condition in enumerate(s.CELLS):
        record={}
        for fmt in ("fp32","fp16","bf16"):
            observed=round_read(b["reads"]["taps"][:,c],fmt)
            error=[]
            for i,swap in np.ndindex(m.N,2):
                k,_,q=pr.schedule(*w["keys"][i],w["first"][i],c,swap)
                for j,cue in enumerate(q):
                    truth=goal[i,swap,j]
                    v=pr.route(k,cue,observed[i,swap,j])[0][1]
                    error.append(np.linalg.norm(v-truth)/np.linalg.norm(truth))
            med,p95,peak=np.quantile(error,[.5,.95,1.])
            record[fmt]=dict(median=float(med),p95=float(p95),peak=float(peak),
                             above_one_percent=int((np.array(error)>.01).sum()),n=len(error))
        seal.need(np.isclose(record["fp32"]["peak"],scores["reconstruction"][condition]["conditioned"]["max"],
                             rtol=1e-7,atol=2e-9),"FP32 anchor")
        record["singleton_vector_drift"]={arm:float(abs(pool[arm][:,c]-choice).max()) for arm in
                                          ("conditioned","decoded_dual","clocks")}
        report[condition]=record
    return dict(cells=report,stage="post-opening, rounding the 35 measured coordinates per head only",
                digest=m.sha(m.file("results.json").read_bytes()))


if __name__=="__main__":
    result=review()
    f=m.file("precision.json")
    if sys.argv[1:]==["--publish"]:
        m.old.write(f,result)
    s.compare(result,seal.load(f))
    print(result["cells"]["joint"])
