"""Offline consistency and chronology checks for the guarded 15 December series.

Uses the Neo3000 Git history, public predictions, and local source only.
It checks the recorded failure as carefully as the later positive result.
"""
import json

import numpy as np

import chain_audit as chain
import coordinates
import neural_chain
import outcome_audit
import panels as p
import pulse
import pulse_audit
import rebuild_pulse as reconstruction
import runtime as rt
import score_study as scoring
import verify


CALIBRATION = "e2e7e9723cc46d589171ab6004fc237dc0e16262"
POSITIONS = "cd96c13095c5b22e44265b7ca5cfcba707740565"
EMISSIONS = "f1ed6c7c1813dd8b4a8038ecac26cc0d3f69836d"
PROTOCOL = "f2ea1aab24612311611728c6eafd08ea17b922ce"
REGISTERED = "775038d0ff9054257a0b54b83cb7391b20f2918a"


def raw(name):
    return (p.LAB/(name+".json")).read_bytes()


def event(name):
    return json.loads(raw(name))


def chronology():
    # Check the contents at the actual checkpoints, including absence of
    # later artifacts. This cannot attest to off-repository actions.
    opening = event(p.ID+"-opening")
    roles = ["calibration","positions","shift-sender","replica-sender",
             "shift-receiver","replica-receiver"]
    prev = REGISTERED
    for rev,number in [(PROTOCOL,0),(CALIBRATION,1),(POSITIONS,2),(EMISSIONS,4),
                       (opening["commit"],6)]:
        scoring.git("merge-base","--is-ancestor",prev,rev)
        present=set(scoring.git("ls-tree","-r","--name-only",rev,"--","lab").decode().splitlines())
        for i,role in enumerate(roles+["opening","report"]):
            file=p.record(role)
            rt.need(("lab/"+file.name in present)==(i<number),"order "+role)
            if i<number:
                scoring.committed(file,rev)
        prev=rev
    for file in ("study.py","mpnet.py"):
        scoring.committed(scoring.HERE/file,REGISTERED)
    for file in ("panels.py","position_sender.py","score_study.py","j_witness.py"):
        scoring.committed(scoring.HERE/file,PROTOCOL)


def six():
    early = event("neo-guarded-chain-20261215")
    rt.need(early["outcome"]=="rejected" and early["packet"]==chain.witness.FIRST
            and early["resources"]["boots"]==4, "range failure")
    source=raw(neural_chain.ID)
    old=raw(neural_chain.ID+"-predictions")
    negative=chain.audit(json.loads(source),old)
    expected={"0/guarded/exact","0/live/exact","0/reseed/exact","1/live/exact","1/reseed/exact"}
    rt.need(not negative["passed"] and negative["predicates"]==46 and
            set(negative["failures"])==expected, "original outcome")
    positive=chain.coordinate_audit(event(coordinates.ID),raw(coordinates.ID+"-predictions"),
                                    source,old,event(neural_chain.ID+"-replay"))
    rt.need(positive["passed"] and positive["predicates"]==46 and
            positive["independent_replay"],"revised comparison")
    return dict(original_failures=negative["failures"],revised_passes=positive["predicates"])


def reconstruct(receipt):
    s=event(pulse.ID+"-predictions")
    rt.need(receipt["id"]==pulse.ID+"-witness" and
            receipt["controller"]==chain.hash_file(reconstruction.__file__) and
            receipt["source"]==reconstruction.TRIAL==rt.sha(raw(pulse.ID)) and
            receipt["predictions"]==reconstruction.SEAL==rt.sha(raw(pulse.ID+"-predictions"))
            and receipt["runtime"]==chain.hash_file(rt.__file__)
            and receipt["pipeline"]==neural_chain.PIPE==reconstruction.PIPE
            and receipt["guest"]==reconstruction.IMAGE==s["image"] and
            receipt["archive"]["archive"]==s["archive"],"receipt provenance")
    resources=receipt["resources"]
    rt.need(resources["boots"]==resources["swap"]==resources["oom"]==0
            and resources["peak"]<resources["high_bytes"]==rt.HIGH
            and resources["max_bytes"]==rt.LIMIT and resources["minimum_available"]>6<<30,
            "receipt resources")
    expected={(panel["seed"],name):(arm["packet"],arm["receipt"])
              for panel in s["panels"] for name,arm in panel["arms"].items()}
    seen={}
    for row in receipt["verified"]:
        key=(row["seed"],row["arm"])
        rt.need(key not in seen and row["mismatches"]==[],"duplicate or incorrect receipt")
        seen[key]=(row["packet"],row["receipt"])
    rt.need(len(expected)==8 and seen==expected and receipt["exact"] is True,"reconstruction")
    return len(seen)


def ledger(decisions):
    found=set()
    for line in (p.LAB/"results.jsonl").read_bytes().splitlines():
        if not line.strip():
            continue
        row=json.loads(line)
        name=row.get("id")
        if name not in decisions:
            continue
        rt.need(name not in found and row["verdict"]==decisions[name] and
                row["unbounded_bridge"]["claimed"] is False,"ledger "+name)
        found.add(name)
        stem=name+"-report" if name==p.ID else name
        rt.need(row["artifact"]=="lab/"+stem+".json" and
                row["artifact_sha256"]==rt.sha(raw(stem)),"ledger digest "+name)
    rt.need(found==set(decisions),"ledger coverage")
    return len(found)


def decision_changes():
    """Describe paired changes after opening. Does not alter a primary test."""
    out={}
    for name,x,q,receiver in scoring.read_seals():
        truth=outcome_audit.signs(x,q)
        out[name]={}
        for key in "BCD":
            arms=receiver["scores"][key]
            dense,live=(np.asarray(arms[k]) for k in ("dense","live"))
            flips=np.sign(dense)!=np.sign(live)
            rt.need(np.count_nonzero(flips)==receiver["details"][key]["sign_differences"],
                    "sign count")
            out[name][key]=dict(flips_by_query=flips.sum(0).tolist(),
                from_correct=int(np.sum(flips & (np.sign(dense)==truth))),
                to_correct=int(np.sum(flips & (np.sign(live)==truth))),
                largest_flipped_margin=float(np.max(abs(dense[flips]),initial=0)),
                max_score_delta=float(np.max(abs(live-dense))))
    return out


def main():
    verify.verify()
    comparison=six()
    pulse_result=pulse_audit.read()
    rebuilt=reconstruct(event(pulse.ID+"-witness"))
    chronology()
    recalculation=outcome_audit.run()
    study=event(p.ID+"-report")
    complete=study["transport"]["verified"]
    decisions={"neo-guarded-"+k+"-20261215":"accept" for k in ("port","beta","coordinates")}
    decisions.update({"neo-guarded-chain-20261215":"reject",neural_chain.ID:"reject",
        neural_chain.ID+"-replay":"accept",pulse.ID:"accept" if pulse_result["passed"] else "reject",
        pulse.ID+"-witness":"accept",p.ID+"-calibration":"accept",p.ID+"-positions":"accept",
        p.ID:"accept" if study["transfer"] and study["precision"] and complete else "reject"})
    n=ledger(decisions)
    print(json.dumps(dict(records=n,chain=comparison,pulse=pulse_result,rebuilt=rebuilt,statistics=recalculation,
                          transfer=study["transfer"],precision=study["precision"],changes=decision_changes(),
                          transport=study["transport"]),sort_keys=True,indent=2))


if __name__=="__main__":
    main()
