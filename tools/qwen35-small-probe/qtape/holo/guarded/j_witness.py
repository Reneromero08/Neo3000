"""Independent, key-free audit of guarded J transport on CatCAS. Never boots a guest."""
import hashlib
import io
import json
import math
from pathlib import Path
import re
import struct
import sys
from types import ModuleType

import numpy as np

ID = "neo-guarded-j-20261215"
RUNTIME = "4f9a34547ba56966eb80b1649f5a653d4ec4409b66aed37ba7e6d263843961fb"
STUDY = "6ef319a4fd7a527a88343dab0bd7fe5660c7628dbf1e1bcc400fbdc517d8b158"
SENDER = "ce597f06e1aa141e16747034a18dfc8d2d8539b6a4c202a729dc80629dd9de4a"
WITNESS = "f66ec7c64db6b1f4b9c758b70af53d5e5e98c149c56c1b0c3d209391cfa231f5"
WIDTH = {"B":384,"C":384,"D":768}
ROLES = ("calibration","shift-sender","replica-sender","shift-receiver","replica-receiver")


def need(test, why):
    if not test:
        raise ValueError(why)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def checked(path, key):
    need(path.is_file() and not path.is_symlink(), "missing or linked object")
    raw = path.read_bytes()
    need(sha(raw)==key, "object digest")
    return raw


def fixed(a):
    # Derive the binary point independently from the array maximum.
    x = np.asarray(a,"<f8")
    need(np.isfinite(x).all(), "operand")
    e = math.frexp(float(np.max(abs(x))))[1]-26
    q = np.rint(x * 2.**(-e))
    need(abs(q).max() <= 2**26, "operand bound")
    return q.astype("<i4"),e


def inspect(w, raw, record):
    """Bind the actual mixed-image packet before adapting its address for V15."""
    h = sha(raw)
    msg = record["receipt"]
    op = msg["opcode"]
    need(len(raw)>=96 and record["packet"]==h==msg["initrd_sha256"] and op in (55,57)
         and struct.unpack_from("<I",raw,12)==(100+op,), "physical envelope")
    body = raw[64:]
    canonical = raw[:12]+struct.pack("<I",op)+raw[16:]
    key = sha(canonical)
    row = w.inspect(canonical, dict(record,packet=key,receipt=dict(msg,initrd_sha256=key)))
    # The V15 checker also admits known malformed negative controls. This
    # trial contains only productive zero-tolerance packets.
    _,_,b,n,r,m,_,epoch = struct.unpack_from("<8I",body)
    need(msg["accepted"] is True and len(row["y"])==b and epoch==0, "refusal or tolerance")
    row.update(shape=(b,n,r,m), matrices=sha(body[32:32+4*r*(n+m)]))
    return row


def history(w, data, read_packet, trace, room):
    t = data["tape"]
    need(sha(trace)==t["trace"], "trace")
    entries = json.loads(trace)
    need(t["packets"]==[e["packet"] for e in entries] and len(entries)==t["programs"], "order")
    rows, size = [],0
    for j,entry in enumerate(entries):
        if j%8==0:
            room()
        h = entry["packet"]
        need(re.fullmatch("[0-9a-f]{64}",h), "packet name")
        raw = read_packet(h)
        size += len(raw)
        rows.append(inspect(w,raw,entry))
    need(sum(len(r["x"]) for r in rows)==t["rows"] and
         t["opcounts"]=={str(op):sum(r["op"]==op for r in rows) for op in (55,57,58)}, "coverage")
    return rows,dict(packet_bytes=size,trace_bytes=len(trace),programs=len(rows),rows=t["rows"])


def factors(a,b):
    left,e = fixed(a.T)
    right,f = fixed(b.T)
    return sha(left.tobytes()+right.tobytes()),e+f


def origin(w, data, rows, params):
    need(len(rows)==48, "sender length")
    weights,_ = factors(params["basis"],params["emit"])
    for j,r in enumerate(rows):
        need(r["op"]==57 and r["shape"]==(8,1024,32,32) and r["matrices"]==weights and
             r["mode"]==int(j>=32) and r["seed"]==(0xdeadbeef if 16<=j<32 else 17),
             "sender frame")
    values = np.asarray(data["shared"],"<f8")
    need(values.shape==(128,32) and np.isfinite(values).all() and
         sha(values.tobytes())==data["repeat"] and sha(bytes(values.nbytes))==data["null"],
         "sender result")
    return w.sender(data,rows)


def project(w, rows, x, a, b, seed):
    h,scale = factors(a,b)
    need(len(rows)==16 and x.shape==(128,32) and a.shape==(33,16), "projection geometry")
    outputs = []
    for j,r in enumerate(rows):
        block = np.ones((8,33),dtype=float)
        block[:,:32] = x[8*j:8*j+8]
        expected,e = fixed(block)
        need(r["op"]==57 and r["shape"]==(8,33,16,b.shape[1]) and r["matrices"]==h and
             r["mode"]==0 and r["seed"]==seed and np.array_equal(expected,r["x"]),
             "projection order or operands")
        outputs.append(w.real(r,e+scale))
    return np.vstack(outputs)


def selection(rows, original, second, corrupt):
    need(len(rows)==8 and original.shape==second.shape, "guard geometry")
    width = original.shape[1]
    checkpoint = original.astype("<f4").view("<u4")
    trial = second.astype("<f4").view("<u4")
    if corrupt:
        indices = np.arange(128)
        trial[indices,(149*indices+7)%width] ^= 1
    for j,row in enumerate(rows):
        target = checkpoint[j*16:j*16+16]
        need(row["op"]==55 and row["shape"]==(16,width,0,0) and row["seed"]==19 and
             row["mode"]==0 and row["rolls"]==(16 if corrupt else 0) and
             np.array_equal(row["x"],target) and np.array_equal(row["y"],target) and
             np.array_equal(row["other"],trial[j*16:j*16+16]), "checkpoint, fault or recovery")
    return np.vstack([np.asarray(r["y"],"<u4") for r in rows]).view("<f4")


def input_hash(z):
    return sha(np.repeat(z.astype("<f4"),2,axis=0).tobytes())


def receiver(w, data, rows, params, wire, query):
    need(len(rows)==240 and sha(wire)==data["wire"] and sha(query)==data["query"],"receiver files")
    z = np.frombuffer(wire,"<f8").reshape(128,32)
    probe = np.frombuffer(query,"<f8").reshape(128,2,16)
    design = np.column_stack((z,np.ones(len(z))))
    donor = np.sum((design@params["direct"])[:,None,:]*probe,axis=-1)
    need(np.array_equal(donor,data["donor"]), "donor control")
    q,r = np.linalg.qr(np.random.default_rng(58116).standard_normal((32,32)))
    rotated = z@(q*np.sign(np.diag(r)))
    evidence = {}
    for j,(name,width) in enumerate(WIDTH.items()):
        block = rows[80*j:80*j+80]
        left,right = params[name+"a"],params[name+"b"]
        need(right.shape==(16,width), "receiver width")
        def arm(start,inputs,seed=17):
            return project(w,block[start:start+16],inputs,left,right,seed)
        first = arm(0,z)
        second = arm(16,z,0xdeadbeef)
        need(first.tobytes()==second.tobytes(), "second seed")
        clean = selection(block[32:40],first,second,False)
        repaired = selection(block[40:48],first,second,True)
        need(clean.tobytes()==repaired.tobytes(), "fault return")
        live = input_hash(clean)
        expected = dict(live=live,late=live,severed=live,
                        null=input_hash(arm(48,np.zeros_like(z))),rotate=input_hash(arm(64,rotated)),
                        dense=input_hash(design@params[name+"dense"]))
        detail = data["details"][name]
        need(detail["received"]==expected and detail["common"]==data["wire"] and
             detail["fresh_rollbacks"]==0 and detail["injected_rollbacks"]==128 and
             detail["seed_equal"] is True, "receiver consumption")
        evidence[name]=dict(inputs=expected,clean=128,repaired=128,words=width*128)
    return evidence


def main(*args):
    *keys,controller = args
    need(len(keys)==len(ROLES) and all(re.fullmatch("[0-9a-f]{64}",k) for k in keys), "five seals")
    api = ModuleType("guarded_runtime")
    f = Path("bin")/("g-runtime-"+RUNTIME[:14])
    exec(compile(checked(f,RUNTIME),str(f),"exec"),api.__dict__)
    need(api.pin("g-j_witness",controller).resolve()==Path(__file__).resolve(), "controller")
    rig = api.Rig()
    w = api.load("v15-witness",WITNESS)
    pos = api.load("g-position_sender",SENDER)
    records = {}
    for role,h in zip(ROLES,keys,strict=True):
        name = ID+"-"+role
        record = json.loads(checked(Path("relay")/(name+".json"),h))
        sender = role.endswith("-sender")
        if sender:
            proof = checked(Path("relay")/(ID+"-positions.json"),record["positions"])
            need(pos.proof(json.loads(proof),SENDER) and record["study"]==STUDY and
                 record["capture"]["taps"]==pos.TAPS, "explicit positions")
        need(record["id"]==name and record["guest"]==api.MIXED and record["runtime"]==RUNTIME
             and record["controller"]==(SENDER if sender else STUDY) and
             (role=="calibration" or record["calibration"]==keys[0]),
             "source dependencies")
        records[role]=record
    cal = records["calibration"]
    raw = checked(Path("relay")/(ID+"-parameters.npz"),cal["parameters"])
    with np.load(io.BytesIO(raw),allow_pickle=False) as a:
        params = {k:a[k] for k in a.files}
    need(cal["arrays"]=={k:sha(v.tobytes()) for k,v in params.items()}, "calibration arrays")
    receipt = api.Attempt(rig,ID+"-witness",controller)
    results = {}
    for role in ROLES[1:]:
        d = records[role]
        tape = d["tape"]
        store = Path("runs") if role.endswith("-sender") else Path("relay")/(d["id"]+"-store")
        need(tape["guest"]==api.MIXED and not store.is_symlink(), "packet store")
        def packet(h):
            return checked(store/("v12-"+h+".holo"),h)
        trace = checked(Path("relay")/(d["id"]+".trace"),tape["trace"])
        rows,metrics = history(w,d,packet,trace,rig.room)
        if role.endswith("-sender"):
            metrics["scales"]=origin(w,d,rows,params)
        else:
            wire = api.pin("g-j_channel",d["wire"]).read_bytes()
            query = api.pin("g-j_queries",d["query"]).read_bytes()
            metrics["verified"]=receiver(w,d,rows,params,wire,query)
        results[role]=metrics
        print("verified",role,metrics["programs"],metrics["rows"],flush=True)
    need(rig.boots==0,"unexpected boot")
    receipt.finish(runtime=RUNTIME,witness=WITNESS,study=STUDY,locks=dict(zip(ROLES,keys,strict=True)),
                   verified=results)


if __name__=="__main__":
    main(*sys.argv[1:])
