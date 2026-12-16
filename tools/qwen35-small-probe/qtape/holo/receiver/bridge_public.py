"""Unlabelled MPNet interface check using only existing public calibration messages."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from types import ModuleType

import numpy as np

NAME = "neo-infinity-bridge-20261215"
RUN = "f694c01667288afded2a965a63f33d278caa912d15edb68688be9f5f31be2cc6"
ALIGN = "b99071e557b1edcc1da76c5b20f08642449e310ecb1a1db352804e61cd0fc8e4"
CORE = "57d6e888ef7225c174d1d4907aa5282057dd95d2d0682dfeb670cb05f29f0d15"
REF = "f8d8fe8cc1f50bed923db80e940b62412efbb909f004772caa4caafb773097ee"
PROBE = "7836c30c2a230a25d8b72c8a9024b502eb88ceb322a921d40ceefea45246bfa9"
DENY = ["models", "relay/neo-janchors-20261215-fit.npz", "relay/neo-janchors-20261215.npz",
        "relay/neo-jdonor-20261215-controls.npz"]


def check(condition, name):
    if not condition:
        raise ValueError(name)


def sha(data):
    return sha256(data).hexdigest()


def gates(r):
    live, cut = [np.asarray(r[name], dtype=float) for name in ("live", "cut")]
    check(live.shape == cut.shape == (4, 4) and np.isfinite([live, cut]).all(), "grid")
    interaction = live - live[:1] - live[:, :1] + live[0, 0]
    limit = 1.e-7
    return dict(identity_control=r["identity_error"] < 1.e-10, independent_prefix=r["prefix_error"] < 1.e-9,
                independent_tail=r["tail_error"] < 1.e-9, independent_score=r["score_error"] < 1.e-9,
                head_isolated=r["outside_head_change"] == 0, reverse_order=r["order_error"] < 1.e-10,
                cut_stops_message=bool(np.all(cut == cut[:1])) and r["cut_difference"] == 0,
                message_affects_all_queries=bool(np.all(np.ptp(live, axis=0) > limit)),
                query_affects_all_messages=bool(np.all(np.ptp(live, axis=1) > limit)),
                interaction=bool(np.max(abs(interaction)) > limit))


def public(role, controller):
    f = Path("bin") / ("g-cross_run-" + RUN[:14])
    raw = f.read_bytes()
    check(not f.is_symlink() and sha(raw) == RUN, "driver")
    driver = ModuleType("driver")
    exec(compile(raw, str(f), "exec"), driver.__dict__)
    a, tr, t, e, api, d = driver.boot()
    check(role == "public" and api.pin("g-bridgepub", controller).resolve() == Path(__file__).resolve(), "entry")
    a.masked(DENY)
    rig = api.Rig()
    core = api.load("g-bridge", CORE)
    ref = api.load("g-mp_trace", REF)
    study = api.load("g-study", e.STUDY)
    p, alignment = driver.load_map(a, t, e, ALIGN)
    params, meta = study.parameters(api, e.CAL)
    pairs = t.arrays(e, a.ID+"-pairs", alignment["pairs"])
    check(a.digest(pairs["j"]) == alignment["qwen"]["j"] and
          a.digest(pairs["hidden"]) == alignment["mpnet"]["hidden"] and
          a.digest(pair_raw := pairs["raw"]) == alignment["mpnet"]["raw"], "public rows")
    coef = params["Dw"]
    check(coef.shape == (768,) and a.digest(coef) == PROBE == meta["arrays"]["Dw"], "probe")
    for arr in (*p.values(), coef):
        arr.setflags(write=False)
    ticket = api.Attempt(rig, NAME, controller)
    cam = study.Camera(api, rig, "D")
    check(cam.sha == a.MP and cam.depth == 12, "MPNet")
    w = cam.w
    for v in w.values():
        v.setflags(write=False)
    rig.room()
    j = np.repeat(pairs["j"][:4], 4, axis=0)
    q = np.tile(a.anchors()[100:104], (4, 1))
    h = core.lift(j, p)
    roundtrip = ((h - p["center"]) @ p["basis"]) @ p["emit"] + p["mean"]
    prefix = core.prefix(w, pair_raw[:4], 0)
    second = core.query(w, cam.sensor, q)
    # Independent singleton reference, with the position-3 embedding in position 2.
    pos = "embeddings.position_embeddings.weight"
    table = w[pos].copy()
    table[2] = table[3]
    probes = cam.sensor(q[:4] * 1.5)
    signed = np.stack((probes, -probes), axis=1).reshape(8, 768)
    qref = a.reference({**w, pos: table}, signed)
    packet = core.pair(h, second)
    active = core.finish(w, packet)
    score = core.read(active, coef)
    rev = core.read(core.finish(w, core.pair(h[::-1], second.reshape(16, 2, 768)[::-1].reshape(32, 768))), coef)
    rig.room()
    cut = core.finish(w, packet, True)
    null = core.read(cut, coef)
    copied = active.copy()
    copied[:, 0] = 0.
    control = core.read(copied, coef)
    independent = ref.higher(w, packet, 4)
    gold = ref.features(independent) @ coef
    maxerr = lambda x, y: float(np.max(abs(x - y)))
    check(alignment["arrays"] == a.hashes(p) and a.digest(coef) == PROBE, "parameter drift")
    observations = dict(live=score.reshape(4,4).tolist(), cut=null.reshape(4,4).tolist(),
                        cut_difference=maxerr(cut[:, 1].reshape(4, 8, 768), cut[None, :8, 1]),
                        identity_error=maxerr(roundtrip, j), prefix_error=max(
                            maxerr(prefix, pairs["hidden"][:4]), maxerr(second[:8], qref)),
                        tail_error=maxerr(active, independent), score_error=maxerr(score, gold),
                        order_error=maxerr(score, rev[::-1]), outside_head_change=maxerr(score, control))
    ticket.finish(core=CORE, reference=REF, calibration=e.CAL, alignment=ALIGN, probe=PROBE,
                  mpnet=cam.sha, source=alignment["pairs"], excluded=DENY, messages=a.digest(j),
                  questions=a.digest(q), packet=a.digest(packet), states=a.digest(active),
                  readout=a.digest(score), observations=observations, checks=gates(observations))


def replay():
    here = Path(__file__).resolve().parent
    lab = here.parents[4] / "lab"
    r = json.loads((lab / (NAME + ".json")).read_bytes())
    def read(name, expected):
        data = (lab / (name + ".json")).read_bytes()
        check(sha(data) == expected, name)
        return json.loads(data)
    m = read("neo-jdonor-20261215-alignment", ALIGN)
    c = read("neo-guarded-j-20261215-calibration", r["calibration"])
    for name, stamp in [("cross_run.py", RUN), ("mp_trace.py", REF), ("continuation.py", CORE),
                        ("bridge_public.py", r["controller"])]:
        check(sha((here / name).read_bytes()) == stamp, name)
    check(r["core"] == CORE and r["reference"] == REF and r["probe"] == PROBE == c["arrays"]["Dw"]
          and r["alignment"] == ALIGN and r["source"] == m["pairs"] and r["mpnet"] == m["mpnet"]["model"]
          and r["id"] == NAME and r["excluded"] == DENY, "public identity")
    v = r["resources"]
    check(v["boots"] == v["oom"] == v["swap"] == 0 and 0 < v["peak"] < v["high_bytes"] == 6<<30
          and v["max_bytes"] == 8<<30 and v["minimum_available"] > 6<<30, "public resources")
    data = r["observations"]
    check(sha(np.asarray(data["live"], dtype="<f8").tobytes()) == r["readout"] and
          gates(data) == r["checks"], "public packet")
    print("public geometry and scores", r["checks"])


if __name__ == "__main__":
    if len(sys.argv) == 1:
        replay()
    else:
        public(*sys.argv[1:])
