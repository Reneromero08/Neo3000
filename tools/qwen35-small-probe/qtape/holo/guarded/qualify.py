"""Independent, no-model regression for N571 feedback and the separate NE15 adapter."""
from pathlib import Path
import hashlib
import json
import struct
import sys
from types import ModuleType

RUNTIME = "4f9a34547ba56966eb80b1649f5a653d4ec4409b66aed37ba7e6d263843961fb"


def runtime():
    f = Path("bin")/("g-runtime-"+RUNTIME[:14])
    raw = f.read_bytes()
    if f.is_symlink() or hashlib.sha256(raw).hexdigest() != RUNTIME:
        raise ValueError("runtime identity")
    api = ModuleType("guarded_runtime")
    exec(compile(raw, str(f), "exec"), api.__dict__)
    return api


ROOT = "neo-v15-j-20261215"
STUDY = "neo-guarded-port-20261215"
REPLAY = "45c6cb1acd2c1903773868a7d46a4c309a03a60ca9f21eee27fc7589cba145a2"
WITNESS = "f66ec7c64db6b1f4b9c758b70af53d5e5e98c149c56c1b0c3d209391cfa231f5"
DIAGS = dict(A=[4096]*4+[0]*28, B=[4096]+[790]*28+[0]*3,
             C=[3840]+[768]*25+[384]*4+[0]*2)


def fixture(name):
    cross = name == "coupled"
    dense = [0]*32 if cross else DIAGS[name[0]]
    packet = bytearray(5984)
    struct.pack_into("<4I", packet, 0, 0x3137354E, 4, 800, 255)

    def set_word(base, width, i, j, value):
        struct.pack_into("<h", packet, base+2*(width*i+j), value)

    for i, gain in enumerate(dense):
        set_word(16, 32, i, i, gain)
        set_word(2064, 32, i, i, DIAGS["A"][i])
        if i < 6:
            set_word(4112, 32, i, i, gain)
            set_word(4496, 6, i, i, 4096)
    if cross:
        for i, j, gain in [(7, 0, 4096), (1, 7, -1025), (2, 1, 2048), (3, 2, 4096)]:
            set_word(16, 32, i, j, gain)
            if i < 6:
                set_word(4112, 32, i, j, gain if i != 3 else 2048)
    for i in range(4):
        set_word(4880, 32, i, 0, 4096)
        set_word(4880, 32, i, i, 4096)
    if name.endswith("_True"):
        set_word(4880, 32, 0, 7, 4096)
    for i in range(8):
        set_word(5792, 8, i, i, 1)
    packet[-32:] = hashlib.sha256(packet[16:2064]).digest()
    return bytes(packet)


def expected(name):
    # Closed-form sparse supports, independent of the packet encoder and guest.
    def step(x, factored):
        def q(v):
            return (v+2048)//4096
        if name == "coupled":
            y = {1:q(-1025*x.get(7, 0)), 2:q(2048*x.get(1, 0)),
                 3:q((2048 if factored else 4096)*x.get(2, 0))}
            if not factored:
                y[7] = x.get(0, 0)
            return y
        return {i:q(v*DIAGS[name[0]][i]) for i, v in x.items() if i < 6 or not factored}

    def row(x):
        return struct.pack("<32i", *(x.get(k, 0) for k in range(32)))

    def digest(b):
        return hashlib.sha256(b).hexdigest()

    starts = [{0:4096, i:4096} for i in range(4)]
    if name.endswith("_True"):
        starts[0][7] = 4096
    independent = sum((row(step(x, True)) != row(step(x, False))) << i for i, x in enumerate(starts))
    free = state = starts[0]
    raw, selected, proposals = [], [], []
    for _ in range(4):
        proposals.append(row(step(state, True)))
        free, state = step(free, True), step(state, False)
        raw.append(row(free))
        selected.append(row(state))
    mask = sum((a != b) << i for i, (a, b) in enumerate(zip(proposals, selected, strict=True)))
    guard = dict(dense_steps=4, factored_steps=4, dense_fallback_mask=mask,
                 factored_step_sha256=list(map(digest, proposals)),
                 selected_step_sha256=list(map(digest, selected)),
                 selected_sha256=digest(b"".join(selected)))
    return dict(independent_mask=independent, raw_step_sha256=list(map(digest, raw)), guard=guard,
                selected_coordinate_7=[struct.unpack_from("<i", b, 28)[0] for b in selected],
                raw_coordinate_7=[struct.unpack_from("<i", b, 28)[0] for b in raw])


def checks(api, rig):
    cases = {}
    for name in [f"{label}_{exposed}" for label in DIAGS for exposed in (False, True)] + ["coupled"]:
        msg, key = rig.call(57, fixture(name), 17, 57)
        ref = expected(name)
        raw = msg["first_step_flip"]["feedback"]
        api.need(raw["step_sha256"][0] == ref["raw_step_sha256"] and
                 msg["guarded_feedback"] == ref["guard"] and
                 msg["factor_check"]["dense_fallback_mask"] == ref["independent_mask"], name)
        if name != "coupled":
            api.need(raw["changed_mask"] == 15 and
                     msg["first_step_flip"]["independent"]["changed_mask"] == 1, "sensitivity")
        cases[name] = dict(packet=key, guard=msg["guarded_feedback"], raw=raw["step_sha256"][0])
    for kind in ("factor", "dense"):
        p = bytearray(fixture("A_False"))
        struct.pack_into("<1024h", p, 16, *([32767]*1024))
        struct.pack_into("<32h", p, 4880, *([32767]*32))
        struct.pack_into("<384h", p, 4112, *([32767 if kind == "factor" else 0]*384))
        p[-32:] = hashlib.sha256(p[16:2064]).digest()
        msg, key = rig.call(57, bytes(p), 17, 57)
        api.need(msg["reject_reason"] == f"guarded_{kind}_range" and "guarded_feedback" not in msg,
                 "range rejection")
        cases[kind] = dict(packet=key, refused=msg["reject_reason"])
    return cases

def migrated(api, old, new, key):
    # The opcode in the envelope moves. The receipt still uses the logical ID.
    api.need(new["initrd_sha256"] == key and key != old["packet"], "envelope")
    api.need(dict(new, initrd_sha256=old["packet"]) == old["receipt"], "receipt drift")


def replay(api, rig):
    w = api.load("v15-witness", WITNESS)
    base = Path("relay")
    seal = json.loads(w.read(base/(ROOT+"-replay.json"), REPLAY))
    results = {}
    for role in ["controls", "sender", "receiver", "beta"]:
        source = seal["verified"][role]
        loc = base/(ROOT+"-"+role)
        root = base/(ROOT+"-rx-store") if role == "receiver" else Path("runs")
        d, old = w.replay(loc, root, source["source"])
        api.need(d["id"] == ROOT and d["role"] == role and d["trace"] == source["trace"]
                 and d["guest"] == rig.session.w.ELF, "historical identity")
        trace = json.loads(w.read(loc.with_suffix(".trace"), d["trace"]))
        log, checked = [], []
        for entry, original in zip(trace, old, strict=True):
            op = original["op"]
            seed = entry["seed"]
            raw = w.read(root/("v12-"+entry["packet"]+".holo"), entry["packet"])
            (msg,), key = rig.boot(op, raw[64:], seed)
            item = dict(seed=seed, packet=key, receipt=msg)
            log.append(item)
            migrated(api, entry, msg, key)
            actual = w.read(Path("runs")/("v12-"+key+".holo"), key)
            # Require the *only* changed bytes to be the new transport address.
            api.need(actual == raw[:12]+struct.pack("<I", api.TRANSPORT[op])+raw[16:], "payload")
            normalized = dict(item, packet=entry["packet"],
                              receipt=dict(msg, initrd_sha256=entry["packet"]))
            checked.append(w.inspect(raw, normalized))
        api.need(checked == old, "numerical replay")
        if role == "sender":
            donor = d
            api.need(w.sender(d, checked) == source["scales"], "sender")
        if role == "receiver":
            api.need(w.receiver(d, checked, donor) == source["scales"], "receiver")
        if role == "beta":
            api.need(all(source[k] == v for k, v in w.beta(d, checked).items()), "beta")
        payload = api.encode(log)
        rig.svc["durable_write"](base/(STUDY+"-"+role+".trace"), payload)
        metrics = dict(trace=api.sha(payload), previous=d["trace"], programs=len(log),
                       rows=sum(len(x["y"]) for x in checked), rejected=sum(not x["y"] for x in checked),
                       returns=sum(x["rolls"] for x in checked))
        api.need(metrics["programs"] == source["programs"] and metrics["rows"] == source["rows"],
                 "accounting")
        results[role] = metrics
        print(role, metrics, flush=True)
    return results


def main(mode, controller):
    api = runtime()
    api.need(api.pin("g-qualify", controller).resolve() == Path(__file__).resolve(), "controller")
    api.need(mode in ("preflight", "port"), "mode")
    rig = api.Rig()
    registry = rig.register()
    print("registry", registry, flush=True)
    if mode == "preflight":
        print("preflight", rig.accounting())
        return
    attempt = api.Attempt(rig, STUDY, controller)
    native = checks(api, rig)
    print("native OK", len(native), flush=True)
    attempt.finish(registry=registry, stock=api.STOCK, runtime=RUNTIME, native=native,
                   replay=replay(api, rig), prior=REPLAY)


if __name__ == "__main__":
    main(*sys.argv[1:])
