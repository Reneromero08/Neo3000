"""One paired CatCAS study. Preflight is synthetic. Live is exclusive."""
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

ID = "neo-qwen35-08b-v11-greedy32-2026-12-15"
PROMPT = ("<|im_start|>user\nWrite a 120-word story about a tiny brass robot that finds a key "
          "in a moonlit garden. Begin with the story itself.<|im_end|>\n"
          "<|im_start|>assistant\n<think>\n\n</think>\n\n").encode()
V = 248320
WIDTH = 1024
STEPS = 32
OFFSET = 10961696
TAPE = 0x04000000
MASK = 0xffffffff
OP = 0x4e454f0b
GGUF = "cedf89af31c9041b601fa58303285bc46d99c51baee1b13f5e919626ca526ee5"
PINS = {
    "runner": "442cecf00972cbcda502b1cc6176d605cfbb701ad13a3a86bef9336f91f3c0b8",
    "transport": "c55329c213d3546296a64114595ab7f6e93e2e59b020ad3d644c6ac1f84f6d00",
    "service": "587c0a24e7d18eecd18d1196687184e8cd71165e8f189a109914f550c73ce37c",
    "full": "8af85c694ed9d9fa33639b13d63d4d1a8f65f0ad31216e90a6becaf39aa500bf",
    "vectors": "ac730ce6f1c69ab3d407a596f49f796f61d0c6797cdf452bf4819cfa7aae1865",
}


def need(ok, why):
    if not ok:
        raise ValueError(why)


def digest(b):
    return hashlib.sha256(b).digest()


def sha(p):
    with Path(p).open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def packet(head, n, domain, fault=0):
    return (struct.pack("<8s4I32s2I", b"HOLO140", 1, OP, 0, 80, bytes.fromhex(GGUF), 0, 0)
            + struct.pack("<4I", 11, n, STEPS if n==V else 2, fault) + head + domain)


def registry(paths, v, r):
    """Exercise the stock and hooked images with the old public fixtures."""
    lib = runpy.run_path(paths["vectors"])
    pipeline, frame = r["pipeline"], r["frame"]
    def call(k, pkt):
        return r["probe"](v, paths[k], pkt)
    def success(k, pkt):
        rows = r["decoded"](call(k,pkt))
        need(rows and all(row["tape_restored_exact"] for row in rows), "registry return")
        return rows
    one = (1, struct.pack("<5I",1,1,0x7fffffff,0xffffffff,0x7fffffff))
    two = (2, struct.pack("<4I",1,0,0xfffffffe,0x1ffff))
    std = pipeline(one,two)
    old, stock, both = [success(k,std) for k in ("full","control","joint")]
    need(old[:2] == stock[:2] == both[:2] and
         len({x[-1]["in_guest_chain_sha256"] for x in (old,stock,both)}) == 1, "V10 compatibility")
    info = frame(42,b"",bytes(32),7)
    a, b = [success(k,info)[0]["modules"] for k in ("control","joint")]
    op = lib["PROJECT"]
    need(len(a)==41 and b[:-1]==a and b[-1]["op"]==op and
         all(item["op"]!=OP for item in b), "strong registration hook")
    hidden, weights = lib["vectors"]()
    def leaf(i, layout=0, x=hidden):
        w = weights if not layout else b"".join(v["rotate"](weights[j:j+2048])
                                               for j in range(0,8192,2048))
        return op, struct.pack("<3I",11,i,layout)+x+w
    answers = []
    for layout,x in ((0,hidden),(1,hidden),(0,struct.pack("<f",1.)+hidden[4:])):
        seq = success("joint",pipeline(one,leaf(200,layout,x),leaf(201,layout,x),two))
        need(seq[1]["exact"]==seq[2]["exact"]==lib["reference"](v,(x,weights))
             and seq[1]["mid"]!=seq[2]["mid"] and seq[4]["stages_restored"]==4, "mixed route")
        answers.append(seq[1]["exact"])
    need(answers[0]==answers[1]!=answers[2], "output sensitivity")
    for k, head in (("joint",201),("rows",200)):
        need(success(k,frame(*leaf(head),bytes(32),1234))[0]["exact"]==answers[0],"single")
    bad = bytearray(leaf(200)[1])
    struct.pack_into("<I",bad,12,0x7f800000)
    length = bytearray(std)
    struct.pack_into("<I",length,100,MASK)
    malformed = [pipeline(one,leaf(202)), pipeline(one,leaf(100)), pipeline(one,(op,b"")),
                 pipeline(one,(op,bad)), length, pipeline(one,(18,b"")), pipeline(one,(41,b"")),
                 frame(op,bad,bytes(32)), pipeline(one,(401,b"")), pipeline(one,(OP,b"")),
                 pipeline(one,leaf(201))]
    for i, msg in enumerate(malformed):
        p = call("rows" if i==len(malformed)-1 else "joint",msg)
        need(p.returncode==3 and p.stdout==
             b'QEMU_JSON_BEGIN\n{"error":"external_route_rejected"}\nQEMU_JSON_END\n',
             f"route {i}: {p.stdout[:60]!r}")
    trailing = call("joint",std+b"x")
    need(trailing.returncode==155 and trailing.stdout==b"!M","trailing")
    dirty = r["decoded"](call("fault",pipeline((401,b""),one)))
    need(len(dirty)==2 and dirty[0]=={"dirty_test":True} and dirty[1]["stopped_on_dirty_stage"]
         and dirty[1]["stages_restored"]==0 and not dirty[1]["tape_restored_exact"],"dirty stop")
    return dict(stock=len(a),joint=len(b),chain=old[-1]["in_guest_chain_sha256"],
                rejected=len(malformed)+1, stopped_on_dirty=True, mixed=answers)


def validated(arg):
    manifest = json.loads(arg)
    need(set(manifest)=={"commit","files"} and re.fullmatch("[0-9a-f]{40}",manifest["commit"]), "commit")
    files = manifest["files"]
    need(set(files)==PINS.keys() | {"control","joint","fault","rows","worker","driver"}, "inventory")
    paths = {}
    for k,(filename,h) in files.items():
        p = Path(filename)
        need(p.parent==Path("bin") and not p.is_symlink() and p.is_file()
             and sha(p)==h==PINS.get(k,h), k)
        paths[k] = filename
    need(Path(paths["driver"]).samefile(__file__), "runner")
    svc, v, r = [runpy.run_path(paths[k]) for k in ("service","transport","runner")]
    cg, limits = svc["service"]()
    need(os.getpriority(os.PRIO_PROCESS,0)>=10 and svc["headroom"]()>12<<30, "headroom")
    for f,h in v["BIND"].items():
        need(not f.is_symlink() and sha(f)==h, "firmware")
    return manifest, paths, svc, v, r, cg, limits


def start(v, r, paths, pkt, tensor, live):
    q = v["QDIR"]
    cmd = [str(v["QEMU"]),"-L",str(q),"-machine","pc,accel=kvm",
           "-m","2048M" if live else "128M","-smp","1","-no-user-config","-nodefaults",
           "-display","none","-nic","none","-monitor","none","-serial","stdio","-no-reboot",
           "-device","isa-debug-exit,iobase=0xf4,iosize=0x04","-kernel",paths["joint"],
           "-initrd",r["fixture"](pkt)+","+str(tensor)]
    return v["process"](cmd, env=dict(os.environ,LD_LIBRARY_PATH=str(q.absolute())))


def wire(i, prior, parent, hidden):
    msg = struct.pack("<2I",i,prior)+parent+hidden
    return msg+digest(msg)


def accept(raw, request, owner):
    i, prior, token, first, second, switches = struct.unpack("<3I2fI",raw[:24])
    need(len(raw)==216 and raw[:8]==request[:8] and raw[24:56]==request[-32:]
         and raw[152:184]==owner and raw[184:]==digest(raw[:184]) and
         len({raw[88:120],raw[120:152],owner})==3 and switches==3 and
         math.isfinite(first) and math.isfinite(second) and first>=second, "invalid guest receipt")
    return token,first,second

def synthetic(paths, v, r):
    read, send = v["read"], v["send"]
    h = struct.pack("<1024H", *[0x3f80+(i%129) if i%2 else 0xbf00 for i in range(WIDTH)])
    w = struct.pack("<65536H", *[0x3d00+(i%91) + (0x8000 if i%7 else 0)
                                  for i in range(64*WIDTH)])
    def ints(blob):
        return [v["factor"](x,7) for x, in struct.iter_unpack("<H",blob)]
    left = ints(h)
    ref = [math.ldexp(sum(a*b for a,b in zip(left,ints(w[i:i+2048]),strict=True)),-266)
           for i in range(0,len(w),2048)]
    raw = struct.pack("<64f", *ref)
    for mode in ("normal","omit","stale","nonfinite","bad_model"):
        pkt = packet(digest(w) if mode!="bad_model" else bytes(32),64,digest(b"public"),int(mode=="omit"))
        with start(v,r,paths,pkt,r["fixture"](w),False) as p:
            def fail(code):
                need(read(p,2)==bytes([33,code]) and p.wait(timeout=10)==2*code+1,mode)
            if mode=="bad_model":
                fail(70)
                continue
            owner = digest(w[4096:4096+16384])
            need(read(p,69)==b"R"+struct.pack("<I",TAPE-4096)+digest(w)+owner, "public tensor")
            prior, parent = MASK, digest(pkt)
            for i in range(2):
                x = b"\x80\x7f"+h[2:] if mode=="nonfinite" else h
                request = wire(i,prior,parent,x)
                if mode=="stale" and i==1:
                    send(p,wire(i,prior,digest(pkt),x))
                    fail(72)
                    break
                send(p,request)
                if mode=="nonfinite":
                    fail(73)
                    break
                if i==0:
                    need(read(p,37)==b"D"+bytes(4)+digest(bytes(256)), "disabled")
                if mode=="omit":
                    fail(61)
                    break
                need(read(p,1)==b"Y","public choice")
                record = read(p,216)
                token, _, _ = accept(record,request,owner)
                need(read(p,256)==raw and record[56:88]==digest(raw)
                     and token==ref.index(max(ref)), "wrong synthetic scores")
                prior, parent = token,record[184:]
            if mode=="normal":
                need(read(p,16417)==b"C"+digest(w)+w[4096:4096+16384]
                     and p.wait(timeout=10)==1,"public return")
    return dict(exact=digest(raw).hex(), rejected=["omit","stale","nonfinite","bad_model"])


def fixtures(paths,v,r):
    subprocess.run([paths["worker"],"--check"],check=True,timeout=10)
    checks = dict(registry=registry(paths,v,r), guest=synthetic(paths,v,r))
    print("fixtures",json.dumps(checks),flush=True)
    return checks

def section(file, size):
    h = hashlib.sha256()
    while size:
        b = file.read(min(size, 1 << 20))
        need(b, "short model")
        h.update(b)
        size -= len(b)
    return h.digest()


def bf16(hidden):
    words = []
    for x, in struct.iter_unpack("<I", hidden):
        need(x & 0x7f800000 != 0x7f800000, "invalid hidden state")
        y = (x + 0x7fff + ((x>>16)&1)) >> 16
        need(y & 0x7f80 != 0x7f80, "nonfinite BF16")
        words.append(y)
    return struct.pack("<1024H", *words)


def prompt(v, worker):
    v["send"](worker,struct.pack("<I",len(PROMPT))+PROMPT)
    n, = struct.unpack("<I",v["read"](worker,4))
    need(0<n<=224,"prompt")
    ids = struct.unpack("<%dI"%n,v["read"](worker,4*n))
    need(max(ids)<V,"input tokens")
    return ids


def hidden(v, w, ids, i, prior, use_guest):
    frame = struct.unpack("<4I",v["read"](w,16))
    need(frame[:3]==(i,prior,len(ids)+i-1) and (frame[3]>0)==use_guest,"wrong model state")
    x = v["read"](w,4096)
    return dict(step=i,prior=prior,pos=frame[2],cut=frame[3],hidden=digest(x).hex()),bf16(x)


def piece(v, w, row, token):
    t, n, eog = struct.unpack("<3I",v["read"](w,12))
    need(t==token and 0<=t<V and n<=1024 and eog in (0,1),"token feedback")
    row.update(token=t, piece=v["read"](w,n).hex(), eog=bool(eog))


def message(p, read, tag):
    b = read(p,1)
    if b==b"!":
        raise ValueError("guest stop "+str(read(p,1)[0]))
    need(b==tag,"guest frame")


def candidate(paths, v, r):
    clock = time.monotonic()
    read, send = v["read"], v["send"]
    model = v["MODEL"]
    with model.open("rb") as f:
        f.seek(OFFSET)
        head = section(f,V*2048)
    with v["process"]([paths["worker"],str(model),"guest"]) as worker:
        ids = prompt(v,worker)
        print("candidate prompt",len(ids),file=sys.stderr,flush=True)
        domain = digest(ID.encode()+PROMPT+struct.pack("<%dI"%len(ids),*ids))
        pkt = packet(head,V,domain)
        parent, prior = digest(pkt), MASK
        records = []
        with start(v,r,paths,pkt,model,True) as p:
            message(p,read,b"R")
            address, = struct.unpack("<I",read(p,4))
            need(address <= TAPE and address+V*2048 >= TAPE+16384
                 and read(p,32)==head, "model tensor mapping")
            with model.open("rb") as f:
                f.seek(OFFSET+TAPE-address)
                tape = f.read(16384)
            owner = digest(tape)
            need(len(tape)==16384 and read(p,32)==owner,"owner preload")
            print("guest ready",hex(address),file=sys.stderr,flush=True)
            for i in range(STEPS):
                row, h = hidden(v,worker,ids,i,prior,True)
                req = wire(i,prior,parent,h)
                send(p,req)
                if i==0:
                    message(p,read,b"D")
                    disabled = read(p,36)
                    need(disabled==bytes(4)+digest(bytes(V*4)),"disabled distribution")
                message(p,read,b"Y")
                raw = read(p,216)
                t, first, second = accept(raw,req,owner)
                need(t<V and first>=second and raw[56:88]!=disabled[4:], "invalid distribution")
                row.update(receipt=raw.hex(),bf16=digest(h).hex(),first=first,second=second)
                send(worker,struct.pack("<I",t))
                piece(v,worker,row,t)
                records.append(row)
                print("guest token",i+1,t,"elapsed",round(time.monotonic()-clock,2),file=sys.stderr,flush=True)
                prior, parent = t,raw[184:]
                if row["eog"] and i+1<STEPS:
                    return dict(ids=ids,records=records,early_stop=True,elapsed=time.monotonic()-clock)
            message(p,read,b"C")
            need(read(p,32)==head and read(p,16384)==tape and p.wait(timeout=15)==1,
                 "final tensor or owner return")
        need(worker.wait(timeout=20)==0, "candidate worker")
    return dict(ids=ids,head=head.hex(),address=address,owner=owner.hex(),returned=16384,
                disabled=disabled.hex(),root=digest(pkt).hex(),records=records,
                elapsed=time.monotonic()-clock)


def reference(paths,v):
    clock = time.monotonic()
    records = []
    with v["process"]([paths["worker"],str(v["MODEL"]),"native"]) as w:
        ids = prompt(v,w)
        print("independent reference",len(ids),file=sys.stderr,flush=True)
        prior = MASK
        for i in range(STEPS):
            row, h = hidden(v,w,ids,i,prior,False)
            raw = v["read"](w,V*4)
            logits = memoryview(raw).cast("f")
            need(all(map(math.isfinite,logits)), "nonfinite logits")
            first = max(logits)
            t = next(j for j,s in enumerate(logits) if s==first)
            second = max(s for j,s in enumerate(logits) if j!=t)
            row.update(bf16=digest(h).hex(),scores=digest(raw).hex(),first=first,second=second)
            piece(v,w,row,t)
            prior = t
            records.append(row)
            if row["eog"]:
                break
        need(w.wait(timeout=20)==0,"reference worker")
    return dict(ids=ids,records=records,elapsed=time.monotonic()-clock)


def main(mode,arg):
    manifest, paths, svc, v, r, cg, limits = validated(arg)
    result = Path("runs",ID+".json")
    claim = (ID+" "+sha(paths["driver"])+" "+manifest["commit"]+"\n").encode()
    if mode=="execute":
        need(result.read_bytes()==claim,"missing exclusive claim")
        observations = {}
        try:
            observations["guest"] = candidate(paths,v,r)
            observations["native"] = reference(paths,v)
        except Exception:
            observations["failure"] = traceback.format_exc()
            print(observations["failure"],file=sys.stderr)
        print(json.dumps(observations,allow_nan=False),flush=True)
        return
    controls = fixtures(paths,v,r)
    if mode=="preflight":
        return
    need(mode=="live" and not result.is_symlink() and not result.exists(),"consumed")
    model = v["MODEL"]
    need(not model.is_symlink() and model.stat().st_size==1516744736 and sha(model)==GGUF,"GGUF")
    need(svc["headroom"]()>12<<30,"low memory")
    record = dict(id=ID,manifest=manifest,model=GGUF,prompt=PROMPT.decode(),controls=controls,
                  qemu=v["BIND"][v["QEMU"]])
    svc["durable_write"](result,claim)
    try:
        record.update(svc["observe"]([sys.executable,"-IB",paths["driver"],"execute",arg],cg,limits))
    except Exception:
        record.update(returncode=-1,failure=traceback.format_exc())
    data = (json.dumps(record,indent=2,allow_nan=False)+"\n").encode()
    print("sealed",svc["publish"](result,data,claim),flush=True)
    need(record["returncode"]==0 and record["result"] and "failure" not in record["result"],
         "failed contact")


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("mode",choices=("preflight","live","execute"))
    cli.add_argument("manifest")
    a = cli.parse_args()
    main(a.mode,a.manifest)
