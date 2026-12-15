"""Offline verification and one-time opening. No model, remote login or downloads."""
import json
from pathlib import Path
import subprocess
import sys

import numpy as np

import bridge
import capture as c
import custody as keying
import statistics_j as stats
from replay_guard import frozen_bytes

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[4]
LAB = ROOT/"lab"
SELECTION = "4086385bc0a8c4b5c074b7b08192483d92c2835a3fe90cdde1056fd2e43220f7"
REGISTER = "a8231e57ffa0202973db17517559ac076bbe6026"
CHOICE = "6929916d0c5c970835d440a1922f50326442c999"
CAL = "0471bf596342388f99883d9178b193427e1063ff8dbecea9a61a3850ef2bfae6"
ROLES = ("cal","select","sender","packet","receiver","native")


def file(role):
    return LAB/(c.ID+"-"+role+".json")


def git(*args):
    return subprocess.check_output(["git",*args],cwd=ROOT)


def revision(ref):
    return git("rev-parse","--verify",ref+"^{commit}").decode().strip()


def history(stages):
    prev = None
    for ref,names,roles,absent in stages:
        c.need(revision(ref)==ref,"full revision")
        if prev:
            c.need(prev!=ref and not git("merge-base","--is-ancestor",prev,ref),"ordering")
        paths = [HERE/x for x in names]+[file(r) for r in roles]
        for path in paths:
            c.need(git("show",ref+":"+path.relative_to(ROOT).as_posix())==frozen_bytes(path),
                   "historic drift "+str(path.name))
        for role in absent:
            c.need(not git("ls-tree",ref,"--",str(file(role).relative_to(ROOT))),"premature "+role)
        prev = ref


def check_seals(frozen,pred,shadow):
    history([
        (REGISTER,["capture.py","build_taps.py","build.json","protocol.py","frames.py",
                   "neural.py","custody.py"],["cal"],["select","sender","opening"]),
        (CHOICE,["sender.py","packet.py"],["select"],["sender","receiver","opening"]),
        (frozen,["bridge.py","receiver.py","statistics_j.py","audit.py"],[],["receiver","native","opening"]),
        (pred,[],["sender","packet","receiver"],["native","opening"]),
        (shadow,[],["native"],["opening"])])
    reg = git("show",REGISTER+":"+(HERE/"STUDY.md").relative_to(ROOT).as_posix())
    c.need(keying.COMMIT.encode() in reg and (HERE/"STUDY.md").read_bytes().startswith(reg),"protocol")


def read(role):
    data = json.loads(file(role).read_bytes())
    if role!="packet":
        c.need(data["id"]==c.ID and data["role"]==role and data["oom"]==data["swap"]==0
               and data["minimum_available"]>6*(1<<30) and data["peak"]>0
               and 0<data["seconds"]<2100,"stage "+role)
    return data


def digest(role):
    return c.sha(file(role).read_bytes())


def code(name):
    return c.sha((HERE/(name+".py")).read_bytes())


def verify_capture(cal,sel,s,packet):
    c.need(digest("cal")==sel["cal"]==CAL and digest("select")==s["selection"]==SELECTION,"source")
    c.need(cal["controller"]==code("capture") and sel["controller"]==code("protocol") and
           s["controller"]==code("sender"),"execution")
    c.need(cal["calibration"]==c.digest(c.training()) and cal["worker"]==c.STRICT
           and s["worker"]==c.TAP and s["archive"]==cal["archive"] and s["guest"]==cal["guest"]
           and cal["capture"]["probes"]==s["capture"]["probes"],"conformance")
    for r,n in ((cal,576),(s,128)):
        p = r["capture"]
        c.need(p["rows"]==n+8 and p["final"]==c.REF and p["taps"]==c.TAP and
               p["reads"]==23464 and p["sent"]==1537627008,"probe")
    grid = sel["grid"]
    c.need([(r["donor"],r["receiver"]) for r in grid]==[(a,b) for a in c.LAYERS for b in [1,2,4]]
           and max(grid,key=lambda r:r["hits"])==sel["selected"]
           and min(grid,key=lambda r:r["error"])==sel["geometric"],"grid")
    c.need(packet["study"]==c.ID and packet["source"]==digest("sender")
           and packet["checker"]==code("packet") and packet["programs"]==packet["midpoints"]==1152
           and packet["paired_disabled"]==packet["distinct_inputs"]==128
           and packet["live_products"]==33554432,"packet replay")
    c.need(s["parity_max"]<1e-9 and len(set(s["banks"]))==8 and len(s["boots"])==1152,"coverage")
    c.need(len(set(row["trace"] for row in s["boots"]))>1,"route diversity")
    for j,row in enumerate(s["boots"]):
        d,i = divmod(j,128)
        on = np.asarray(s["off"][i] if d==8 else s["on"][i][d*32:d*32+32],"<f8")
        c.need(row["scores"]==len(on)==32 and row["disabled"]==(d==8)
               and (row["mid"]==row["tape"])==(d==8) and c.digest(on)==row["profile"]
               and row["consumer"]==(43 if np.argmax(on[-4:])<2 else 45),"guest record")


def verify_reference(r,n):
    c.need(r["prediction"] is r["subjects"] is None and n["prediction"]==digest("receiver")
           and r["selection"]==n["selection"]==SELECTION and r["controller"]==n["controller"]==code("receiver")
           and r["query"]==n["query"] and r["wire"]==n["wire"],"reference order")
    c.need(r["common"]==n["common"]==r["identical_J"]["B"]==r["identical_J"]["C"]
           and max(r["gauge_error"],n["gauge_error"])<1e-10,"shared message")
    c.need(r["models"]==n["models"] and r["models"]["C"]==c.MULTI and
           r["models"]["B"]=="53aa51172d142c89d9012cce15ae4d6cc0ca6895895114379cacb4fab128d9db","models")
    for k in "BC":
        c.need(r["checks"][k]=={"own_swap_equal":True,"cut_edge_equal":True},"causal")
        for name in (["J","direct","profile","scalar"]+([] if k=="B" else ["chain","bridge"])):
            a = n["retrieval"][k][name]
            ranks = np.asarray(a["ranks"])
            c.need(ranks.shape==(128,) and ranks.min()>=1 and ranks.max()<=128 and
                   a["top1"]==(ranks==1).sum() and a["top5"]==(ranks<=5).sum(),"retrieval")
    c.need(not np.any(r["arms"]["B"]["disabled"]),"disabled")
    for k in ("unordered","unpaired"):
        u = r["unsupervised"][k]
        c.need(u["accepted"]==(u["order_error"]<=1e-7 and u["max_residual"]<=.01),"transport")


def analyze(key):
    cal,sel,s,packet,r,n = map(read,ROLES)
    verify_capture(cal,sel,s,packet)
    verify_reference(r,n)
    x,d,q,order = keying.generate(key)
    goals,query,native = keying.inputs(key)
    c.need(c.sha(goals)==s["goals"] and c.sha(query)==r["query"] and c.sha(native)==n["subjects"]
           and c.sha(keying.message(key,s))==r["wire"],"custody")
    g = x[order]
    truth = np.sign(np.take_along_axis(g,q,1))
    margins = {}
    for rec in [r,n]:
        for k,arms in rec["arms"].items():
            for arm,v in arms.items():
                c.need(k+"_"+arm not in margins,"duplicate arm")
                margins[k+"_"+arm] = v
    for k,v in r["ridge"].items():
        margins["ridge_"+k] = v
    # A fixed linear projection into the 16-dimensional camera span, then ridge.
    # The span is known from the camera and public training observations alone.
    train = c.training()[:512]
    for role in "ABC":
        basis,_ = np.linalg.qr(c.sensor(np.eye(16),role).astype(float).T)
        u,v = (c.sensor(z,role) @ basis for z in (train,g))
        pred = bridge.ridge(u,train,v)
        margins["raw_"+role] = np.take_along_axis(pred,q,1)
    result = stats.results(truth,margins,n["retrieval"],r["unsupervised"])
    result["exploratory_subject_null"] = stats.identity_test(g,q,margins)
    result["routing_slices"] = stats.routing_slices(g,q,margins)
    result["by_axis_count"] = np.bincount(q.ravel(),minlength=8).tolist()
    result["by_axis_correct"] = {name:np.bincount(q.ravel(),weights=stats.credit(
        np.asarray(margins[name]),truth).ravel(),minlength=8).tolist() for name in
        ("B_paired32","B_J","C_J","B_native","B_self32","B_paired32_cross","ridge_A")}
    return result


def main(argv):
    if argv:
        store,frozen,pred,shadow = argv
        check_seals(frozen,pred,shadow)
        key = (Path(store)/"key").read_bytes()
        head = dict(key=key.hex(),frozen=frozen,pred=pred,shadow=shadow)
    else:
        head = json.loads(file("opening").read_bytes())
        head = {k:head[k] for k in ("key","frozen","pred","shadow")}
        check_seals(head["frozen"],head["pred"],head["shadow"])
        key = bytes.fromhex(head["key"])
    result = analyze(key)
    raw = keying.pack(dict(id=c.ID,records={k:digest(k) for k in ROLES},**head))
    report = keying.pack(result)
    if argv:
        for name,buf in [("opening",raw),("report",report)]:
            with file(name).open("xb") as out:
                out.write(buf)
    c.need(file("opening").read_bytes()==raw and file("report").read_bytes()==report,"result bytes")
    print("verified",c.ID,c.sha(report),result["gates"])


if __name__=="__main__":
    main(sys.argv[1:])
