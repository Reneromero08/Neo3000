"""Open both prediction panels together. No model, worker, or packet generation."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys

import numpy as np

import panels as p
import study
import runtime as rt

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"jspace"))
import capture
import bridge
import statistics_j as st


def exact_p(delta):
    # With two subjects and two questions per matched pair, half-credited ties
    # give multiples of 1/8. Count the conditional sign distribution exactly.
    z = np.rint(8*delta).astype(int)
    p.need(np.array_equal(z/8,delta), "pair lattice")
    counts = {0:1}
    for value in np.abs(z).tolist():
        tmp = {}
        for k, n in counts.items():
            for v in (k-value,k+value):
                tmp[v] = tmp.get(v,0)+n
        counts = tmp
    return sum(v for k,v in counts.items() if k>=int(z.sum()))/2**len(z)


def pairs(v):
    x = np.asarray(v, float)
    p.need(x.shape[0] == p.N, "sample count")
    return x.reshape(p.N//2,-1).mean(1)


def describe(credit):
    u = pairs(credit)
    return dict(rate=float(u.mean()), ci95=st.interval(u), points=float(credit.sum()),
                n=credit.size, ties=int((credit==.5).sum()),
                simple=float(credit[:,0].mean()), compound=float(credit[:,1].mean()))


def contrast(a, b):
    delta = pairs(a-b)
    return dict(gap=float(delta.mean()), ci95=st.interval(delta), p=exact_p(delta), minimum=.08)


def git(*args):
    return subprocess.check_output(["git", *args], cwd=p.LAB.parent)


def committed(path, rev):
    rel = str(path.relative_to(p.LAB.parent))
    raw = git("show",rev+":"+rel)
    p.need(path.read_bytes()==raw, "committed bytes")
    return raw


def read_seals():
    opening = json.loads(p.record("opening").read_bytes())
    rev = opening["commit"]
    p.need(len(rev)==40 and all(c in "0123456789abcdef" for c in rev), "Git ID")
    git("merge-base","--is-ancestor",rev,"HEAD")
    p.need(not git("ls-tree",rev,"--","lab/"+p.record("opening").name).strip(), "early key")
    controller = p.sha(committed(HERE/"study.py",rev))
    p.need(p.sha(committed(HERE/"mpnet.py",rev)) == study.MPNET and
           p.sha(committed(HERE/"runtime.py",rev)) == study.RUNTIME, "code dependency")
    cal = committed(p.record("calibration"),rev)
    train = json.loads(cal)
    p.need(train["controller"]==controller and train["maps"]==study.MAPS and
           train["count"]==512, "calibration")
    for name in p.KEYS:
        source,idx,q = p.panel(bytes.fromhex(opening["keys"][name]),name)
        roles = []
        for side in ("sender","receiver"):
            path = p.record(name+"-"+side)
            buf = committed(path,rev)
            d = json.loads(buf)
            p.need(p.sha(buf)==opening["locks"][path.stem] and d["id"]==path.stem and
                   d["controller"]==controller and d["guest"]==rt.MIXED and
                   d["calibration"]==p.sha(cal) and d["runtime"]==study.RUNTIME, "seal")
            m = d["resources"]
            p.need(m["oom"]==m["swap"]==0 and m["peak"] < rt.HIGH and
                   m["boots"] == d["tape"]["programs"]+2,"accounting")
            roles.append(d)
        a,b = roles
        p.check_scores(b)
        for d, expected in [(a,(48,384,0)),(b,(240,2304,48))]:
            tape = d["tape"]
            total, rows, guards = expected
            p.need(tape["guest"]==rt.MIXED and tape["programs"]==len(tape["packets"])==total
                   and tape["rows"]==rows and tape["opcounts"]=={"55":guards,"57":total-guards,"58":0},
                   "tape coverage")
        wire = p.channel(a,idx)
        p.need(a["inputs"]==p.sha(source.astype("<f8").tobytes()) and
               a["maps"]==study.MAPS and a["repeat"]==p.sha(np.asarray(a["shared"],"<f8").tobytes())
               and b["wire"]==p.sha(wire) and b["query"]==p.sha(q.astype("<f8").tobytes()), "channel")
        for label in "BCD":
            row = b["details"][label]
            p.need(row["common"]==b["wire"] and row["fresh_rollbacks"]==0 and
                   row["injected_rollbacks"]==p.N and row["seed_equal"] and
                   row["readout"]==train["checks"][label]["readout"] and
                   row["received"]["live"] == row["received"]["severed"] == row["received"]["late"],
                   "guarded input")
        yield name, source[idx], q, b


def evaluate(name, x, q, b, tests):
    truth = np.sign((x[:,None,:]*q).sum(-1))
    p.need(truth.shape==(p.N,2) and (abs(truth)==1).all(), "truth")
    calibration = capture.training()[:512]
    raw = capture.sensor(calibration,"A").astype(float)
    basis,_ = np.linalg.qr(capture.sensor(np.eye(16),"A").astype(float).T)
    prediction = bridge.ridge(raw@basis,calibration,capture.sensor(x,"A").astype(float)@basis)
    sensor = (prediction[:,None,:]*q).sum(-1)
    donor = st.credit(np.asarray(b["donor"]),truth)
    results = dict(sensor=describe(st.credit(sensor,truth)), donor=describe(donor))
    for model in "BCD":
        margins = {k:np.asarray(v) for k,v in b["scores"][model].items()}
        v = margins["live"]
        p.need(np.array_equal(margins["cross"],v[:,::-1]) and
               np.array_equal(margins["swap"],v[np.arange(p.N)^1]), "permutation")
        credit = {k:st.credit(v,truth) for k,v in margins.items()}
        actual = credit["live"]
        prefix = name+"/"+model+"/"
        for comparator in ("null","rotate","swap","cross","severed"):
            tests[prefix+comparator] = contrast(actual, credit[comparator])
        for j,label in enumerate(("simple","compound")):
            tests[prefix+label] = contrast(actual[:,j], .5)
        mismatch = int(np.count_nonzero(np.sign(v)!=np.sign(margins["dense"])))
        p.need(mismatch==b["details"][model]["sign_differences"], "dense parity")
        results[model] = dict(arms={k:describe(a) for k,a in credit.items()},
                              dense_sign_errors=mismatch, donor_comparison=contrast(actual,donor))
    return results


def report():
    tests = {}
    panels = {name:evaluate(name,x,q,b,tests) for name,x,q,b in read_seals()}
    p.need(len(tests)==42, "contrast family")
    st.holm(tests)
    return dict(id=p.ID, panels=panels, tests=tests, clusters=64, resamples=st.BOOT,
        transfer=all(t["pass"] for t in tests.values()),
        precision=all(panel[m]["dense_sign_errors"]==0 for panel in panels.values() for m in "BCD"))


if __name__=="__main__":
    result = report()
    with p.record("report").open("x") as f:
        json.dump(result,f,sort_keys=True,allow_nan=False,indent=2)
        f.write("\n")
    print(result["transfer"], result["precision"])
