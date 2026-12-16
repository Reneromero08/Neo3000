"""Cross-167 opened-data falsifiers. No model, guest, secrets or new draw."""
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

BASE = Path(__file__).resolve().parents[1] / "lab"
LIVE = "04317b887967b809b1756137a4650c844c76963532f741caea51abd2f1f650ff"
CONDITIONS = ("base", "exchange", "new_image", "reverse_order", "disabled", "permutation")


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def inputs():
    name = "neo-infinity-cross-167-"
    source = (BASE / (name+"live.json")).read_bytes()
    require(sha256(source).hexdigest() == LIVE, "live manifest")
    record = json.loads(source)

    def load(tag):
        path = BASE / (name+tag+".npz")
        require(sha256(path.read_bytes()).hexdigest() == record[tag], tag)
        with np.load(path, allow_pickle=False) as rows:
            return dict(rows)

    trace = load("trace")
    calls = []
    for key, digest in zip("xhj", ("inputs", "hidden", "projected")):
        a = trace[key][trace["back"]]
        require(sha256(a.tobytes()).hexdigest() == record[digest], digest)
        calls.append(a)
    return (*calls, load("taps"))


def orbit(row):
    image = row.reshape(4, 4)
    return min(view.tobytes() for r in range(4)
               for view in (np.rot90(image, r), np.fliplr(np.rot90(image, r))))


def chronology(x, j, taps):
    # paired/catcas.py blocks(): four scene enrollments and all proposals
    # for the loan precede that loan's terminal calls. Do not peek ahead.
    require(x.shape == (4578, 16) and j.shape == (4578, 32), "trace shape")
    for name, shape in (("need", (576,)), ("status", (576, 8)),
                        ("reply", (576, 8, 16)), ("terminal", (192, 8, 32))):
        require(taps[name].shape == shape, name + " shape")
    ok = taps["status"][2::3] == 0
    pos = np.full(ok.shape, -1, dtype=int)
    exact, geometric = set(), set()
    counts = np.zeros((6, 3), int)
    cursor = 0
    for loan in range(8):
        masks = taps["need"][72*loan:72*(loan+1)]
        end = cursor + 4*32 + sum(int(m).bit_count() for m in masks)
        for row in x[cursor:end]:
            exact.add(row.tobytes())
            geometric.add(orbit(row))
        cursor = end
        for t in range(24*loan, 24*(loan+1)):
            rows = taps["reply"][3*t+2, ok[t]]
            end = cursor + len(rows)
            require(rows.tobytes() == x[cursor:end].tobytes(), "terminal order")
            require(taps["terminal"][t, ok[t]].tobytes() == j[cursor:end].tobytes(), "message")
            pos[t, ok[t]] = np.arange(cursor, end)
            for row in rows:
                raw, shape = row.tobytes(), orbit(row)
                counts[t % 6] += (1, raw not in exact, shape not in geometric)
                exact.add(raw)
                geometric.add(shape)
            cursor = end
    require(cursor == len(x), "incomplete chronology")
    return counts, pos.reshape(32, 6, 8)


def relative(error, ref):
    size = np.linalg.norm(ref)
    require(size > 0, "zero reference")
    return float(np.linalg.norm(error)/size)


def comparisons(a, b, scene):
    # All-row fit is an optimistic obstruction for a single affine map.
    # Splits are descriptive only. The input direction is always new -> turned.
    a, b = a.astype(float), b.astype(float)
    design = np.column_stack([a, np.ones(len(a))])
    coef, _, rank, _ = np.linalg.lstsq(design, b, rcond=None)
    centered = b - b.mean(0)
    train = scene < 16
    test = ~train
    affine = np.linalg.lstsq(design[train], b[train], rcond=None)[0]
    # One fixed nonlinear comparison. No bandwidth or parameter sweep.
    def squared(x, y):
        return np.maximum(0., (x*x).sum(1)[:, None] + (y*y).sum(1) - 2*(x @ y.T))
    d = squared(a[train], a[train])
    scale = np.median(d[np.triu_indices(len(d), 1)])
    require(scale > 0, "constant source")
    kernel = np.exp(-d/scale)
    mean = b[train].mean(0)
    weights = np.linalg.solve(kernel + 1.e-6*np.eye(len(d)), b[train]-mean)
    predicted = mean + np.exp(-squared(a[test], a[train])/scale) @ weights
    return dict(design_rank=int(rank), unique_sources=len(np.unique(a, axis=0)),
                all_affine=relative(design@coef-b, centered),
                split_affine=relative(design[test]@affine-b[test], b[test]-mean),
                split_kernel=relative(predicted-b[test], b[test]-mean))


def run():
    x, h, j, taps = inputs()
    counts, pos = chronology(x, j, taps)
    u, v = pos[:, 2], pos[:, 3]
    keep = u >= 0
    require(np.array_equal(keep, v >= 0), "paired admission")
    # Ignore order altogether for this separate corpus-membership control.
    endpoints = pos[pos >= 0]
    other = np.ones(len(x), dtype=bool)
    other[endpoints] = False
    raw = {row.tobytes() for row in x[other]}
    shapes = {orbit(row) for row in x[other]}
    unique = {row.tobytes() for row in x[endpoints]}
    orbits = {orbit(row) for row in x[endpoints]}
    exposure = dict(distinct_inputs=len(unique), distinct_orbits=len(orbits),
                    inputs_absent_from_all_nonterminals=len(unique - raw),
                    orbits_absent_from_all_nonterminals=len(orbits - shapes))
    scene = np.nonzero(keep)[0]
    u, v = u[keep], v[keep]
    require(np.array_equal(x[u, ::-1], x[v]), "not the same reversal")
    require(not ({orbit(row) for row in x[u[scene < 16]]} &
                 {orbit(row) for row in x[u[scene >= 16]]}), "orbit overlap")
    # Pair each source with a wrong outcome within the same split.
    wrong = v.copy()
    for group in (scene < 16, scene >= 16):
        wrong[group] = np.roll(v[group], 1)
    require(np.all(np.any(x[wrong] != x[v], axis=1)), "unchanged negative")
    geometry = {}
    for name, arr in [('input', x), ('block4', h), ('J32', j)]:
        # Center independently. Translation cannot explain a Gram mismatch.
        a, b = arr[u].astype(float), arr[v].astype(float)
        a -= a.mean(0)
        b -= b.mean(0)
        geometry[name] = relative(a@a.T - b@b.T, b@b.T)
    return dict(live=LIVE, model_blocks=4, full_forward_credits=0,
                columns=['calls', 'first_exact', 'first_D4_orbit'],
                by_condition=dict(zip(CONDITIONS, counts.tolist())),
                totals=counts.sum(0).tolist(), pairs=len(u), train=int(sum(scene < 16)),
                unordered_endpoints=exposure, trace_calls=len(x),
                wrong_h_to_h=comparisons(h[u], h[wrong], scene),
                centered_gram=geometry, fits={
                    label: comparisons(a[u], b[v], scene)
                    for label,a,b in [('raw_to_raw', x,x), ('raw_to_h', x,h), ('J_to_J', j,j),
                                      ('J_to_h', j,h), ('h_to_h', h,h)]})


if __name__ == '__main__':
    print(json.dumps(run(), indent=2, sort_keys=True, allow_nan=False))
