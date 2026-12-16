"""Cross-167. One CatCAS role per invocation, no vocabulary or key handling."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import io
import json
from pathlib import Path
import runpy
import sys
from types import SimpleNamespace

import numpy as np

NAME = "neo-infinity-cross-167"
RIG = "f602f69afd611738450d26254d24da93c85773053be676af6d950a304c03804c"
COMMISSION = "d7a01766a22b0f18ae739982699f2438a9aae6de74e884cf8845f5f8bedc53db"
BRIDGE = "5a88f5b5dadcbd75cf3dfed7a3c0668e9e628571f4f5ac28a10c41a1dcb41fb6"
CORE = "57d6e888ef7225c174d1d4907aa5282057dd95d2d0682dfeb670cb05f29f0d15"
ALIGN = "b99071e557b1edcc1da76c5b20f08642449e310ecb1a1db352804e61cd0fc8e4"
REF = "f8d8fe8cc1f50bed923db80e940b62412efbb909f004772caa4caafb773097ee"
WITNESS = "f19f34c590f9e9c39bcbe9332518bb2454d05f4372dcc4328735813544236205"
MP = "bin/g-mpnet-78c0197b6159d9"
SLOTS = {"neural": ("nj", 3072, 48), "camera": ("nx", 1024, 32), "direct": ("nd", 512, 32)}
BATCH = 16
THREADS = 5


def check(ok, label):
    if not ok:
        raise ValueError(label)


def sha(b):
    return sha256(b).hexdigest()


def masks(role, plan, wire):
    fit = "relay/neo-janchors-20261215-fit.npz"
    mpmap = "relay/neo-jdonor-20261215-map.npz"
    cal = "relay/neo-guarded-j-20261215-parameters.npz"
    common = ["relay/neo-janchors-20261215.npz", "relay/neo-jdonor-20261215-pairs.npz",
              "relay/neo-jdonor-20261215-controls.npz"]
    if role == "live":
        return common + [MP, fit, mpmap]
    hidden = common + ["models", "bin/g-nscene-" + plan["source"][:14],
                       "bin/g-nowners-" + plan["owners"][:14]]
    hidden += ["relay/" + NAME + "-" + f for f in ("live.json", "trace.npz", "taps.npz")]
    hidden += ["bin/g-" + k + "-" + wire[r][:14]
               for r, (k, _, _) in SLOTS.items() if role != r]
    return hidden + {"neural": [fit], "camera": [fit, mpmap], "direct": [MP, mpmap, cal]}[role]


def save(s, tag, **data):
    check(all(np.isfinite(x).all() for x in data.values()), "invalid array")
    buf = io.BytesIO()
    np.savez_compressed(buf, **data)
    raw = buf.getvalue()
    path = Path("relay") / (NAME + "-" + tag + ".npz")
    s.rig.svc["durable_write"](path, raw)
    check(not path.is_symlink() and path.read_bytes() == raw, "durable array")
    return sha(raw)


def jobs(rows, encode, p):
    for k, cue, change, tables, *_ in rows:
        keys = p.address(encode(k))
        def proposal(x):
            return p.address(encode(x))
        yield 3, keys, k, cue, tables, proposal
        yield 0, keys[change], k[change], cue, tables[:1, change], proposal


def blocks(rows, pads, p, encode, run):
    taps, terminals, events = [], [], []
    for i in range(8):
        event, observed = run(16701+i, pads[8192*i:8192*(i+1)], jobs(rows[4*i:4*i+4], encode, p))
        check(len(observed) == 72, "truncated loan")
        events.append(event)
        taps.extend(observed)
        for _, _, status, x in observed[2::3]:
            ok = status == 0
            y = np.zeros((8, 32), '<f8')
            if ok.any():
                y[ok] = encode(x[ok])
            terminals.append(y)
        print("verified returns", 8*(i+1), flush=True)
    return events, dict(**p.columns(taps), terminal=np.stack(terminals))


def live(s, transport, plan, fields):
    api, rig, p, c = s.api, s.rig, s.p, s.c
    receipt = s.load("commission", COMMISSION)
    check(receipt["controller"] == RIG and receipt["wirecode"] == transport.WIRE and
          [e["receipt"]["error"] for e in receipt["events"]] == [0,11,2,8] and
          transport.attach(s) == receipt["attached"], "commission")
    rows = p.split(api.pin("g-nscene", plan["source"]).read_bytes())
    pads = api.pin("g-nowners", plan["owners"]).read_bytes()
    check(len(rows) == 32 and len(pads) == 8*8192 and all(
          np.array_equal(np.sort(v[2]), np.arange(32)) for v in rows), "stream")
    project = api.load("g-motionrow", s.src.ROW)
    verify = api.load("g-recallaudit", s.src.REPLAY)
    params, info = api.load("g-study", s.e.STUDY).parameters(api, s.e.CAL)
    check(info["parameters"] == plan["frame"], "projector")
    att = api.Attempt(rig, NAME+"-live", fields["driver"])
    rig.open_archive()
    log, samples = [], []
    sensor = rig.session.c.sensor
    with c.worker(api, rig, False, log) as step:
        public, ref = rig.session.pr.public()
        def reference():
            for i, a in enumerate(sensor(public[:4], "A")):
                check(step(a[None])[1].tobytes() == ref[i,1].tobytes(), "public reference")
        def encode(x):
            check(x.dtype == '<i4' and x.shape[1:] == (16,), "Q24")
            rows = np.ldexp(x.astype(float), -24)
            h = np.stack([step(sensor(v[None], "A"))[1][0] for v in rows])
            j = project.independent_rows(rig.session.w, s.e.center(h, params), params)
            check(np.isfinite(j).all(), "J projection")
            samples.append((x, h, j))
            return j
        def run(seed, pad, requests):
            return transport.launch(s, seed, pad, 8, requests)
        reference()
        events, taps = blocks(rows, pads, p, encode, run)
        reference()
    archive = rig.close_archive()
    x, h, j = [np.concatenate(v) for v in zip(*samples, strict=True)]
    other, dense = verify.replay(h, params)
    errors = rig.session.errors(j, dense)
    check(c.digest(other) == c.digest(j) and errors["max"] < 2.e-5, "independent J")
    check(log[0]["steps"] == len(x)+8 and len(x) <= 7168, "Qwen accounting")
    xs, idx, back = np.unique(x, axis=0, return_index=True, return_inverse=True)
    back = back.ravel()
    check(all(c.digest(v[idx][back]) == c.digest(v) for v in (x,h,j)), "nondeterminism")
    att.finish(**fields, events=events, attached=receipt["attached"], commission=COMMISSION,
               worker=c.WORKER, projector=s.src.ROW, oracle=s.src.REPLAY, calibration=s.e.CAL,
               frame=info["parameters"], source=plan["source"], owners=plan["owners"],
               io=log, archive=archive, errors=errors, inputs=c.digest(x), hidden=c.digest(h),
               projected=c.digest(j), trace=save(s,"trace",x=xs,h=h[idx],j=j[idx],back=back.astype("<i4")),
               taps=save(s,"taps",**taps))


def direct(s, data, fields):
    weights, fit = s.driver.frozen(s.a, s.tr, s.t, s.e)
    s.driver.check_frozen(s.a, s.t, s.e, weights, fit)
    witness = s.api.load("g-witness", WITNESS)
    att = s.api.Attempt(s.rig, NAME+"-direct", fields["driver"])
    y = s.d.predict(data, weights)
    rev = s.d.predict(data[::-1], weights)
    independent = witness.reference(data, weights)
    out, errors = {}, {}
    for key in ("linear", "residual"):
        v = y[key]
        errors[key] = float(abs(v - independent[key]).max())
        check(v.shape == (512,16) and np.isfinite(v).all() and errors[key] < 1.e-11 and
              v.tobytes() == rev[key][::-1].tobytes(), "direct readout")
        out[key] = v
    s.driver.check_frozen(s.a, s.t, s.e, weights, fit)
    att.finish(**fields, package=s.a.PACKAGE, fit=s.a.FIT, decoder=s.a.DECODER, count=fit["count"],
               arrays=s.a.hashes(weights), reference=WITNESS, errors=errors, reverse=True,
               output=save(s,"direct-out",**out), hashes=s.a.hashes(out))


def fingerprint(y):
    return np.stack([np.frombuffer(sha256(a.tobytes()).digest(), dtype="u1")
                     for a in y[:, 1].reshape(-1, 2, 768)])


def continuation(s, role, data, fields):
    api, rig, a = s.api, s.rig, s.a
    bridge = json.loads(s.t.read(s.e, Path("relay/neo-infinity-bridge-20261215.json"), BRIDGE))
    check(all(bridge["checks"].values()) and bridge["core"] == CORE and bridge["reference"] == REF
          and bridge["mpnet"] == a.MP and bridge["alignment"] == ALIGN, "public prerequisite")
    core = api.load("g-bridge", CORE)
    ref = api.load("g-mp_trace", REF)
    study = api.load("g-study", s.e.STUDY)
    params, meta = study.parameters(api, s.e.CAL)
    coef = params["Dw"]
    check(a.digest(coef) == bridge["probe"] == meta["arrays"]["Dw"], "frozen readout")
    coef.setflags(write=False)
    neural = role == "neural"
    if neural:
        mapping, alignment = s.driver.load_map(a, s.t, s.e, ALIGN)
        for v in mapping.values():
            v.setflags(write=False)
    check(np.max(abs(np.linalg.norm(data[:, -16:], axis=1)-1.)) < 1.e-12, "probe normalization")
    att = api.Attempt(rig, NAME+"-"+role, fields["driver"])
    cam = study.Camera(api, rig, "D")
    check(cam.sha == a.MP and cam.depth == 12, "MPNet")
    w = cam.w
    for v in w.values():
        v.setflags(write=False)
    rig.room()
    pos = "embeddings.position_embeddings.weight"
    table = w[pos].copy()
    table[2] = table[3]

    def forward(i):
        block = data[i:i+BATCH]
        x, q = block[:, :-16], block[:, -16:]
        h = core.lift(x, mapping) if neural else core.prefix(w, cam.sensor(x), 0)
        probes = core.query(w, cam.sensor, q)
        packet = core.pair(h, probes)
        active = core.finish(w, packet)
        score = core.read(active, coef)
        record = dict(score=score, states=fingerprint(active))
        alternate = np.einsum("ij,j->i", ref.features(active), coef, optimize=False)
        errors = [float(np.max(abs(score - alternate))), 0., 0., 0.]
        if neural and i < 1024:
            cut = core.finish(w, packet, True)
            record.update(cut=core.read(cut, coef), sealed=fingerprint(cut))
        if i % 256 == 0:
            # A fixed row of every sixteenth batch. Rebuild the singleton prefix,
            # use a linear solve for the inverse and independent softmax for the tail.
            v = cam.sensor(1.5 * q[:1])
            query = a.reference({**w, pos: table}, np.concatenate([v, -v]))
            if neural:
                m = mapping
                coords = np.linalg.solve(m["emit"].T, (x[:1] - m["mean"]).T).T
                obj = coords @ m["basis"].T + m["center"]
            else:
                obj = a.reference(w, cam.sensor(x[:1]))
            gold_input = np.stack([np.repeat(obj, 2, 0), query], axis=1)
            gold = ref.higher(w, gold_input, 4)
            errors[1:] = [float(abs(packet[:2] - gold_input).max()),
                          float(abs(active[:2] - gold).max()),
                          float(abs(score[0] - (ref.features(gold) @ coef)[0]))]
        return record, errors

    # All chunks are the same size. No lane ever sees another lane's attention.
    records, errors = [], []
    with ThreadPoolExecutor(max_workers=THREADS) as pool:
        for block, err in pool.map(forward, range(0, len(data), BATCH)):
            records.append(block)
            errors.append(err)
            if len(records) % 8 == 0:
                rig.room()
                print("crossed", len(records)*BATCH, "of", len(data), flush=True)
    bank = {k: np.concatenate([v[k] for v in records if k in v]) for k in records[0]}
    check(np.isfinite(errors).all() and a.digest(coef) == bridge["probe"] and
          (not neural or a.hashes(mapping) == alignment["arrays"]), "numerical integrity")
    att.finish(**fields, model=cam.sha, probe=bridge["probe"], bridge=BRIDGE, core=CORE,
               alignment=ALIGN if neural else None, reference=REF, calibration=s.e.CAL,
               batch=BATCH, threads=THREADS, audits=len(data)//256, errors=np.max(errors,axis=0).tolist(),
               hashes=a.hashes(bank), output=save(s,role+"-out",**bank))


def main(role, controller, design, *args):
    check((role == "live" and not args) or (role in SLOTS and len(args) == 1), "role")
    f = Path("bin") / ("g-certrig-" + RIG[:14])
    check(not f.is_symlink() and sha(f.read_bytes()) == RIG, "transport")
    r = SimpleNamespace(**runpy.run_path(str(f)))
    s = r.context()
    api = s.api
    check(api.pin("g-ncross",controller).resolve() == Path(__file__).resolve(), "driver")
    plan = json.loads(api.pin("g-nplan",design).read_bytes())
    check(plan["id"] == NAME and plan["driver"] == controller and plan["commission"] == COMMISSION
          and plan["bridge"] == BRIDGE and plan["receiver"] == s.a.PACKAGE, "design")
    wires = {}
    if args:
        pack = json.loads(api.pin("g-nwire",args[0]).read_bytes())
        check(pack["id"] == NAME and pack["design"] == design and set(pack["packets"]) == set(SLOTS),
              "late packets")
        wires = pack["packets"]
    deny = masks(role,plan,wires)
    s.a.masked(deny)
    fields = dict(driver=controller, design=design, transport=RIG, masked=deny)
    if role == "live":
        return live(s,r,plan,fields)
    nick, n, d = SLOTS[role]
    data = np.frombuffer(api.pin("g-"+nick,wires[role]).read_bytes(),"<f8").reshape(n,d)
    check(np.isfinite(data).all() and not data.flags.writeable, "wire")
    fields.update(pack=args[0], wire=wires[role], rows=n)
    if role == "direct":
        return direct(s,data,fields)
    return continuation(s,role,data,fields)


if __name__ == "__main__":
    main(*sys.argv[1:])
