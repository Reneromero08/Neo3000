"""Open once after outcome records commit. Repeat the arithmetic offline from disk."""
from pathlib import Path
import json
import sys
import subprocess
import numpy as np

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from design import design,write,sha,LAB,ID
from score import score,need
import tape
import attest
import mechanism
import capture

ROLES=dict(qwen="capture",mpnet="transfer",decode="transfer",community="mechanism",
           tape="tape",attest="attest")
FILES=[f"{k}.json" for k in (*ROLES,"design","groups")]+["predictions.npz"]
CODE=[p+".py" for p in ("design","score","capture","transfer","mechanism","tape","attest","review")]
CODE+=["PLAN.md","build.py","build.json","motion.c","motion_build.py","guest.json"]


def lab(tag):
    return LAB/(ID+"-"+tag)


def read(p):
    need(not p.is_symlink(),"symlink")
    return json.loads(p.read_bytes())


def pins():
    return {str(p.relative_to(LAB.parent)):sha(p.read_bytes()) for p in
            [*(lab(k) for k in FILES),*(HERE/k for k in CODE)]}


def validate(records,bank):
    q,m,d,c,t,a=[records[k] for k in ROLES]
    design_pin=read(lab("design.json"))
    groups=read(lab("groups.json"))
    for name,src in ROLES.items():
        rec=records[name]
        need(rec["id"]==ID+"-"+name and rec["controller"]==sha((HERE/(src+".py")).read_bytes()),
             "controller "+name)
        r=rec["resources"]
        need(r["peak"]<r["high_bytes"]==6*2**30 and r["max_bytes"]==8*2**30 and
             r["minimum_available"]>6*2**30 and r["swap"]==r["oom"]==0 and
             not any(map(int,r["memory_events"].values())) and r["boots"]==(19 if name=="tape" else 0),
             "limits")
    need(q["inputs"]==m["inputs"]==design_pin["input"]==capture.SOURCE and
         design_pin["design"]==sha((HERE/"design.py").read_bytes()),"design")
    need(sha((LAB/"neo-jdonor-20261215-alignment.json").read_bytes())==m["alignment"]==capture.MAP and
         sha((LAB/"neo-janchors-20261215-fit.json").read_bytes())==d["fit"],"calibration records")
    fit=read(LAB/"neo-janchors-20261215-fit.json")
    align=read(LAB/"neo-jdonor-20261215-alignment.json")
    need(d["arrays"]==fit["arrays"] and d["package"]==fit["weights"]==align["package"] and
         d["fit"]==align["fit"] and d["decoder"]==fit["decoder"] and d["count"]==fit["count"]==43952
         and m["mapping"]==align["mapping"] and m["model"]==align["mpnet"]["model"] and
         q["calibration"]==align["calibration"] and d["wires"]==[q["wire"],m["wire"]],"freeze")
    need(set(d["masked"])=={"models","relay/neo-guarded-j-20261215-parameters.npz",
         "bin/g-mpnet-"+m["model"][:14],"bin/g-motionx-"+q["inputs"][:14],
         "relay/"+ID+"-native.npz","relay/neo-jdonor-20261215-map.npz"} and
         "models" in m["masked"] and "relay/neo-janchors-20261215-fit.npz" in m["masked"],"roles")
    need(len(q["rows"])==120 and q["observations"]==m["rows"]==4800 and
         q["public"]==8 and q["replays"]==4 and len(m["references"])==4 and
         max(max(x[1:]) for x in m["references"])<1e-9 and
         max(x["error"]["max"] for x in (q,m))<2e-5 and
         max(max(x.values()) for x in d["reference"].values())<1e-11,"numerical checks")
    need(q["worker"]==c["worker"]==capture.WORKER==read(HERE/"build.json")["artifacts"]["motion"]
         and t["module"]==tape.GUEST==read(HERE/"guest.json")["motion.elf"],"builds")
    for source,steps,mode in ((q,4840,"holo"),(c,2304,"inject"),(t,96,"inject")):
        need(source["archive"]["archive"]==q["archive"]["archive"] and source["io"]==
             [dict(reads=23464,sent=1537627008,steps=steps,mode=mode,cells=262144)],"native IO")
    need(sha(lab("predictions.npz").read_bytes())==d["predictions"] and
         set(bank)=={r+"_"+s for r in ("q","m") for s in ("j","linear","residual")} and
         all(z.shape==(120,5,8,32 if k.endswith("_j") else 16) and z.dtype==np.dtype("<f8")
             and np.isfinite(z).all() and capture.digest(z)==d["hashes"][k] for k,z in bank.items())
         and d["hashes"]["q_j"]==q["wire_bytes"] and d["hashes"]["m_j"]==m["wire_bytes"],"messages")
    need(groups["controller"]==c["controller"]==tape.GROUP and
         groups["qwen"]==c["qwen"]==t["qwen"]==sha(lab("qwen.json").read_bytes()) and
         c["groups"]==sha(lab("groups.json").read_bytes()) and
         t["mechanism"]==sha(lab("community.json").read_bytes()) and
         a["tape"]==sha(lab("tape.json").read_bytes()),"intervention lineage")
    need(a["histories"]==120 and a["packets"]==16 and a["rebuilt_signals"]==288 and
         a["hidden_gram_max"]<1.e-12,"attested")
    gs=groups["groups"]
    need(len(gs)==3 and len(set(sum(gs,[])))==576 and all(
         sum(lo<=j<lo+2048 for j in g)==64 for g in gs for lo in range(0,6144,2048)) and
         tuple(c["order"])==mechanism.ARMS,"channel allocation")
    need(len(t["rows"])==4 and len(c["rows"])==48,"frame counts")
    for n,k in enumerate((0,1,24,25)):
        row=t["rows"][n]
        ref=c["rows"][k]
        need(row["i"]==ref["i"] and len(row["arms"])==4 and
             ref["arms"]["clean"]["final_state"]!=ref["arms"]["keep"]["final_state"],"causal")
        x,w,meta=tape.geometry(bank["q_j"][row["i"],1,2:5])
        need(meta["words"]==row["geometry"]["words"] and
             a["coordinates"][n]==[capture.digest(x)]*4 and
             abs(meta["norm"]-row["geometry"]["norm"])<1e-12 and
             row["geometry"]["error"]<=row["geometry"]["bound"],"OP162 orientation")
        for arm,(mode,seed) in zip(row["arms"],tape.MODES,strict=True):
            need(arm["tape"]==arm["after"]==attest.mark(seed) and
                 (arm["mode"],arm["seed"])==(mode,seed),"tape")
            if mode==2:
                need(arm["error"]==7 and not {"downstream","delta","wedge"}&arm.keys(),"fault")
            else:
                need(arm["error"]==0 and arm["downstream"]==ref["arms"]["clean" if mode else "keep"]
                     and arm["wedge"]==(sha(bytes(w.nbytes)) if mode else meta["words"]),"output")
        need(row["arms"][0]["delta"]==row["arms"][1]["delta"]!=row["arms"][2]["delta"]==
             sha(bytes(6144)),"independent seed")


def recover(key):
    spec=read(lab("design.json"))
    need(len(key)==32 and sha(key)==spec["secret"],"opening key")
    x,labels=design(key)
    need(sha(x.tobytes())==spec["input"],"observation regeneration")
    return x,labels


def read_inputs():
    records={r:read(lab(r+".json")) for r in ROLES}
    with np.load(lab("predictions.npz"),allow_pickle=False) as f:
        bank={k:f[k] for k in f.files}
    validate(records,bank)
    return records,bank


def result(records,bank,key):
    x,labels=recover(key)
    community=records["community"]
    need(mechanism.frames(x)==[r["i"] for r in community["rows"]],"delivery order")
    return score(labels,records["qwen"],bank,community)


def main(mode="verify",*args):
    opening=lab("opening.json")
    outcome=lab("results.json")
    if mode=="open":
        locks=pins()
        head=subprocess.check_output(["git","rev-parse","HEAD"],cwd=LAB,text=True).strip()
        for name,digest in locks.items():
            need(sha(subprocess.check_output(["git","show",head+":"+name],cwd=LAB))==digest,"commit")
        read_inputs()
        key=Path(args[0]).read_bytes()
        recover(key)
        write(opening,dict(commit=head,locks=locks,key=key.hex()))
    need(mode in ("verify","open"),"mode")
    public=read(opening)
    need(pins()==public["locks"],"evidence drift")
    answer=result(*read_inputs(),bytes.fromhex(public["key"]))
    if mode=="open":
        write(outcome,answer)
    def compare(a,b):
        if isinstance(a,list):
            return len(a)==len(b) and all(compare(u,v) for u,v in zip(a,b))
        if isinstance(a,dict):
            return a.keys()==b.keys() and all(compare(v,b[k]) for k,v in a.items())
        if isinstance(a,float):
            return np.isclose(a,b,atol=2e-10,rtol=1e-9)
        return a==b
    need(compare(answer,read(outcome)),"result mismatch")
    print("verified",answer["passed"])


if __name__=="__main__":
    main(*sys.argv[1:])
