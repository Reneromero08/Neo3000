"""Precontact contrasts for two changing worlds under two later observations.

Dimensions throughout are scene, path, world, probe. The scorer never
reconstructs a missing packet, changes a sign convention or selects examples.
"""
from math import comb

import numpy as np

SCENES = 32
SHAPE = (SCENES, 8, 2, 2)
TOL = 1.e-8
RESAMPLE = np.random.default_rng(167016).integers(SCENES, size=(50000, SCENES))


def check(ok, label):
    if not ok:
        raise ValueError(label)


def mixed(x):
    return (x[..., 0, 0] - x[..., 1, 0]) - (x[..., 0, 1] - x[..., 1, 1])


def compare(value, truth):
    # This tolerance covers numerical zeros, including cancellation in large scores.
    check(np.isfinite(value).all() and np.isfinite(truth).all(), "finite score")
    return np.where(abs(value) <= TOL, .5, (np.sign(value) == np.sign(truth)).astype(float))


def endpoint(scores, truth, visible):
    """Missing worlds always score zero. Truth uses the original planned paths."""
    for x in (scores, truth):
        check(x.shape == SHAPE and x.dtype == np.float64 and np.isfinite(x).all(), "panel")
    check(visible.shape == SHAPE[:3] and visible.dtype == bool, "completion mask")
    check((np.abs(scores[~visible]) == 0.).all(), "missing lanes must be zero")
    delta = truth[:, :, 0] - truth[:, :, 1]
    check(min(np.min(abs(a)) for a in (truth, delta, mixed(truth))) > TOL, "unresolved target")
    both = visible.all(2)
    eligible = np.sign(truth[:, :, 0]) != np.sign(truth[:, :, 1])
    pred = scores[:, :, 0] - scores[:, :, 1]
    absolute = compare(scores, truth) * visible[..., None]
    joint = np.all(absolute == 1, axis=2)
    return dict(mixed=compare(mixed(scores), mixed(truth)) * both,
                ranking=compare(pred, delta) * both[..., None],
                absolute=absolute, eligible=eligible, joint=joint & eligible,
                ties=(abs(mixed(scores)) <= TOL) & both, complete=both,
                flips=(np.sign(scores[:, :, 0]) != np.sign(scores[:, :, 1])) &
                      (abs(scores).min(axis=2) > TOL) & both[..., None])


def stats(values, mask=None):
    check(values.shape[:2] == SHAPE[:2] and np.isfinite(values).all(), "score shape")
    if mask is None:
        mask = np.ones_like(values, dtype=bool)
    check(values.shape == mask.shape and mask.dtype == bool, "score mask")
    count = mask.reshape(SCENES, -1).sum(axis=1)
    total = (values * mask).reshape(SCENES, -1).sum(axis=1)
    valid = count > 0
    if not valid.any():
        return dict(n=0, points=0., rate=None, ci95=None, scenes=0)
    den = count[RESAMPLE].sum(1)
    num = total[RESAMPLE].sum(1)
    interval = np.quantile(num[den > 0] / den[den > 0], [.025, .975])
    return dict(n=int(count.sum()), points=float(total.sum()), rate=float(total.sum() / count.sum()),
                ci95=interval.tolist(), scenes=int(valid.sum()))


def sign_test(x):
    means = x.reshape(SCENES, -1).mean(axis=1)
    hi, lo = int((means > 0).sum()), int((means < 0).sum())
    p = sum(comb(hi + lo, k) for k in range(hi, hi + lo + 1)) / 2**(hi + lo)
    return dict(above=hi, below=lo, tied=SCENES-hi-lo, p=p)


def report(measure):
    v = {k: stats(measure[k]) for k in ("mixed", "ranking", "absolute", "complete")}
    eligible = measure["eligible"]
    v.update(discordant_joint=stats(measure["joint"], eligible),
             discordant_flips=stats(measure["flips"], eligible),
             mixed_ties=int(measure["ties"].sum()),
             sign=sign_test(measure["mixed"] - .5))
    return v


def adjudicate(candidate, edge_cut, wrong_message, wrong_query):
    base = report(candidate)
    rows = {}
    for name, control in [("cut", edge_cut), ("wrong_message", wrong_message), ("wrong_query", wrong_query)]:
        check(np.array_equal(control["eligible"], candidate["eligible"]), "different questions")
        diff = candidate["mixed"] - control["mixed"]
        rows[name] = dict(gain=stats(diff), sign=sign_test(diff))
    # A simultaneous positive claim needs all four sign tests at alpha/4.
    primary = (base["complete"]["rate"] >= .90 and base["mixed"]["rate"] >= .65
               and base["mixed"]["ci95"][0] > .5 and base["sign"]["p"] < .0125
               and all(row["gain"]["rate"] >= .10 and row["gain"]["ci95"][0] > 0
                       and row["sign"]["p"] < .0125 for row in rows.values()))
    u = base["discordant_joint"]
    absolute = (u["n"] >= 128 and u["scenes"] >= 24 and u["rate"] >= .65
                and u["ci95"][0] > .50 and base["absolute"]["rate"] >= .70)
    return dict(primary=primary, absolute_criterion=absolute, base=base, comparisons=rows)


def evaluate(truth, visible, scores, cut, wrong, wrong_visible, rotated):
    """Only a substituted message can change availability. A cut must block all message effects."""
    main = endpoint(scores, truth, visible)
    null = endpoint(cut, truth, visible)
    other = endpoint(wrong, truth, wrong_visible)
    probe = endpoint(rotated, truth, visible)
    both = main["complete"]
    check(np.array_equal(cut[:, :, 0][both], cut[:, :, 1][both]), "leak through cut")
    return adjudicate(main, null, other, probe)
