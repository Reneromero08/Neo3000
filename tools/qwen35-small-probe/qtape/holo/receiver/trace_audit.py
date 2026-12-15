"""Read-only MPNet discrepancy audit and descriptive summaries."""
import hashlib
import json
from pathlib import Path

import numpy as np

import mp_trace as m
from mp_trace import need

HERE=Path(__file__).resolve().parent
LAB=HERE.parents[4]/"lab"


def sha(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def checked(x,n):
    a=np.asarray(x,float)
    need(a.shape==(n,) and np.isfinite(a).all(),"row shape")
    return a


def audit(r):
    prior="neo-guarded-j-20261215-"
    cal=json.loads(m.read(LAB/(prior+"calibration.json"),m.CAL))
    need(r["id"]==m.ID and r["runtime"]==m.RUNTIME and r["study"]==m.STUDY and
         r["controller"]==sha(HERE/"mp_trace.py") and r["sources"]==m.SOURCES and
         r["calibration"]==m.CAL and r["model"]==cal["checks"]["D"]["model"],"trial")
    frozen=HERE.parent/"guarded"
    need(sha(frozen/"study.py")==m.STUDY and sha(frozen/"runtime.py")==m.RUNTIME and
         sha(frozen/"mpnet.py")=="24358057be037796391f9fbfc52daf366365b3289946ea9fffb6db4e19ee5d3c",
         "dependency")
    need(set(r["panels"])=={"calibration",*m.SOURCES},"panels")
    z=r["resources"]
    need(z["boots"]==z["oom"]==z["swap"]==0 and z["peak"]<z["high_bytes"]==6<<30 and
         z["max_bytes"]==8<<30 and z["minimum_available"]>6<<30,"limits")
    need(set(r["coefficients"])==set("BCD") and
         all(0<v<np.inf for v in r["coefficients"].values()),"norms")
    out={"norms":r["coefficients"]}
    for name,record in r["panels"].items():
        t=record["traces"]
        need(set(t)==set(m.STAGES) and len(record["layers"])==13,"coverage")
        old=name in m.SOURCES
        if old:
            v=json.loads(m.read(LAB/(prior+name+"-receiver.json"),m.SOURCES[name]))
            a,b=[np.array(v["scores"]["D"][k]) for k in ("dense","live")]
            cases,controls=m.controls(a,b)
            need([list(v) for v in cases]==record["cases"] and
                 [list(v) for v in controls]==record["matches"],"selection")
            i,j=map(list,zip(*(cases+controls)))
            n=len(cases)*2
            errors=[]
            for k,original in (("dense",a[i,j]),("live",b[i,j])):
                actual=checked(t[k]["score"],n)
                errors.append(float(abs(actual-original).max()))
                need(np.array_equal(np.sign(actual),np.sign(original)) and errors[-1]<=1e-8,"replay")
            out[name+"_replay_max"]=max(errors)
        else:
            n=16
        for tag in ("dense","live"):
            need(0<=t[tag]["reference_error"]<1.e-8,"FP64")
            for k in ("score","double","last_round","feature_norm","double_feature_norm","query_norm"):
                checked(t[tag][k],n)
        for test in record["layers"]:
            for key in ("object_l2","query_l2","feature_l2"):
                need((checked(test[key],n)>=0).all(),"layer norm")
        need(not any(record["layers"][0]["query_l2"]),"query leakage")
        need(len(record["affine_delta"])==4 and
             all((checked(z,n)>=0).all() for z in record["affine_delta"]),"projection")
        for key,index in ([("flips",slice(0,n//2)),("controls",slice(n//2,n))]
                          if old else [("public",slice(None))]):
            def diff(a,b):
                return int((np.sign(a)!=np.sign(b)).sum())
            def col(field,tag="dense"):
                return checked(t[tag][field],n)[index]
            def compare(field):
                return diff(col(field),col(field,"live"))
            def distance(field):
                return float(abs(col(field)-col(field,"live")).max())
            f=col("feature_norm")
            movement=np.asarray(record["layers"][-1]["feature_l2"])[index]
            sensitivity=r["coefficients"]["D"]*movement
            need(np.all(abs(col("score")-col("score","live"))<=sensitivity+1.e-8),"readout bound")
            d=dict(rows=len(f),f32=compare("score"),f64=compare("double"),last=compare("last_round"),
                   delta32=distance("score"),delta64=distance("double"),
                   median_feature=float(np.median(f)),median_query=float(np.median(col("query_norm"))),
                   median_change=float(np.median(movement)),
                   median_ratio=float(np.median(f/col("query_norm"))),
                   transitions=[diff(col("score",u),col("score",v)) for u,v in zip(m.STAGES,m.STAGES[1:])],
                   first_query=[next((j for j,a in enumerate(record["layers"]) if a["query_l2"][i]>0),None)
                                for i in np.arange(n)[index]])
            if key=="flips":
                s=record["suffix"]
                d["through"]={k:diff(checked(s["dense"][k],n//2),checked(s["live"][k],n//2))
                              for k in ("4","8","11")}
                d["changed_from_double"]={k:diff(col("score",k),col("double",k))
                                           for k in ("dense","live")}
                d["min_abs_double"]=min(float(abs(col("double",k)).min()) for k in ("dense","live"))
                d["per_case"]=[]  # show all transitions, including reversals
                for j,pair in enumerate(cases):
                    signs=[int(np.sign(col("score",k)[j])) for k in m.STAGES]
                    need(signs[0]!=signs[-1],"lost flip")
                    d["per_case"].append([*pair,*signs,
                           int(np.sign(col("double")[j])),int(np.sign(col("double","live")[j]))])
            out[name+"_"+key]=d
    return out


def run():
    return audit(json.loads((LAB/(m.ID+".json")).read_bytes()))


if __name__=="__main__":
    print(json.dumps(run(),sort_keys=True,indent=2))
