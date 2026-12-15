"""Check sealed CatCAS records offline, without a model, VM or service."""
import argparse
import json
import math
import struct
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

QKV_SOURCE="75daa79e7894ef2259ab05682ad9d1b98ff80ef2"
QKV_DRIVER="64ff6816758cc1f44e5a03fa69c419f1c2ced5a37db261e0ac8df052ab432e52"
QKV_PROOF="1a1eb6ad0ca5842dc33909070ef4c50dfef52bd8c2f2686c2284229f48f0c5b8"


def projection(arm,ids,guest,disabled=False):
    rows=arm["records"]
    need(len(rows)==(1 if disabled else c.STEPS) and not arm.get("early_stop"),"termination")
    zero=bytes(32)
    if guest:
        owner=hash32(arm["owner"])
    prior=c.MASK
    for i,row in enumerate(rows):
        n=1 if i else len(ids)
        need((row["step"],row["prior"],row["pos"])==(i,prior,len(ids)+i-1)
             and (row["cut"]>0)==guest,"graph position")
        q=row["projection"]
        need(q["cols"]==n,"projection batch")
        for k in ("x","bf16","output"):
            hash32(q[k])
        hash32(row["hidden"])
        hash32(row["bf16"])
        if guest:
            raw=bytes.fromhex(q["receipt"])
            need(len(raw)==160 and raw[:32]!=zero and raw[32:64]!=owner and raw[64:96]==owner
                 and raw[96:128].hex()==q["output"] and raw[128:]==digest(raw[:128])
                 and (raw[32:64]==zero)==disabled and
                 (raw[96:128]==digest(bytes(n*s.QROWS*4)))==disabled,"projection receipt")
        if disabled:
            need("token" not in row,"ablation scope")
            continue
        t=row["token"]
        need(type(t) is int and 0<=t<c.V and (not row["eog"] or i+1==c.STEPS)
             and math.isfinite(row["first"]) and math.isfinite(row["second"])
             and row["first"]>=row["second"],"winner")
        if guest:
            raw=bytes.fromhex(row["receipt"])
            # Full requests contained ephemeral operands. Their hashes and
            # seals survive, not the arrays needed to replay the arithmetic.
            need(len(raw)==216 and raw[24:56]!=zero and raw[56:88]!=digest(bytes(c.V*4))
                 and raw[152:184]==owner and raw[184:]==digest(raw[:184])
                 and len({owner,raw[88:120],raw[120:152]})==3
                 and struct.unpack("<3I2fI",raw[:24])==(i,prior,t,row["first"],row["second"],3),
                 "head receipt")
        else:
            hash32(row["scores"])
        prior=t


def neural(d,lex,rebuild=None):
    common(d,s.PROJECTION,QKV_SOURCE,QKV_DRIVER,s.LEX_PROOF,rebuild)
    a,b,off=[d["result"][k] for k in ("guest","native","ablate")]
    ids=a["ids"]
    need(0<len(ids)<=224 and all(type(t) is int and 0<=t<c.V for t in ids)
         and b["ids"]==off["ids"]==ids,"prompt ids")
    oracle=lex["result"]["lexical"]
    expected=next(row for (parse,raw,_),row in zip(s.cases(),oracle["records"],strict=True)
                  if parse and raw==s.PROMPT)
    for arm,op in ((a,2),(off,4)):
        parent=loan(arm,s.PROJECTION)
        _,request=s.lex_frame(parent,op,1,[bytes([b]) for b in s.PROMPT])
        need(all(arm[k]==oracle[k] for k in ("address","owner","pieces","head"))
             and arm["lex"]["request"]==request.hex() and arm["lex"]["n"]==len(ids)
             and arm["lex"]["on"]==digest(u32(*ids)).hex()
             and all(arm["lex"][k]==expected[k] for k in ("on","off","n","m","changed","restored")),
             "tokenizer handoff")
    need(hash32(a["weights"])==hash32(off["weights"]),"weights")
    projection(a,ids,True)
    projection(b,ids,False)
    projection(off,ids,True,True)
    first,control=a["records"][0],off["records"][0]
    need(a["disabled"]==(bytes(4)+digest(bytes(c.V*4))).hex() and first["token"]!=0,"head-off")
    need(all(first["projection"][k]==control["projection"][k] for k in ("x","bf16","cols"))
         and first["hidden"]!=control["hidden"] and first["bf16"]!=control["bf16"],
         "downstream ablation")
    pairs=list(zip(a["records"],b["records"],strict=True))
    def equal(*fields):
        return sum(all(x[k]==y[k] for k in fields) for x,y in pairs)
    inputs=sum(all(x["projection"][k]==y["projection"][k] for k in ("cols","x","bf16"))
               for x,y in pairs)
    qkv=sum(x["projection"]["cols"] for x,y in pairs
            if x["projection"]["output"]==y["projection"]["output"])
    scores=sum(bytes.fromhex(x["receipt"])[56:88].hex()==y["scores"] and
               x["first"]==y["first"] and x["second"]==y["second"] for x,y in pairs)
    def decoded(arm):
        return b"".join(bytes.fromhex(row["piece"]) for row in arm["records"])
    values=dict(text=decoded(a).decode(errors="replace"),reference=decoded(b).decode(errors="replace"),
                prompt_tokens=len(ids),steps=len(pairs),projection_columns=len(ids)+len(pairs)-1,
                projection_inputs_equal=inputs,projection_columns_equal=qkv,
                projection_elements_equal=qkv*s.QROWS,hidden_equal=equal("hidden","bf16"),
                ids_equal=equal("token"),feedback_equal=equal("prior","token","piece","eog"),
                output_vectors_equal=scores,scores_checked=len(pairs)*c.V,bytes=len(decoded(a)),
                minimum_margin=min(x["first"]-x["second"] for x,_ in pairs),
                guest_seconds=a["elapsed"],native_seconds=b["elapsed"],
                ablation_seconds=off["elapsed"],returned_per_guest=a["returned"],
                ablated_hidden_changed=True)
    values["passed"]=(inputs==scores==values["hidden_equal"]==values["feedback_equal"]==c.STEPS
                      and qkv==values["projection_columns"])
    return values


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--rebuild",type=Path)
    out=cli.parse_args().rebuild
    need(c.sha(s.__file__)==QKV_DRIVER and c.sha(c.__file__)==s.PINS["previous"],"driver")
    lex=load("lexicon",s.LEX_PROOF)
    print(lexical(lex,out))
    report=neural(load("qkv32",QKV_PROOF),lex,out)
    print(json.dumps(report,indent=2,ensure_ascii=False))
    if not report["passed"]:
        raise SystemExit(1)
