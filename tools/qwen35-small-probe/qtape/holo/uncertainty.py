"""Small-sample summaries. Sample a complete test item, never its views."""
from math import comb

import numpy as np


def exact_interval(hits, n):
    """Two-sided Clopper-Pearson interval, 95%, by binomial-tail inversion."""
    if not 0 <= hits <= n or n <= 0:
        raise ValueError("invalid count")

    def lower(k):
        if k == 0:
            return 0.
        lo, hi = 0., 1.
        for _ in range(60):
            p = (lo+hi)/2
            tail = sum(comb(n, j)*p**j*(1-p)**(n-j) for j in range(k, n+1))
            if tail < .025:
                lo = p
            else:
                hi = p
        return (lo+hi)/2
    return [lower(hits), 1-lower(n-hits)]


def paired(delta):
    """Fixed percentile bootstrap of paired per-item effects. No tuning."""
    x = np.asarray(delta, dtype=np.float64)
    if x.ndim != 1 or not 2 <= len(x) <= 2048 or not np.isfinite(x).all():
        raise ValueError("paired sample")
    rng = np.random.default_rng(190412)
    boot = np.concatenate([rng.choice(x, (500, len(x))).mean(1) for _ in range(40)])
    return dict(mean=float(x.mean()), interval=np.percentile(boot, [2.5, 97.5]).tolist())


def discordance(left, right):
    """Exact two-sided McNemar test conditional on discordance."""
    a, b = np.asarray(left, dtype=bool), np.asarray(right, dtype=bool)
    if a.ndim != 1 or a.shape != b.shape or not a.size:
        raise ValueError("unpaired outcomes")
    win, loss = int((a & ~b).sum()), int((~a & b).sum())
    n = win + loss
    return dict(win=win, loss=loss, p=min(1., 2*sum(comb(n, j) for j in
                                                   range(min(win,loss)+1))/2**n))
