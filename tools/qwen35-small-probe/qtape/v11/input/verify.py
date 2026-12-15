"""Check sealed CatCAS records offline, without a model, VM or service."""
import argparse
import json
import math
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parent/"decode")]
import cycle as c
import study as s
from study import need,digest,u32

LAB=HERE.parents[4]/"lab"
LEX_SOURCE="702dc454f6b325b04856ede3b44d47efda4256f4"
LEX_DRIVER="40582727dedc3e22f261635347c7f392446cf415973fda17d0cfcfc33ebaa893"


def load(name,pin):
    blob=(LAB/f"qwen35-08b-v11-{name}.json").read_bytes()
    need(digest(blob).hex()==pin,"sealed "+name)
    return json.loads(blob)


def hash32(h):
    raw=bytes.fromhex(h)
    need(len(raw)==32 and any(raw),"empty digest")
    return raw


def common(d,identity,commit,driver,previous,rebuild):
    need(d["id"]==identity and d["model"]==c.GGUF and d["prompt"]==s.PROMPT.decode()
         and d["predecessor"]==previous and d["returncode"]==0 and "failure" not in d["result"]
         and d["qemu"]=="d3c1a558ad220e77a4412048c8d96b44f8c2b41c7ad2a4ecfe522a4b122fe067",
         "identity")
    files=d["manifest"]["files"]
    pins=dict(s.PINS,driver=driver)
    need(d["manifest"]["commit"]==commit and files.keys()==pins.keys(),"manifest")
    for k,h in pins.items():
        name,observed=files[k]
        need(observed==h and Path(name).parent==Path("bin") and name.endswith("-"+h[:14]),k)
    if rebuild:
        for k in ("control","joint","rows","fault"):
            need(c.sha(rebuild/"kernel"/(k+".elf"))==pins[k],k)
        need(c.sha(rebuild/"cpu/worker")==pins["worker"],"CPU rebuild")
    g=d["guard"]
    need(g["initial_available_bytes"]>12<<30 and g["min_available_bytes"]>2<<30
         and g["swap_peak_bytes"]==g["events"]["oom"]==g["events"]["oom_kill"]==0,
         "pressure")
    pre=d["controls"]
    prior=load("greedy32",s.HEAD_PROOF)
    need(pre["relay"]==["square","stale","short","nan","shape"] and
         all(pre[k]==prior["controls"][k] for k in ("registry","guest")),"fixtures")


def loan(d,identity):
    addr=d["address"]
    head=hash32(d["head"])
    need(addr<=c.TAPE and addr+c.V*2048>=c.TAPE+16384 and d["returned"]==16384
         and head.hex()==load("greedy32",s.HEAD_PROOF)["result"]["guest"]["head"],"head")
    root=digest(c.packet(head,c.V,digest(identity.encode())))
    need(root==hash32(d["root"]),"head root")
    hash32(d["owner"])
    hash32(d["pieces"])
    return root


def lexical(d,rebuild=None):
    common(d,s.LEX,LEX_SOURCE,LEX_DRIVER,s.HEAD_PROOF,rebuild)
    arm=d["result"]["lexical"]
    parent=loan(arm,s.LEX)
    need(arm["pieces"]==arm["reference_pieces"],"piece digest")
    cases=list(s.cases())
    rows=arm["records"]
    need(len(cases)==len(rows)==117,"lexical cases")
    changed=0
    for (parse,raw,chunks),row in zip(cases,rows,strict=True):
        need(raw==b"".join(chunks),"chunk coverage")
        _,parent=s.lex_frame(parent,1,parse,chunks)
        merged=row["n"]<row["m"]
        need(row["request"]==parent.hex() and row["on"]==row["native"] and "mismatch" not in row
             and row["roundtrip"]==digest(raw).hex() and 0<=row["n"]<=row["m"]<=len(raw)
             and row["restored"]==arm["owner"]!=row["changed"]
             and (row["on"]!=row["off"])==merged==(row["changed"]!=bytes(32).hex()),
             "lexical parity or ablation")
        if parse and raw==s.PROMPT:
            need(merged,"prompt ablation")
        changed+=merged
    need(0<changed<len(rows),"ablation coverage")
    return dict(cases=len(rows),ids=sum(r["n"] for r in rows),changed=changed,
                disabled_ids=sum(r["m"] for r in rows),pieces=c.V,
                chunks=sum(len(x[2]) for x in cases),returned=arm["returned"])

if __name__=="__main__":
    print(lexical(load("lexicon",s.LEX_PROOF),Path(sys.argv[1]) if len(sys.argv)>1 else None))
