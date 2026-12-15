"""Independent secondary analysis of the two sealed panels. No inference or VM.

Run from any directory. stdout is JSON. No production scorer imports.
"""
import hashlib
from itertools import permutations
import json
from pathlib import Path

import numpy as np

LAB = Path(__file__).resolve().parents[4] / "lab"
PANELS = {
    "bearing": (.370, .730, "e9fd2a6a17ac974563e8c5001d375e3122c4541abbaa411fac64dd369c96c2d8"),
    "compass": (.619, .293, "090fbadb00c2d6ba00d4c9bfa97cb923bca7d0f87a8fea591b6431884f49b984"),
}
I = np.arange(8)
STEP = np.pi / 4


def require(ok, message):
    if not ok:
        raise ValueError(message)


def read(name):
    raw = (LAB / f"neo-holo-{name}-20261215.json").read_bytes()
    require(hashlib.sha256(raw).hexdigest() == PANELS[name][2], "receipt hash")
    return json.loads(raw)


def vectors(data):
    a = np.asarray(data, dtype=float)
    require(a.shape == (64, 2) and np.isfinite(a).all(), "vector panel")
    return (a[:, 0] + 1j * a[:, 1]).reshape(8, 8)


def score(z, target):
    norm = np.maximum(np.abs(z), 1e-9)
    cos = (z * target.conj()).real / norm
    angle = np.rad2deg(np.arccos(np.clip(cos, -1, 1)))
    return dict(cosine=float(cos.mean()), degrees=float(angle.mean()),
                worst=float(angle.max()), mse=float((abs(z-target)**2).mean()/2),
                within_22_5=int((angle <= 22.5).sum())), angle


def regroup(raw):
    # Demodulate, pool within each bearing, then rotate to each heading.
    phase = np.exp(1j * STEP * I)
    return (raw * phase).mean(1, keepdims=True) * phase.conj()


def assignments(z, target):
    unit = z / abs(z)
    table = (unit[:, None, :] * target[None, :, :].conj()).real.mean(axis=2)
    orders = np.array(list(permutations(I)))
    values = table[orders, I].mean(1)
    cycle = np.array([table[np.roll(I, k), I].mean() for k in I])
    return dict(tail=int((values >= values[0]-1e-12).sum()), total=len(orders),
                best=orders[values.argmax()].tolist(), maximum=float(values.max()),
                cyclic_tail=int((cycle >= values[0]-1e-12).sum()), cyclic=cycle.tolist())


def panel(name, data):
    goal, body, _ = PANELS[name]
    by_index = np.exp(1j * STEP * (I[:, None] - I))
    target = by_index * np.exp(1j * STEP * (goal-body))
    metrics, rows = {}, {}
    for key, values in data["predictions"].items():
        z = vectors(values)
        metrics[key], rows[key] = score(z, target)
        for field, value in metrics[key].items():
            require(abs(data["metrics"][key][field]-value) < 1e-7, key+" "+field)
        if key in data.get("views", {}):
            residual = abs(regroup(vectors(data["views"][key])) - z)
            require(residual.max() < 1e-12, key+" rotation")
    raw = vectors(data.get("views", data["predictions"])["aligned"])
    metrics["single"], rows["single"] = score(raw, target)
    index, _ = score(by_index, target)
    suppressed = vectors(data["predictions"]["suppressed"])
    require(np.array_equal(suppressed, np.repeat(suppressed[:1], 8, axis=0)), "suppression")
    z = vectors(data["predictions"]["aligned"])
    group = assignments(z, target)
    require(group["tail"] == data["permutation"]["at_least_as_good"], "assignment count")
    hits = {str(t): int((rows["aligned"] <= t).sum()) for t in (20, 22.5, 25)}
    return dict(metrics=metrics, index_only=index, assignments=group, sensitivity=hits,
                spread_deg=float(np.ptp(rows["aligned"], axis=1).max()),
                per_goal={k: rows[k].mean(axis=1).tolist() for k in
                          ("aligned", "single", "without_qkv", "analytic")},
                single_hits=(rows["single"] <= 22.5).sum(1).tolist(),
                max_linear_norm=float(abs(vectors(data["predictions"]["linear_input"])).max()))


def nearest(reference, query, labels):
    # Deliberately no query label, heading or trial number.
    d = np.linalg.norm(query[:, None, :] - reference[None, :, :], axis=2)
    require(np.all(np.isfinite(d)) and np.all((d == d.min(1, keepdims=True)).sum(1) == 1),
            "missing or tied nearest reference")
    return labels[d.argmin(1)]


def diagnostic(first, second):
    # Retrospective decoder with access to eight extra labelled examples.
    require(first["sender"]["anchors"] == second["sender"]["anchors"], "changed frame")
    a, b = (np.asarray(d["sender"]["on"]) for d in (first, second))
    require(a.shape == b.shape == (8, 8), "message dimensions")
    labels = np.exp(1j * STEP * (I + PANELS["bearing"][0]))
    estimate = nearest(a, b, labels)
    for order in (I[::-1], np.roll(I, 3)):
        test = nearest(a[order], b[order[::-1]], labels[order])
        require(np.array_equal(test, estimate[order[::-1]]), "index dependence")
    truth = np.exp(1j * STEP * (I + PANELS["compass"][0]))
    stats, e = score(estimate, truth)
    return dict(metrics=stats, errors=e.tolist(),
                labels=[int(np.flatnonzero(labels == v)[0]) for v in estimate])


def analyze():
    records = {name: read(name) for name in PANELS}
    results = {name: panel(name, d) for name, d in records.items()}
    results["retrieval"] = diagnostic(records["bearing"], records["compass"])
    maps = np.random.default_rng(131215).normal(0, .02, (3, 2, 1024))
    s = np.linalg.svd(maps[1:].reshape(4, 1024), compute_uv=False)
    results["sensor"] = dict(singular=s.tolist(), condition=float(s[0]/s[-1]))
    return results


if __name__ == "__main__":
    print(json.dumps(analyze(), allow_nan=False, indent=2))
