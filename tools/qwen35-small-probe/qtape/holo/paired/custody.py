"""Local-only key custody, fresh probe drawing, evidence chain and receiver release."""
import ctypes
import errno
import io
import json
import os
from pathlib import Path
import secrets
import subprocess
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[4]
LAB = ROOT / "lab"
BASE = "9b4f32a422ce8917a9922ee83337361ee0b5336c"
R = HERE.parent / "receiver"
G = HERE.parent / "certified"
sys.path[:0] = [str(HERE),str(R),str(G)]
import catcas as runner
from catcas import NAME, check, sha
import judge as legacy
from judge import d, p, checkwire as cw
import paired

CODE = ["catcas.py", "custody.py", "analyse.py", "test_cross.py", "DESIGN.md"]
PREVIOUS = [R / k for k in ("PAIRED.md","paired.py","continuation.py","bridge_public.py",
            "mp_trace.py","cross_run.py","cross_align.py","decoder.py","witness.py")]
PREVIOUS += [G / k for k in ("challenge.py","port.py","rig166.py","pins.json","certified.c",
             "check.c","checkwire.py","judge.py","seal166.py","compact.py")]
PREVIOUS += [d.PRE / k for k in ("draw.py","guard.h","chain.c","evaluate.py","oracle.py")]
PREVIOUS += [HERE.parent / "natural" / k for k in ("guest.py","host.c","natural.c","wire.py")]
PREVIOUS += [d.file(k+".json") for k in ("commission","chain","decode","results")]
PREVIOUS += [LAB / k for k in ("neo-jdonor-20261215-alignment.json","neo-infinity-bridge-20261215.json",
             "neo-guarded-j-20261215-calibration.json")]
DESIGN = ["design.json","owners.bin"]
LIVE = ["live.json","trace.npz","taps.npz"]
LATE = ["wire.json"]
PREDICT = [role+ext for role in runner.SLOTS for ext in (".json","-out.npz")]


def path(tag):
    return LAB/(NAME+"-"+tag)


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def head():
    return git("rev-parse","HEAD").decode().strip()


def data(file):
    check(file.is_file() and not file.is_symlink(), file.name)
    return file.read_bytes()


def read(tag):
    return json.loads(data(path(tag)))


def publish(file, raw):
    """One checked write and a same-directory atomic rename with RENAME_NOREPLACE."""
    check(not file.exists() and not file.is_symlink(), "spent " + file.name)
    tmp = file.with_name(file.name + ".partial")
    with tmp.open("xb") as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    finish_write(tmp,file,raw)


def finish_write(tmp,file,raw):
    check(file.parent == tmp.parent and tmp.name == file.name + ".partial" and
          data(tmp) == raw and not os.path.lexists(file), "reread")
    if ctypes.CDLL(None,use_errno=True).renameat2(-100,os.fsencode(tmp),-100,os.fsencode(file),1):
        code = ctypes.get_errno()
        if code not in (errno.EINVAL, errno.ENOSYS, errno.EOPNOTSUPP):
            raise OSError(code, "exclusive publish")
        # fuseblk lacks the NOREPLACE flag. The unique, exclusively created
        # staging name serializes writers for this payload. Recheck both ends.
        check(data(tmp) == raw and not os.path.lexists(file), "publish collision")
        os.rename(tmp,file)
    fd = os.open(file.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    check(data(file) == raw, "published bytes")


def save(tag, obj):
    publish(path(tag), (json.dumps(obj,sort_keys=True,indent=2,allow_nan=False)+"\n").encode())


def pinned(rev, files, absent=()):
    check(len(rev) == 40 and all(k in "0123456789abcdef" for k in rev), "git rev")
    git("merge-base","--is-ancestor",rev,"HEAD")
    for f in files:
        check(data(f) == git("show",rev+":"+str(f.relative_to(ROOT))), "drift "+f.name)
    for tag in absent:
        check(not git("ls-tree","--name-only",rev,str(path(tag).relative_to(ROOT))), "late seal "+tag)


def bind(rev):
    pinned(BASE, PREVIOUS)
    pinned(rev, [HERE/k for k in CODE], DESIGN+LIVE+LATE+PREDICT+["opening.json","results.json"])
    git("merge-base","--is-ancestor",BASE,rev)
    check(sha(data(G/"rig166.py"))==runner.RIG and sha(data(R/"continuation.py"))==runner.CORE
          and sha(data(PREVIOUS[-2]))==runner.BRIDGE and sha(data(PREVIOUS[-3]))==runner.ALIGN
          and sha(data(d.file("commission.json")))==runner.COMMISSION, "pinned bridge")


def scenes(key):
    check(len(key)==32, "scene key")
    return d.sample(bytes.fromhex(sha(b"NEO cross-167 scenes\x00"+key)))


def rng(key, label):
    check(len(key)==32, "probe key")
    return np.random.default_rng(int(sha(b"NEO cross-167 "+label+b"\x00"+key),16))


def plan(rev, scene, probe, source, pads):
    check(scene != probe and len(scene)==len(probe)==32 and len(pads)==65536 and
          len(set(pads[i:i+8192] for i in range(0,65536,8192)))==8, "entropy")
    prior = json.loads(data(d.file("chain.json")))
    return dict(id=NAME, code=rev, implementation={k:sha(data(HERE/k)) for k in CODE},
                protocol=sha(data(R/"PAIRED.md")), scorer=sha(data(R/"paired.py")), driver=sha(data(HERE/"catcas.py")),
                numpy=np.__version__, scene_key=sha(scene), probe_key=sha(probe), source=sha(source),
                owners=sha(pads), scenes=32, loans=64, batch=runner.BATCH, threads=runner.THREADS,
                commission=runner.COMMISSION, bridge=runner.BRIDGE, frame=prior["frame"],
                receiver=json.loads(data(d.file("decode.json")))["package"], kernel=p.ELF)


def draw(tmp):
    rev = head()
    bind(rev)
    scene,probe,pads = secrets.token_bytes(32),secrets.token_bytes(32),secrets.token_bytes(65536)
    raw,_ = scenes(scene)
    for key, value in [("scene",scene),("probe",probe),("source",raw)]:
        publish(tmp/key,value)
    publish(path("owners.bin"),pads)
    save("design.json",plan(rev,scene,probe,raw,pads))
    print("independent commitments",sha(data(path("design.json"))))


def arrays(tag, pin):
    raw = data(path(tag+".npz"))
    check(sha(raw)==pin, "bank "+tag)
    with np.load(io.BytesIO(raw), allow_pickle=False) as bank:
        obj={k:bank[k] for k in bank.files}
    check(all(np.isfinite(x).all() for x in obj.values()), "nonfinite "+tag)
    return obj


def check_role(role, design, wire=None):
    r = read(role+".json")
    packets = {} if wire is None else wire["packets"]
    check(r["id"] == NAME+"-"+role and r["driver"] == r["controller"] == design["driver"] and
          r["design"] == sha(data(path("design.json"))) and r["transport"] == runner.RIG and
          r["masked"] == runner.masks(role,design,packets), "role "+role)
    z = r["resources"]
    check(z["boots"] == (18 if role=="live" else 0) and z["minimum_available"]>6<<30 and
          z["peak"]>0 and z["peak"]<z["high_bytes"]==6<<30 and z["max_bytes"]==8<<30 and
          z["oom"]==z["swap"]==0 and all(int(z["memory_events"][k])==0 for k in
          ("high","max","oom","oom_kill")), "resource gate")
    if role=="live":
        prior=json.loads(data(d.file("chain.json")))
        check(all(r[k]==prior[k] for k in ("attached","worker","projector","oracle","calibration",
              "frame","archive","commission","guest")) and r["source"]==design["source"] and
              r["owners"]==design["owners"] and r["errors"]["max"]<2.e-5, "live lineage")
        return r
    check(r["wire"]==packets[role] and r["rows"]==runner.SLOTS[role][1] and
          r["pack"]==sha(data(path("wire.json"))), "wire lineage")
    bank=arrays(role+"-out", r["output"])
    check({k:sha(x.tobytes()) for k,x in bank.items()}==r["hashes"], "output hashes")
    if role=="direct":
        prior=json.loads(data(d.file("decode.json")))
        check(all(r[k]==prior[k] for k in ("arrays","decoder","fit","package","reference","count")) and
              r["reverse"] and max(r["errors"].values())<1.e-11 and set(bank)=={"linear","residual"}
              and all(v.shape==(512,16) and v.dtype==np.float64 for v in bank.values()), "J controls")
    else:
        public=json.loads(data(LAB/"neo-infinity-bridge-20261215.json"))
        check(r["bridge"]==runner.BRIDGE and r["model"]==public["mpnet"] and
              all(r[k]==public[k] for k in ("probe","core","reference","calibration")) and
              r["alignment"]==(runner.ALIGN if role=="neural" else None) and
              r["batch"]==runner.BATCH and r["threads"]==runner.THREADS and
              r["audits"]==r["rows"]//256 and len(r["errors"])==4, "frozen MPNet")
        expected={"score":(r["rows"],), "states":(r["rows"],32)}
        if role=="neural":
            expected.update(cut=(1024,),sealed=(1024,32))
        check(set(bank)==set(expected) and all(bank[k].shape==s and
              bank[k].dtype==(np.float64 if len(s)==1 else np.uint8) for k,s in expected.items()), "scores")
    return r,bank


def replay(source,pads,events,trace,taps,exe=None):
    """Separate serial reconstruction using the old plain-table oracle."""
    rows=p.split(source)
    ref=cw.Trace(trace)
    seen,traffic,ends=[],[],[]
    check(len(events)==8 and len(pads)==65536, "owner count")
    for i,event in enumerate(events):
        def requests():
            for k,cue,order,tables,*_ in rows[4*i:4*i+4]:
                z=ref.address(k)
                yield 3,z,k,cue,tables,ref.address
                yield 0,z[order],k[order],cue,tables[0,order][None],ref.address
        view,cost=cw.boot(event,pads[i*8192:(i+1)*8192],16701+i,8,0,requests(),exe)
        traffic.append(cost)
        seen.extend(view)
        for _,_,status,x,_ in view[2::3]:
            y=np.zeros((8,32),float)
            ok=status==0
            if ok.any():
                y[ok]=ref.project(x[ok])
            ends.append(y)
    check(ref.n==len(ref.x) and len(seen)==576 and np.array_equal(np.stack(ends),taps["terminal"]),
          "complete camera to J path")
    verified=cw.compare(taps,seen)
    return verified,[int(x) for x in np.sum(traffic,axis=0)]


def live(source,exe=None):
    design=read("design.json")
    r=check_role("live",design)
    pads=data(path("owners.bin"))
    check(sha(source)==design["source"] and sha(pads)==design["owners"] and
          sha(data(HERE/"catcas.py"))==design["driver"],"input bindings")
    trace=arrays("trace",r["trace"])
    taps=arrays("taps",r["taps"])
    n=len(trace["back"])
    check(set(trace)=={"x","h","j","back"} and n<=7168 and
          np.array_equal(np.unique(trace["back"]),np.arange(len(trace["x"]))) and
          len(np.unique(trace["x"],axis=0))==len(trace["x"]) and
          r["io"]==[dict(mode="holo",cells=262144,reads=23464,sent=1537627008,steps=n+8)], "Qwen trace")
    for k,tag,width,dtype in [("x","inputs",16,"<i4"),("h","hidden",1024,"<f4"),("j","projected",32,"<f8")]:
        v=trace[k]
        check(v.shape==(len(trace["x"]),width) and v.dtype==dtype and
              sha(v[trace["back"]].tobytes())==r[tag],tag)
    check(taps["terminal"].shape==(192,8,32) and taps["terminal"].dtype==np.float64, "terminal shape")
    verified,traffic=replay(source,pads,r["events"],trace,taps,exe)
    return r,verified,taps["terminal"],trace,traffic


def arrange(taps, terminal, key):
    """No route labels. First 1,024 paired rows also receive an edge cut."""
    q=rng(key,b"isotropic").standard_normal((32,8,2,16))
    q=q/np.linalg.norm(q,axis=-1,keepdims=True)
    j=terminal.reshape(32,6,8,32)[:,:2].transpose(0,2,1,3)
    x=taps["reply"][2::3].reshape(32,6,8,16)[:,:2].transpose(0,2,1,3)
    x=np.ldexp(x.astype(float),-24)
    ok=(taps["status"][2::3].reshape(32,6,8)[:,:2]==0).transpose(0,2,1)
    check(not j[~ok].any() and not x[~ok].any() and np.all((j[ok]!=0).any(1)), "refusal")
    def pairs(a,b):
        return np.concatenate([np.repeat(a[:,:,:,None],2,axis=3),
                               np.repeat(b[:,:,None],2,axis=2)],axis=4).reshape(1024,-1)
    cross=np.vstack([pairs(j,q),pairs(np.roll(j,-1,axis=1),q),pairs(j,np.roll(q,-1,axis=1))])
    perm=lambda tag,n:rng(key,tag).permutation(n)
    order=dict(neural=np.r_[perm(b"neural",1024),1024+perm(b"controls",2048)],
               camera=perm(b"explicit",1024), direct=perm(b"frozen",512))
    raw=dict(neural=cross, camera=pairs(x,q), direct=j.reshape(512,32))
    packets={k:np.ascontiguousarray(v[order[k]],dtype="<f8").tobytes() for k,v in raw.items()}
    return packets,order,q,ok


def preserve_initial(tmp):
    """Complete only the exact precontact write interrupted on fuseblk."""
    rev=head()
    bind(rev)
    scene,probe,source=(data(tmp/key) for key in ("scene","probe","source"))
    partial=path("owners.bin.partial")
    pads=data(partial)
    check(sha(pads)=="623b200d5af7392c0c687f164fabe7d59ec401809e8bec3d783533c9edf35e4e" and
          sha(source)=="65d28f8c4d69cdeab65be8dee3f8132f962766a40592788eb69dff9d8b784602"
          and scenes(scene)[0]==source and not path("design.json").exists(), "original draw")
    record=plan(rev,scene,probe,source,pads)
    finish_write(partial,path("owners.bin"),pads)
    save("design.json",record)


def birth(tag):
    commits=git("log","--diff-filter=A","--format=%H","--",str(path(tag).relative_to(ROOT))).decode().split()
    check(len(commits)==1, "nonunique record "+tag)
    return commits[0]


def chain(rev, final=False):
    design=read("design.json")
    bind(design["code"])
    stages=[(birth("design.json"),DESIGN), (read("wire.json")["live_seal"] if final else rev,LIVE)]
    if final:
        stages += [(birth("wire.json"),LATE),(rev,PREDICT)]
    before=design["code"]
    for i,(stamp,names) in enumerate(stages):
        git("merge-base","--is-ancestor",before,stamp)
        check(before!=stamp,"separate stages")
        later=[tag for _,tags in stages[i+1:] for tag in tags]
        pinned(stamp,[path(tag) for tag in names],later+([] if final else LATE+PREDICT)+["opening.json","results.json"])
        before=stamp


def packet(rev, packets):
    return dict(id=NAME,live_seal=rev,design=sha(data(path("design.json"))),live=sha(data(path("live.json"))),
                packets={k:sha(b) for k,b in packets.items()})


def release(tmp,exe):
    rev=head()
    chain(rev)
    check(not path("wire.json").exists(),"already released")
    _,taps,terminal,_,traffic=live(data(tmp/"source"),exe)
    key=data(tmp/"probe")
    check(sha(key)==read("design.json")["probe_key"],"probe commitment")
    packets,_,_,_=arrange(taps,terminal,key)
    for tag,b in packets.items():
        publish(tmp/tag,b)
    save("wire.json",packet(rev,packets))
    print("sealed message commitment",rev,"serial bytes",traffic)


def verify(rev):
    chain(rev,True)
    design=read("design.json")
    wire=read("wire.json")
    return {role:check_role(role,design,wire) for role in runner.SLOTS}


def open_once(tmp):
    rev=head()
    check(not path("opening.json").exists(),"already opened")
    verify(rev)
    scene,probe=data(tmp/"scene"),data(tmp/"probe")
    raw,_=scenes(scene)
    design=read("design.json")
    check(plan(design["code"],scene,probe,raw,data(path("owners.bin")))==design, "opening")
    save("opening.json",dict(seal=rev,scene=scene.hex(),probe=probe.hex(),wire=sha(data(path("wire.json")))))
    print("opened after",rev)


if __name__=="__main__":
    if len(sys.argv)==3 and sys.argv[1]=="draw":
        draw(Path(sys.argv[2]))
    elif len(sys.argv)==3 and sys.argv[1]=="preserve-initial":
        preserve_initial(Path(sys.argv[2]))
    elif len(sys.argv)==4 and sys.argv[1]=="release":
        release(Path(sys.argv[2]),sys.argv[3])
    elif len(sys.argv)==3 and sys.argv[1]=="open":
        open_once(Path(sys.argv[2]))
    elif len(sys.argv)==2 and sys.argv[1]=="verify":
        verify(read("opening.json")["seal"] if path("opening.json").exists() else head())
        print("prediction pins verified")
    else:
        raise SystemExit("draw TMPDIR | release TMPDIR HOST | verify | open TMPDIR")
