"""Require the original rejection and verify all post-opening evidence separately."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import bounds
import diagnostic
import evaluate
from evaluate import ev,check,d


def replay(exe=None):
    record=ev.read(d.file("rejection.json"))
    check(record["id"]==d.NAME and record["seal"]==ev.read(d.file("opening.json"))["seal"]
          and record["verdict"]=="reject" and not d.file("results.json").exists(),"judgment")
    try:
        evaluate.replay(exe)
    except ValueError as exc:
        check(str(exc)==record["error"]=="same pre-intervention replies","unexpected failure")
    else:
        raise ValueError("preregistered failure disappeared")
    print("Original rejection reproduced.",record["error"])
    for tag,observed in (("diagnostic",diagnostic.analyze(exe)),("bounds",bounds.audit())):
        path=d.file(tag+".json")
        check(ev.sha(path.read_bytes())==record[tag] and observed==ev.read(path),"changed "+tag)
    print("Diagnostics and finite-state replay verified. No change to verdict.")


if __name__=="__main__":
    replay(sys.argv[1] if len(sys.argv)>1 else None)
