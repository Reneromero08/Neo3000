"""Verify published responses, grades, controls and custody without models or VMs."""
import json
import math
from pathlib import Path
import struct
import subprocess
import sys

import numpy as np

import all_contrasts
import bearing_audit
import codebook
import confirm
import confirm_audit
import cross_audit
import crossfit
import exchange
import image_audit
import image_channel as c
import image_contact
import isolate
import linear_control
import minilm
import packet_check
import tape
import within_digit

ROOT = image_audit.LAB.parent
SOURCE = Path(__file__).resolve().parent


def sha(path):
    return c.digest(path.read_bytes())


def read(path):
    return json.loads(path.read_bytes())


def near(x, y):
    # BLAS/SVD roundoff in offline controls. Hash commitments use exact bytes.
    if type(x) is not type(y):
        return False
    if isinstance(x, dict):
        return x.keys() == y.keys() and all(near(x[k],y[k]) for k in x)
    if isinstance(x, list):
        return len(x) == len(y) and all(near(a,b) for a,b in zip(x,y))
    if isinstance(x, float):
        return math.isfinite(x) and math.isclose(x, y, rel_tol=1e-9, abs_tol=1e-10)
    return x == y


def bound(hits, n, lower):
    # Bernoulli KL in bits. Allow one extra drawing point in the 53-bit grid.
    q = 1/8 + 2**-53
    def divergence(p):
        if p <= q:
            return 0.
        if p == 1:
            return -math.log2(q)
        return p*math.log2(p/q)+(1-p)*math.log2((1-p)/(1-q))
    tail = sum(math.comb(n,k)*q**k*(1-q)**(n-k) for k in range(hits,n+1))
    return dict(tail=tail, bits_at_estimate=divergence(hits/n), lower_bits=divergence(lower))


def capture(study, n, width):
    base = image_audit.LAB
    path = base / f"{study}-sender.json"
    a = read(path)
    suffix = "wire" if width == 16 else "packet"
    r = read(base / f"{study}-{suffix}-audit.json")
    wire_checker = (sha(Path(packet_check.__file__)) if n==261 else
                    "90ffc8ae8df1cd29fc2b8348da16ce44537608281537fe9dffd8916357a1282a")
    checker = wire_checker
    if width != 16:
        checker = "9460661f832ff04d6f6b3d7c4b14f3cd1d1b68ae022a2a68afa3968847c41562"
    if width != 36:
        wire = read(base / f"{study}-wire-audit.json")
        c.check(wire["checker"] == wire_checker and
                all(wire[k] == v for k,v in r.items() if k != "checker") and
                len(wire["max_affine_errors"]) == width//8 and
                all(0 <= e < 1e-10 for e in wire["max_affine_errors"]), "projection receipt")
    c.check(a["guest"] == tape.GUEST and a["archive"] == tape.PACKED
            and a["codec"] == tape.CODEC and a["worker"] == exchange.STRICT, "source pin")
    c.check(a["workers"][0]["sent"] == 1537627008 and a["workers"][0]["reads"] == 23464,
            "weight access")
    c.check(r["study"] == study and r["source"] == sha(path)
            and r["checker"] == checker, "independent receipt")
    c.check(r["matched_inputs"] == r["distinct_observations"] == n
            and r["programs"] == r["midpoint_checks"] == len(a["boots"]) == 2*n
            and r["live_products"] == n*width*1024, "accounting")
    c.check(len({b["packet"] for b in a["boots"]}) == 2*n, "packet reuse")
    for j, b in enumerate(a["boots"]):
        c.check(b["seed"] == 17 and b["tape"] == c.digest(packet_check.tape(17))
                and b["disabled"] == (j >= n) and b["scores"] == width, "tape pairing")
        c.check(all(len(bytes.fromhex(b[k])) == 32 for k in
                    ("trace","packet","profile","tape","mid")), "packet field")
    return r["midpoint_checks"]


def diagnostic():
    d = read(image_audit.artifact("v14"))
    sender = image_audit.artifact("sender")
    c.check(d["inputs"] == sha(sender) and d["role"]=="v14" and d["study"]==c.STUDY
            and d["commitment"]==c.COMMIT and d["controller"]==sha(Path(image_contact.__file__))
            and d["sources"]==image_contact.SOURCES and d["oom"]==d["swap"]==0
            and d["minimum_available"] > 6 << 30, "diagnostic provenance")
    bank = codebook.books(read(sender)["v14_source"])
    for row in d["trials"]:
        bits,seed = row["bits"],row["seed"]
        raw = struct.pack("<II",bits,seed)+bank.tobytes()
        envelope = struct.pack("<8s4I32s2I",b"HOLO140",1,52,0,len(raw),bytes.fromhex(c.digest(raw)),17,0)
        c.check(row["remaining"] == sum(codebook.keep(j,seed) for j in range(64))
                and row["packet"]==c.digest(envelope+raw)
                and row["tape"]==c.digest(packet_check.tape(17)), "V14 frame")
    totals = np.array(image_audit.diagnostic())
    c.check(np.all(totals[:,:,2]==totals[0,:,2]), "binding unexpectedly depends on damage")
    return np.column_stack((totals[:,:,:2].sum(0),totals[0,:,2])).tolist()


def history(study, frozen, seal, names, roles):
    """Compare archived files to the actual Git trees. No checkout or signing claim."""
    def git(*args):
        return subprocess.check_output(["git","-C",str(ROOT),*args])
    git("merge-base","--is-ancestor",frozen,seal)
    git("merge-base","--is-ancestor",seal,"HEAD")
    for name in names:
        path = SOURCE / (name+".py")
        c.check(git("show", frozen+":"+path.relative_to(ROOT).as_posix()) == path.read_bytes(),
                "source drift "+name)
    for role in roles:
        path = image_audit.LAB / f"{study}-{role}.json"
        c.check(git("show",seal+":"+path.relative_to(ROOT).as_posix())==path.read_bytes(), "record drift")
    opened = "lab/"+study+"-opening.json"
    c.check(not git("ls-tree",seal,"--",opened),"opening already present at seal")
    c.check(not git("ls-tree",frozen,"--","lab/"+study+"-receiver.json"),"early receiver")
    secret = read(ROOT/opened)["seed"]
    c.check(secret.encode() not in git("show",seal+":lab/RELAY.md"),"early key")
    c.check(read(ROOT/opened)["result"] is not None,"no result")


def first_pair(source):
    for name, digest in {**isolate.PINS,**image_contact.SOURCES}.items():
        c.check(sha(SOURCE/(name+".py")) == digest, "pin "+name)
    history(isolate.STUDY,"f6e509c","bd9f3a3",["blind","isolate","replication"],
            ["sender","receiver","seal"])
    history(c.STUDY,"a8418c4","b55cfb9",["image_channel","image_contact","image_audit",
            "codebook","minilm","bearing_audit","uncertainty"],["sender","receiver","seal","v14"])
    bearing = bearing_audit.main(["verify"])
    metric = bearing["arms"]["aligned"]["averaged"]
    for role in ("sender","receiver"):
        d = read(image_audit.artifact(role))
        c.check(d["sources"]==image_contact.SOURCES,"source digests")
    c.check(d["encoder"]==minilm.CHECKPOINT and d["observations"]==[1280,768]+[128]*8,
            "MiniLM source and count")
    saved = read(image_audit.artifact("opening"))
    key = bytes.fromhex(saved["seed"])
    recomputed = image_audit.grade(image_audit.design(source,key),key)
    c.check(near(recomputed,saved["result"]), "image grade")
    for name,module in (("conditional",within_digit),("linear",linear_control)):
        c.check(near(module.run(source),read(image_audit.artifact(name))),name+" result")
    return dict(bearing=bearing["transfer"],information=bound(metric["within_22_5"],64,metric["interval"][0]),
                images=recomputed["joint"],v14=diagnostic())


def ledger(verdicts):
    with (image_audit.LAB/"results.jsonl").open() as source:
        rows = [json.loads(s) for s in source if "neo-relay-" in s]
    for name,ok in verdicts.items():
        row, = [item for item in rows if item["id"] == name]
        c.check(row["verdict"] == ("accept" if ok else "reject") and not row["unbounded_bridge"]["claimed"],
                "decision "+name)
        c.check(sha(ROOT/row["artifact"]) == row["artifact_sha256"],"artifact "+name)
        for k,v in row["configuration"].items():
            if k.endswith("_sha256"):
                c.check(v == sha(image_audit.LAB/(name+"-"+k[:-7]+".json")), "ledger receipt "+k)
        if name == "neo-relay-images-v14-20261215":
            expected = row["metrics_after"]
            c.check(np.array_equal(diagnostic(),np.array(
                [expected[k] for k in ("clean","damaged","fixed_binding")]).T),"V14 table")
            continue
        work = row["compute_accounting"]
        roles = [read(image_audit.LAB / f"{name}-{suffix}.json") for suffix in ("sender","receiver")]
        a,b = roles
        q = sum(w["observations"] for role in roles for w in role.get("workers",[]))
        m = sum(b.get("observations",[]))
        c.check(work["qwen"]==q and work["minilm"]==m and work["forward_observations"]==q+m
                and work["guest_programs"]==len(a["boots"]) and
                row["active_residency"]["peak_cgroup_bytes"] == max(a["peak"],b["peak"]), "ledger cost")


def second_panel(source):
    stored = cross_audit.read(cross_audit.artifact("opening"))
    key = bytes.fromhex(stored["seed"])
    c.check(c.digest(cross_audit.DOMAIN+key) == crossfit.COMMIT, "second opening")
    split = cross_audit.design(source,key)
    result = cross_audit.score(split,key)
    c.check(near(result,stored["result"]), "second panel grades")
    return result["intervention"]



def steps(revisions):
    for earlier,later in zip(revisions,revisions[1:]):
        subprocess.run(["git","-C",str(ROOT),"merge-base","--is-ancestor",earlier,later],check=True)


def frozen_sources(revision,names):
    for name in names:
        src = SOURCE/(name+".py")
        original = subprocess.check_output(["git","-C",str(ROOT),"show",
                                           revision+":"+src.relative_to(ROOT).as_posix()])
        c.check(original==src.read_bytes(),"scorer drift "+name)


def verify_development(path):
    steps(["f6e509c","a8418c4","c06bfd4","bd9f3a3","96d4b10","b55cfb9","d5f8589","14cf3db",
           "cbf7089","e776088","6df0170","30939a6"])
    frozen_sources("c06bfd4",["within_digit"])
    frozen_sources("96d4b10",["linear_control"])
    frozen_sources("e776088",["all_contrasts"])
    history(crossfit.STUDY,"14cf3db","cbf7089",["crossfit","cross_audit"],["sender","receiver","seal"])
    summary = first_pair(path)
    summary["recovery"] = second_panel(path)
    exploratory = read(image_audit.LAB/"neo-relay-all-contrasts-20261215.json")
    c.check(near(all_contrasts.run(path),exploratory), "all contrasts")
    summary["exhaustive_development"] = [d["arms"][d["method"]]["skill"] for d in
                                          (exploratory["initial"],exploratory["followup"])]
    summary["first_midpoints"] = (capture(isolate.STUDY,64,36)+capture(c.STUDY,128,8)
                                  +capture(crossfit.STUDY,128,16))
    ledger({isolate.STUDY:summary["bearing"],c.STUDY:summary["images"],crossfit.STUDY:summary["recovery"],
            "neo-relay-images-v14-20261215":True})
    return summary


def half_step_rationale(source):
    key = bytes.fromhex(read(cross_audit.artifact("opening"))["seed"])
    data = cross_audit.design(source,key)
    x,y,_ = data
    n,l,m = c.SPLIT
    seal,table = cross_audit.recover(data)
    c.check(seal == read(cross_audit.artifact("seal")), "shape source")
    pred = table["recovered_recovered"]["aligned"][:,10:]
    frac = c.targets(x,y)[:,10:]
    avg = frac[n:n+l].mean(0)
    truth = frac[-m:]
    g,r = truth-avg,pred-avg
    def dot(a,b):
        return ((a-a.mean(1,keepdims=True))*(b-b.mean(1,keepdims=True))).sum()
    a,b = dot(g,r)/dot(g,g),dot(r,r)/dot(g,g)
    # Euclidean projection onto nonnegative fractions summing to one.
    u = np.sort(pred,axis=1)[:,::-1]
    threshold = np.max((u.cumsum(1)-1)/np.arange(1,17),axis=1,keepdims=True)
    projected = np.maximum(pred-threshold,0.)
    c.check(np.allclose(projected.sum(1),1.), "simplex")
    def skill(z):
        return 1-all_contrasts.mse(truth-z).sum()/all_contrasts.mse(g).sum()
    c.check(abs(skill(pred)-(2*a-b)) < 1e-12 and
            abs(skill((pred+avg)/2)-(a-.25*b)) < 1e-12,"gain polynomial")
    return dict(negative_rows=int((pred<0).any(1).sum()),A=float(a),B=float(b),
                simplex=float(skill(projected)),half=float(skill((pred+avg)/2)))


def check_seal_timeline(study, revision, documents):
    key = read(image_audit.LAB/f"{study}-opening.json")["seed"].encode()
    for name in documents:
        archived = subprocess.check_output(["git","-C",str(ROOT),"show",revision+":"+name])
        c.check(key not in archived, "opening in a sealed record")
    order = subprocess.check_output(["git","-C",str(ROOT),"log","--format=%H","--diff-filter=A",
                                     "--","lab/"+study+"-opening.json"],text=True).splitlines()
    if order:
        c.check(len(order)==1,"opening replaced")
        steps([revision,order[0]])


def check_openings():
    for study,rev in ((isolate.STUDY,"bd9f3a3"),(c.STUDY,"b55cfb9"),(crossfit.STUDY,"cbf7089")):
        check_seal_timeline(study,rev,["lab/RELAY.md"]+[
            "lab/"+study+"-"+r+".json" for r in ("sender","receiver","seal")])



def protocols():
    revisions = ["f6e509c","a8418c4","c06bfd4","96d4b10","14cf3db","6df0170"]
    report = (image_audit.LAB/"RELAY.md").read_bytes()
    last = b""
    for rev in revisions:
        document = subprocess.check_output(["git","-C",str(ROOT),"show",rev+":lab/RELAY.md"])
        c.check(document.startswith(last) and document in report,"altered design "+rev)
        last = document
    for name,revision in ((isolate.COMMITMENT,"f6e509c"),(c.COMMIT,"a8418c4"),
                          (crossfit.COMMIT,"14cf3db"),(confirm.COMMIT,"6df0170")):
        c.check(name.encode() in subprocess.check_output(
            ["git","-C",str(ROOT),"show",revision+":lab/RELAY.md"]),"missing seed commitment")
    manifest = image_audit.artifact("v14-sources")
    c.check(sha(manifest)=="20c6e565b1be501b1230c1eb53153c42f7cb29bdd6fc21d4dc68caef06a8aa4b",
            "V14 source record")
    build = read(manifest)
    c.check(build["guest"]==codebook.GUEST and
            all(sha(ROOT/k)==v for k,v in build["local"].items()),"local build inputs")
    for rev,digest in (("c06bfd4","9460661f832ff04d6f6b3d7c4b14f3cd1d1b68ae022a2a68afa3968847c41562"),
                       ("e776088","90ffc8ae8df1cd29fc2b8348da16ce44537608281537fe9dffd8916357a1282a")):
        original = subprocess.check_output(["git","-C",str(ROOT),"show",rev+":"+
                                           (SOURCE/"packet_check.py").relative_to(ROOT).as_posix()])
        c.check(c.digest(original)==digest,"historical checker")


def confirmation(path, seal_rev):
    steps(["30939a6",seal_rev])
    frozen_sources("30939a6",["confirm_audit","packet_check"])
    history(confirm.STUDY,"6df0170",seal_rev,["confirm"],["sender","receiver","seal"])
    check_seal_timeline(confirm.STUDY,seal_rev,["lab/RELAY.md"]+[
        "lab/"+confirm.STUDY+"-"+r+".json" for r in ("sender","receiver","seal")])
    opened = read(confirm_audit.artifact("opening"))
    key = bytes.fromhex(opened["seed"])
    c.check(c.digest(confirm_audit.DOMAIN+key)==confirm.COMMIT,"last opening")
    data = confirm_audit.design(path,key)
    result = confirm_audit.grade(data,key)
    c.check(near(result,opened["result"]), "confirmation grades")
    ledger({confirm.STUDY:result["passed"]})
    return result["criteria"]



def resources():
    total = dict(qwen=0,minilm=0,loads=0,guest=0,peak=0,minimum=1<<50)
    for name in (isolate.STUDY,c.STUDY,crossfit.STUDY,confirm.STUDY):
        for role in ("sender","receiver"):
            record = read(image_audit.LAB/(name+"-"+role+".json"))
            total["qwen"] += sum(w["observations"] for w in record.get("workers",[]))
            total["loads"] += len(record.get("workers",[]))
            total["minilm"] += sum(record.get("observations",[]))
            total["guest"] += len(record.get("boots",[]))
            total["peak"] = max(total["peak"],record["peak"])
            total["minimum"] = min(total["minimum"],record["minimum_available"])
            c.check(record["swap"]==record["oom"]==0,"resource incident")
    c.check((total["qwen"],total["minilm"],total["guest"],total["loads"])==(6853,16484,1162,13),
            "observation accounting")
    return total


def main(source,seal_rev):
    protocols()
    check_openings()
    summary = verify_development(source)
    summary["half_step_rationale"] = half_step_rationale(source)
    summary["confirmation"] = confirmation(source,seal_rev)
    summary["passed"] = all(summary["confirmation"].values())
    final_count = capture(confirm.STUDY,261,16)
    summary["first_midpoints"] += final_count
    summary["cost"] = resources()
    c.check(summary["first_midpoints"]==summary["cost"]["guest"],"all loans")
    return summary


if __name__=="__main__":
    if len(sys.argv)!=2:
        raise SystemExit("usage: verify_relay.py DIGITS.CSV.GZ")
    print(json.dumps(main(sys.argv[1],"8bcac81"),sort_keys=True,indent=2,allow_nan=False))
