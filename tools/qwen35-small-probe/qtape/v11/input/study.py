"""Two fixed input-path studies for the private CatCAS V11 app."""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import re
import runpy
import struct
import subprocess
import sys
import time
import traceback
from types import SimpleNamespace

LEX = "neo-qwen35-08b-v11-lexicon-2026-12-15"
PROJECTION = "neo-qwen35-08b-v11-qkv32-2026-12-15"
HEAD_PROOF = "5901c8a9f3436ec5719d60c60c8a66be3e2acaf1ba8b28fed982f9bbac221f81"
PROMPT = ("<|im_start|>user\nWrite a 120-word story about a tiny brass robot in a café "
          "who finds a map of the stars. Begin with the story itself.<|im_end|>\n"
          "<|im_start|>assistant\n<think>\n\n</think>\n\n").encode()
QROWS = 6144
PINS = {
    "control": "b1a80f32d0a3c90ef84e3886a57505aa0116e93bbb2007085b7e79144d5813d7",
    "joint": "d97fa8bf400c8324b323cf78f18c2a5826f3adf3726256a34c3fe8938e26cd41",
    "fault": "7c48934f2c63854d95aa3099e4796460d8414e0b57600c92b3a3a7323f871b60",
    "rows": "803c0689fe3b76fc60df1fd178343b9dda47b58120cdb519b22ca8ad70964204",
    "worker": "cf486059efa9e09d79a0a6b8581fa5ada147b8e5831bda57ca61761fae9b85fb",
    "transport": "c55329c213d3546296a64114595ab7f6e93e2e59b020ad3d644c6ac1f84f6d00",
    "service": "587c0a24e7d18eecd18d1196687184e8cd71165e8f189a109914f550c73ce37c",
    "full": "8af85c694ed9d9fa33639b13d63d4d1a8f65f0ad31216e90a6becaf39aa500bf",
    "runner": "442cecf00972cbcda502b1cc6176d605cfbb701ad13a3a86bef9336f91f3c0b8",
    "vectors": "ac730ce6f1c69ab3d407a596f49f796f61d0c6797cdf452bf4819cfa7aae1865",
    "previous": "90da256a5b9f88c549d13104327c6362a41c242c4b3589cb5dd0f9018768620e"
}


def need(ok, why):
    if not ok:
        raise ValueError(why)


def digest(x):
    return hashlib.sha256(x).digest()


def u32(*v):
    return struct.pack("<%dI"%len(v),*v)


def word(blob):
    return struct.unpack("<I",blob)[0]


def checked(arg):
    manifest = json.loads(arg)
    need(set(manifest)=={"commit","files"} and re.fullmatch("[0-9a-f]{40}",manifest["commit"]),
         "source commit")
    need(set(manifest["files"])==PINS.keys()|{"driver"},"inventory")
    paths = {}
    for k,(path,h) in manifest["files"].items():
        p=Path(path)
        need(p.parent==Path("bin") and not p.is_symlink() and path.endswith("-"+h[:14]) and
             digest(p.read_bytes()).hex()==h==PINS.get(k,h),k)
        paths[k]=path
    need(Path(paths["driver"]).samefile(__file__),"driver")
    c=SimpleNamespace(**runpy.run_path(paths["previous"]))
    svc,v,r = [runpy.run_path(paths[k]) for k in ("service","transport","runner")]
    cg,limits=svc["service"]()
    need(os.getpriority(os.PRIO_PROCESS,0)>=10 and svc["headroom"]()>12<<30,"headroom")
    for f,h in v["BIND"].items():
        need(not f.is_symlink() and c.sha(f)==h,"firmware")
    need(c.sha(Path("runs")/(c.ID+".json"))==HEAD_PROOF,"head study")
    return manifest, SimpleNamespace(c=c,v=v,r=r,paths=paths,read=v["read"],send=v["send"],
                                     model=v["MODEL"]),svc,cg,limits


def relay_probe(worker):
    head=struct.pack("<4I",0,2,1024,QROWS)
    for failure in ("ok","stale","short","nan","shape"):
        with subprocess.Popen([worker,"--probe"],stdin=subprocess.PIPE,stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE) as p:
            want=head+struct.pack("<f",1.0)*2048
            need(p.stdout.read(len(want))==want,"probe payload")
            reply=(head if failure!="stale" else bytes(4)+head[:12])
            if failure=="shape":
                reply=struct.pack("<4I",0,225,1024,QROWS)
            if failure=="ok":
                reply+=struct.pack("<f",2.5)*(2*QROWS)
            if failure=="nan":
                reply+=struct.pack("<f",float("nan"))*(2*QROWS)
            raw,err=p.communicate(reply,timeout=15)
            if failure=="ok":
                need(p.returncode==0 and raw==struct.pack("<f",6.25)*(2*QROWS),"downstream square")
            else:
                need(p.returncode==3 and not raw and b"NEO relay:" in err,"relay "+failure)
    return ["square","stale","short","nan","shape"]


def cases():
    samples=[
        "", "  ", "'s 'S x's x're I'm CAN'T they'll he'd 'd'd",
        "e\u0301 a\u0300\u0323 कि हिन्दी 中文 👩🏽‍💻 🏳️‍🌈",
        "0123456789 -12.34 1,000 ١٢٣ ½ ²", "?!...--\n\n,;:!?\r\n",
        " ?! \t\u00a0\u2000\u3000 \n a ", "".join(chr(i) for i in range(128))+"\ufeffÿ\u07ff\uffff",
        "a"*64+"b"+"ab"*32+"é"*32, "é"*2048,
        "<|im_start|><|endoftext|>plain<|im_end|>\n<think></think><tool_call>1</tool_call>",
        "a<|im_st"+"ar|>b<tool_response>☃</tool_response>", "A\x00B\x00\x00C",
        "你好ꙮአማርኛ\u200d❤️\u200d🔥\u0085 1\r  2", "    "+"a"*510+"bc"*41,
        PROMPT.decode(),
    ]
    for parse in (0,1):
        for s in samples:
            raw=s.encode()
            yield parse,raw,[raw[j:j+7] for j in range(0,len(raw),7)]
    probe="e\u0301🔬<|im_start|>中".encode()
    for i in range(1,len(probe)):
        yield 1,probe,[probe[:i],probe[i:]]
    # Deterministic, model-independent mixture. The guest has no test corpus.
    units=["\r","\n"," ","\t","x","e","🇪🇸","<think>","'","re","3","한","日","\u0301","़","🪐","!","\u2007"]
    for i in range(64):
        raw="".join(units[x%len(units)] for x in digest(u32(i))).encode()
        yield i%2,raw,[bytes([b]) for b in raw]


def lex_frame(parent,op,parse,chunks):
    raw=b"".join(chunks)
    need(len(raw)<=4096 and all(chunks) and parse in (0,1) and 1<=op<=4,"chunks")
    raw.decode("utf-8")
    head=u32(op,parse,len(raw))
    h=digest(parent+head+raw)
    return head+b"".join(u32(len(b))+b for b in chunks)+h,h


def open_guest(a,identity,record):
    with a.model.open("rb") as f:
        f.seek(a.c.OFFSET)
        head=a.c.section(f,a.c.V*2048)
    pkt=a.c.packet(head,a.c.V,digest(identity.encode()))
    record.update(head=head.hex(),root=digest(pkt).hex())
    return a.c.start(a.v,a.r,a.paths,pkt,a.model,True)


def ready(a,p,record):
    a.c.message(p,a.read,b"R")
    addr=word(a.read(p,4))
    need(addr<=a.c.TAPE and addr+a.c.V*2048>=a.c.TAPE+16384 and
         a.read(p,32).hex()==record["head"],"head mapping")
    with a.model.open("rb") as f:
        f.seek(a.c.OFFSET+a.c.TAPE-addr)
        tape=f.read(16384)
    need(len(tape)==16384 and a.read(p,32)==digest(tape),"tape")
    a.c.message(p,a.read,b"L")
    record.update(address=addr,owner=digest(tape).hex(),pieces=a.read(p,32).hex())
    print("guest dictionary ready",hex(addr),file=sys.stderr,flush=True)
    return tape


def lex(a,p,parent,op,parse,chunks,tape):
    data,new=lex_frame(parent,op,parse,chunks)
    a.send(p,data)
    a.c.message(p,a.read,b"I")
    n,m=struct.unpack("<II",a.read(p,8))
    changed,back=a.read(p,32),a.read(p,32)
    need(n<=m<=sum(map(len,chunks)) and (changed!=bytes(32))==(n<m)
         and changed!=back and back==digest(tape),"lexer loan")
    ids=a.read(p,n*4)
    raw=a.read(p,m*4)
    need(all(i<a.c.V for i, in struct.iter_unpack("<I",ids+raw)),"ID range")
    row=dict(on=digest(ids).hex(),off=digest(raw).hex(),n=n,m=m,changed=changed.hex(),
             restored=back.hex(),request=new.hex())
    return new,ids,row


def close(a,p,record,tape):
    a.c.message(p,a.read,b"C")
    need(a.read(p,32).hex()==record["head"] and a.read(p,16384)==tape and
         p.wait(timeout=15)==1,"loan return")
    record["returned"]=16384


def lexical(a,result):
    rows=[]
    record=result["lexical"]={"records":rows}
    actual=[]
    with open_guest(a,LEX,record) as p:
        tape=ready(a,p,record)
        parent=bytes.fromhex(record["root"])
        for parse,raw,chunks in cases():
            parent,ids,row=lex(a,p,parent,1,parse,chunks,tape)
            actual.append(ids)
            rows.append(row)
        data,_=lex_frame(parent,3,0,[])
        a.send(p,data)
        close(a,p,record,tape)
    print("independent vocab",len(rows),file=sys.stderr,flush=True)
    with a.v["process"]([a.paths["worker"],str(a.model),"lex"]) as w:
        size=word(a.read(w,4))
        need(4*a.c.V<=size<5_000_000,"piece stream")
        pieces=a.read(w,size)
        record["reference_pieces"]=digest(pieces).hex()
        decoded=[]
        j=0
        for _ in range(a.c.V):
            k=word(pieces[j:j+4])
            decoded.append(pieces[j+4:j+4+k])
            j+=k+4
        need(j==size,"piece table length")
        for (parse,raw,_),ids,row in zip(cases(),actual,rows,strict=True):
            a.send(w,u32(parse,len(raw))+raw)
            n=word(a.read(w,4))
            need(n<=len(raw),"native length")
            ref=a.read(w,n*4)
            back=b"".join(decoded[t] for t, in struct.iter_unpack("<I",ids))
            row.update(native=digest(ref).hex(),roundtrip=digest(back).hex())
            if ids!=ref:
                row["mismatch"]=[ids.hex(),ref.hex()]
        a.send(w,u32(2,0))
        need(w.wait(timeout=15)==0,"oracle")

def main(mode,which,arg):
    need(which=="lex","lexical study only")
    identity=LEX
    manifest,a,svc,cg,limits=checked(arg)
    path=Path("runs")/(identity+".json")
    claim=(identity+" "+manifest["files"]["driver"][1]+" "+manifest["commit"]+"\n").encode()
    if mode=="execute":
        need(path.read_bytes()==claim,"exclusive claim")
        result={}
        try:
            lexical(a,result)
        except Exception:
            result["failure"]=traceback.format_exc()
            print(result["failure"],file=sys.stderr)
        print(json.dumps(result,allow_nan=False),flush=True)
        return
    checks=a.c.fixtures(a.paths,a.v,a.r)
    checks["relay"]=relay_probe(a.paths["worker"])
    print("relay",checks["relay"],flush=True)
    if mode=="preflight":
        return
    need(mode=="live" and not path.is_symlink() and not path.exists(),"consumed")
    need(not a.model.is_symlink() and a.model.stat().st_size==1516744736
         and a.c.sha(a.model)==a.c.GGUF and svc["headroom"]()>12<<30,"model or memory")
    record=dict(id=identity,manifest=manifest,model=a.c.GGUF,prompt=PROMPT.decode(),controls=checks,
                qemu=a.v["BIND"][a.v["QEMU"]],predecessor=HEAD_PROOF)
    svc["durable_write"](path,claim)
    try:
        command=[sys.executable,"-IB",a.paths["driver"],"execute",which,arg]
        record.update(svc["observe"](command,cg,limits))
    except Exception:
        record.update(returncode=-1,failure=traceback.format_exc())
    data=(json.dumps(record,indent=2,allow_nan=False)+"\n").encode()
    print("sealed",svc["publish"](path,data,claim),flush=True)
    need(record["returncode"]==0 and record["result"] and "failure" not in record["result"],
         "failed contact")


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("mode",choices=("preflight","live","execute"))
    cli.add_argument("study",choices=("lex",))
    cli.add_argument("manifest")
    opts=cli.parse_args()
    main(opts.mode,opts.study,opts.manifest)
