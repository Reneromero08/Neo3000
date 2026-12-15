"""Local challenge holder, publication commitments and post-commit grades."""
import gzip
import hashlib
import hmac
import io
import json
from pathlib import Path
import sys

import numpy as np

import codebook
import image_channel as c
import uncertainty as stats

LAB = Path(__file__).resolve().parents[4]/"lab"
DATASET = "09f66e6debdee2cd2b5ae59e0d6abbb73fc2b0e0185d2e1957e9ebb51e23aa22"
DOMAIN = b"NEO Relay image test v1\0"


def artifact(role):
    return LAB / (c.STUDY + "-" + role + ".json")


def draw(secret, tag):
    return np.random.default_rng(int.from_bytes(hmac.digest(secret, DOMAIN+tag, "sha256"), "big"))


def design(path, secret):
    c.check(c.digest(DOMAIN+secret) == c.COMMIT, "key")
    packed = Path(path).read_bytes()
    c.check(c.digest(packed) == DATASET, "digit dataset identity")
    d = np.loadtxt(io.BytesIO(gzip.decompress(packed)), delimiter=",", dtype=np.uint8)
    c.check(d.shape == (1797, 65) and len(np.unique(d[:, :64], axis=0)) == len(d), "duplicates")
    n, l, m = c.SPLIT
    sel = draw(secret, b"selection").permutation(len(d))[:n+l+m]
    order = draw(secret, b"present").permutation(m)
    cycle = draw(secret, b"cycle").permutation(m)
    second = order.copy()
    second[cycle] = order[np.roll(cycle, 1)]
    c.check(np.all(second != order), "fixed slot")
    return d[sel, :64], d[sel, 64], np.stack((order, second))


def wire(data, sender=None):
    x, y, orders = data
    n, l, m = c.SPLIT
    if sender is None:
        # Image pixels only, with no class or held-out query.
        return np.vstack((x[:n], x[-m:])).tobytes()
    streams = np.stack([c.finite(sender[key], (m, 8))[orders] for key in ("on", "off")])
    return json.dumps(dict(reference=x[:n].tolist(), examples=x[n:n+l].tolist(),
                           labels=y[n:n+l].tolist(), frame=sender["frame"],
                           messages=streams.tolist()), allow_nan=False, separators=(",", ":")).encode()


def recover(data):
    # Verify transport and reorder invariance without grading.
    x, y, orders = data
    sender, receiver = [json.loads(artifact(key).read_bytes()) for key in ("sender", "receiver")]
    n, l, m = c.SPLIT
    for role, d, raw in (("sender", sender, wire(data)), ("receiver", receiver, wire(data, sender))):
        c.check(d["role"] == role and d["study"] == c.STUDY and d["inputs"] == c.digest(raw)
                and d["commitment"] == c.COMMIT and d["oom"] == d["swap"] == 0
                and d["minimum_available"] > 6 << 30, "capture")
    c.check(sender["controller"] == receiver["controller"] == c.digest(
        Path(__file__).with_name("image_contact.py").read_bytes()), "unbound controller")
    c.check(len(sender["boots"]) == 2*m and len(sender["workers"]) == 1 and
            sender["workers"][0]["observations"] == n+m, "cost")
    for k, row in enumerate(sender["boots"]):
        c.check(row["scores"] == 8 and row["disabled"] == (k >= m) and
                (row["tape"] == row["mid"]) == row["disabled"], "guest")
        if row["disabled"]:
            c.check(row["profile"] == c.digest(bytes(8*8)), "suppression")
    c.check(receiver["reference_error"]["maximum"] < 3e-4 and
            receiver["orthogonality"] < 1e-10, "numeric error")
    c.check(set(receiver["predictions"]) == set(c.ARMS), "condition set")
    decoded = {}
    residual = {}
    for name, values in receiver["predictions"].items():
        a, b = c.finite(values, (2, m, 26))
        a = a[orders[0].argsort()]
        b = b[orders[1].argsort()]
        residual[name] = float(abs(a-b).max())
        c.check(residual[name] < 1e-5 and np.array_equal(a[:, :10].argmax(1), b[:, :10].argmax(1)),
                "order dependence")
        decoded[name] = a
    c.check(np.max(np.ptp(decoded["suppressed"], axis=0)) < 1e-5, "dead channel variation")
    sealed = dict(study=c.STUDY, seed_commitment=c.COMMIT,
                  records={k: c.digest(artifact(k).read_bytes()) for k in ("sender", "receiver")},
                  predictions={k:c.bind(v) for k,v in decoded.items()}, max_order_error=residual)
    return decoded, sealed


def grade(data, secret):
    pred, sealed = recover(data)
    c.check(sealed == json.loads(artifact("seal").read_bytes()), "changed predictions")
    x, y, orders = data
    n, l, m = c.SPLIT
    train = c.targets(x[n:n+l], y[n:n+l])
    test = c.targets(x[-m:], y[-m:])
    # Strong compact baseline, never used in packet generation or model fitting.
    pixels = c.sensor(x[:n], x)
    pcs = c.principal(pixels[:n], 8)
    pred["pixel_pca"] = c.knn(pixels[n:n+l] @ pcs.T, pixels[-m:] @ pcs.T, train)
    pred["shift"] = np.roll(pred["aligned"], 1, axis=0)
    # Every query partitions the 16 disjoint 2x2 patches into two equal groups.
    masks = np.argsort(draw(secret, b"contrasts").random((m,16)), axis=1)
    masks = np.where(masks < 8, 1., -1.)
    target = (test[:, 10:]*masks).sum(1)
    mu = train[:, 10:].mean(0)
    denom = np.sum((target - masks @ mu)**2)
    c.check(denom > 0, "contrast variance")
    hits, residuals, summary = {}, {}, {}
    for k, scores in pred.items():
        correct = scores[:, :10].argmax(1) == y[-m:]
        hits[k] = correct
        count = int(correct.sum())
        contrasts = (scores[:, 10:]*masks).sum(1)
        residuals[k] = (contrasts-target)**2
        valid = abs(target) > 1e-10
        summary[k] = dict(hits=count, interval=stats.exact_interval(count, m),
                          skill=float(1-residuals[k].sum()/denom),
                          contrast_mae=float(np.abs(contrasts-target).mean()),
                          signs=int(((target*contrasts > 0) & valid).sum()), non_tied=int(valid.sum()))
    # Fixed label randomization. Move each whole prediction, keeping the private
    # contrast mask with its own target. +1 includes the observed pairing.
    rng = np.random.default_rng(554929)
    assigned = pred["aligned"][:, :10].argmax(1)
    fields = pred["aligned"][:, 10:]
    h, r = 1, 1
    for _ in range(9999):
        idx = rng.permutation(m)
        h += int((assigned[idx] == y[-m:]).sum() >= summary["aligned"]["hits"])
        diff = (fields[idx]*masks).sum(1)-target
        r += int(diff@diff <= residuals["aligned"].sum()+1e-12)
    controls = ("suppressed", "identity", "wrong", "shift")
    main = summary["aligned"]
    gap = (main["hits"]-max(summary[k]["hits"] for k in controls))/m
    improvement = main["skill"]-max(summary[k]["skill"] for k in controls)
    classify = main["hits"] >= 52 and gap >= .20 and h <= 50
    measure = main["skill"] >= .12 and improvement >= .10 and r <= 50
    return dict(arms=summary, recognition_margin=gap, contrast_margin=improvement,
                paired={k:stats.discordance(hits["aligned"], v) for k,v in hits.items() if k!="aligned"},
                permutation=[h/10000,r/10000], classification=classify, contrast=measure,
                joint=bool(classify and measure))


def diagnostic():
    d = json.loads(artifact("v14").read_bytes())
    raw = json.loads(artifact("sender").read_bytes())
    bank = codebook.books(raw["v14_source"])
    c.check(d["guest"] == codebook.GUEST and d["bank"] == c.digest(bank.tobytes()), "V14 identity")
    for row, (bits, seed) in zip(d["trials"], codebook.TRIALS, strict=True):
        c.check(row["bits"] == bits and row["seed"] == seed, "V14 schedule")
        codebook.check(row["arms"], bank, bits, seed)
    return [[(r["ret_0pct"], r["ret_25pct"], r["bind_8"]) for r in trial["arms"]]
            for trial in d["trials"]]


def main(argv):
    if argv == ["v14"]:
        return diagnostic()
    op, path, *args = argv
    if op == "verify":
        saved = json.loads(artifact("opening").read_bytes())
        secret = bytes.fromhex(saved["seed"])
    else:
        secret = Path(args[0]).read_bytes()
    data = design(path, secret)
    if op in ("sender", "receiver"):
        sender = None if op == "sender" else json.loads(artifact("sender").read_bytes())
        packet = wire(data, sender)
        with Path(args[1]).open("xb") as f:
            f.write(packet)
        return dict(request=c.digest(packet), extent=len(packet))
    if op == "seal":
        return recover(data)[1]
    if op in ("open", "verify"):
        result = grade(data, secret)
        if op == "verify":
            c.check(saved["result"] == result, "stored grade differs")
            return result
        return dict(seed=secret.hex(),result=result)
    raise SystemExit("unknown stage")


if __name__ == "__main__":
    print(json.dumps(main(sys.argv[1:]), allow_nan=False, indent=2, sort_keys=True))
