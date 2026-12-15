"""Post-opening checks only. Never changes the analysis of a registered panel."""
from pathlib import Path
import sys
import numpy as np

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import score
import review
from score import need
from review import read,lab,sha,write


def check_angular(g,labels,original):
    # Independent direct reconstruction from each Gram with a PSD square root.
    errors=[]
    for kind in ("velocity","direct"):
        terms=[[] for _ in range(24)]
        for gram,row in zip(g,labels,strict=True):
            s,v=np.linalg.eigh(gram)
            z=v*np.sqrt(np.maximum(s,0))
            p=z[2]
            def log(a):
                y=a-(p@a)*p
                return y/np.linalg.norm(y)*np.arctan2(np.linalg.norm(y),p@a)
            mag=[]
            for arm in row[4:]:
                y=z[8+5*(arm-1)]
                mag.append(np.linalg.norm(log(y)-log(z[3])) if kind=="velocity" else
                           2*np.arcsin(.5*np.linalg.norm(y-z[3])))
            terms[row[1]].append(np.log(sum(mag[:2])/sum(mag[2:])))
        error=float(np.max(abs(np.mean(terms,axis=1)-original[kind]["frame_log"])))
        need(error<1.e-8,"independent frame effect")
        errors.append(error)
    return errors


def survival(g,labels):
    # Independent pairing. No selection by initial effect size.
    out=[[] for _ in range(24)]
    for gram,(_,i,_,_,a,b,c,d) in zip(g,labels,strict=True):
        def pulse(n):
            j=8+5*(n-1)
            return np.arccos([gram[3+k,j+k] for k in range(5)])
        ratio=(pulse(c)+pulse(d))/(pulse(a)+pulse(b))
        out[i].append(np.log(ratio/ratio[0]))
    rows=np.mean(out,axis=1)
    return dict(ratio=np.exp(rows.mean(0)).tolist(),positive=int((rows[:,-1]>0).sum()))


def run():
    row=read(lab("row.json"))
    dec=read(lab("decode.json"))
    q=read(lab("qwen.json"))
    need(row["controller"]==sha((HERE/"row_wire.py").read_bytes()) and
         row["package"]==dec["package"] and row["arrays"]==dec["arrays"] and
         row["capture"]==sha(lab("qwen.json").read_bytes()) and
         row["decode"]==sha(lab("decode.json").read_bytes()) and
         row["predictions"]==sha(lab("rowwise.npz").read_bytes()) and
         row["wire"]==q["wire_bytes"],"row diagnostic")
    records,bank=review.read_inputs()
    j=bank["q_j"]
    drift=np.flatnonzero((j[:,1:,:3]!=j[:,:1,:3]).any(axis=(1,2,3))).tolist()
    need(drift==row["histories"] and all(len(set(x))>1 for x in row["exponents"]),"exponents")
    with np.load(lab("rowwise.npz"),allow_pickle=False) as data:
        for k,v in data.items():
            need(np.max(abs(v-bank[k]))==row["errors"][k] and
                 np.all(v[:,1:,:3]==v[:,:1,:3]),"prefix")
            bank[k]=v
    x,labels=review.recover(bytes.fromhex(read(lab("opening.json"))["key"]))
    original=read(lab("results.json"))
    revised=score.score(labels,q,bank,records["community"])
    g=score.unpack(q["rows"],"state")
    out={}
    for start,name in ((24,"primary"),(72,"replica")):
        subset=slice(start,start+48)
        old=original["panels"][name]["data"]
        new=revised["panels"][name]["data"]
        change={k:float(new[k]["velocity"]["ratio"][0]-old[k]["velocity"]["ratio"][0])
                for k in ("q_j","q_residual","q_linear")}
        out[name]=dict(change=change,posthoc=survival(g[subset],labels[subset]),
                       errors=check_angular(g[subset],labels[subset],old["state"]),
                       gate=revised["panels"][name]["transfer"]["j"]["passed"])
    return out


if __name__=="__main__":
    result=run()
    if sys.argv[1:]==["record"]:
        write(lab("diagnostic.json"),result)
    need(result==read(lab("diagnostic.json")),"diagnostic drift")
    print(result)
