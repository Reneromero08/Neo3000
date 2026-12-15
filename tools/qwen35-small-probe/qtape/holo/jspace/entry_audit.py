"""Separate, one-shot comparison of pre-attention reconstruction vs late injection."""
import json
from pathlib import Path
import sys

import numpy as np

import audit
import bridge
import capture as c
from custody import pack
import entry_local as el
import statistics_j as st

REGISTER = "e08fba41c4a7ff1910b1145941c1b099a73497ce"
SOURCE = "ad92a9383f5341d585a908654104b58984d2e03956ae859cd2b19e02e12d4eb5"
RECEIVER = "901c555da7235854bb48729f78ac1cb489f0911af2d91a4261b6973fd89eac8e"


def check_history(freeze,seal):
    audit.history([(REGISTER,["entry_local.py","entry_send.py","ENTRY.md"],["report","opening"],
                    ["entry-sender","entry-receiver","entry-opening"]),
                   (freeze,["entry_receive.py","entry_audit.py"],[],["entry-receiver","entry-opening"]),
                   (seal,[],["entry-sender","entry-packet","entry-receiver"],["entry-opening"])])


def verify(s,p,r):
    c.need(audit.code("entry_send")==SOURCE==s["controller"]==p["controller"] and
           audit.code("entry_receive")==RECEIVER==r["controller"],"controllers")
    prior = audit.read("sender")
    c.need(s["selection"]==r["selection"]==audit.SELECTION and s["archive"]==prior["archive"]
           and s["bank"]==prior["banks"][0] and s["guest"]==prior["guest"]
           and s["capture"]["probes"]==prior["capture"]["probes"]
           and s["capture"]["rows"]==136 and s["capture"]["final"]==c.REF,"invariance")
    c.need(p["source"]==audit.digest("entry-sender") and p["checker"]==audit.code("packet")
           and p["programs"]==p["midpoints"]==len(s["boots"])==256 and p["paired"]==c.N
           and p["live_products"]==4194304 and s["parity_max"]<1e-9,"packet")
    c.need(r["models"]==audit.read("receiver")["models"] and r["common"]["B"]==r["common"]["C"]
           and r["gauge_error"]<1e-10,"receivers")
    for i,row in enumerate(s["boots"]):
        x = np.asarray(s["off" if i>=128 else "on"][i%128],"<f8")
        c.need(row["profile"]==c.digest(x) and (row["tape"]==row["mid"])==row["disabled"]==(i>=128)
               and row["consumer"]==(43 if x[-4:].argmax()<2 else 45),"emission")


def evaluate(truth,arms):
    scores = {k:st.credit(np.asarray(v),truth) for k,v in arms.items()}
    records = {k:dict(points=float(z.sum()),ties=int((z==.5).sum()),rate=float(z.mean()),
                      ci=st.interval(z.mean(1))) for k,z in scores.items()}
    tests = {}
    for role in "BC":
        live = scores[role+"_early"]
        for contrast in ["half","late","shift","disabled","cross"]:
            name = role+"_"+contrast
            null = .5 if contrast=="half" else scores[name]
            z = (live-null).mean(1)
            tests[name] = dict(minimum=.10 if contrast=="half" else .08,gap=float(z.mean()),
                               ci=st.interval(z),p=st.exact(z))
    st.holm(tests)
    heads = {k:all(tests[k+"_"+j]["pass"] for j in ["half","late","shift","disabled"])
             for k in "BC"}
    routed = {k:bool(heads[k] and tests[k+"_cross"]["pass"]) for k in "BC"}
    gates = dict(transfer=all(heads.values()),routing=all(routed.values()),heads=heads,routed=routed,
                 beats_bypass=all(records[k+"_early"]["points"]>records["raw"]["points"] for k in "BC"))
    return dict(arms=records,tests=tests,gates=gates,subjects=128,decisions=256,
                positives=int((truth>0).sum()))


def analyze(key):
    s,p,r = [audit.read("entry-"+k) for k in ["sender","packet","receiver"]]
    verify(s,p,r)
    x,d,q,idx = el.sample(key)
    src,query = el.raw(key)
    c.need(c.sha(src)==s["goals"] and c.sha(query)==r["query"] and
           c.sha(el.wire(key,s))==r["wire"],"opening")
    import custody
    old = bytes.fromhex(json.loads(audit.file("opening").read_bytes())["key"])
    all_rows = np.vstack([x,d,*custody.generate(old)[:2],c.training()])
    c.need(len(np.unique(all_rows,axis=0))==len(all_rows),"novelty")
    truth = np.sign(np.take_along_axis(x[idx],q,axis=1))
    arms = {k+"_"+name:v for k,rows in r["arms"].items() for name,v in rows.items()}
    arms["donor"] = r["donor"]
    basis,_ = np.linalg.qr(c.sensor(np.eye(16),"A").astype(float).T)
    train = c.training()[:c.CAL]
    raw = bridge.ridge(c.sensor(train,"A") @ basis,train,c.sensor(x[idx],"A") @ basis)
    arms["raw"] = np.take_along_axis(raw,q,axis=1)
    report = evaluate(truth,arms)
    report["opposite"] = {}
    diff = truth[:,0]!=truth[:,1]
    for role in "BC":
        report["opposite"][role] = dict(n=int(diff.sum()),**{arm:float(st.credit(np.asarray(
            arms[role+"_"+arm]),truth)[diff].sum()) for arm in ("early","cross","late","fixed")})
    return report


def main(argv):
    if argv:
        directory,freeze,seal = argv
        check_history(freeze,seal)
        key = (Path(directory)/"entry-key").read_bytes()
    else:
        head = json.loads(el.path("opening").read_bytes())
        check_history(head["freeze"],head["seal"])
        freeze,seal,key = head["freeze"],head["seal"],bytes.fromhex(head["key"])
    result = analyze(key)
    hashes = {k:audit.digest("entry-"+k) for k in ("sender","packet","receiver")}
    opening = dict(id=el.ID,freeze=freeze,seal=seal,key=key.hex(),records=hashes)
    for name,data in [("opening",opening),("report",result)]:
        raw = pack(data)
        if argv:
            with el.path(name).open("xb") as out:
                out.write(raw)
        c.need(el.path(name).read_bytes()==raw,"result bytes")
    print("verified",el.ID,c.sha(pack(result)),result["gates"])


if __name__=="__main__":
    main(sys.argv[1:])
