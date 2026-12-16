"""Opt-in batch receiver for the frozen Cross-167 two-slot boundary.

Both modes share complete request and signed prefix reuse. All caches
are local to a single call, so checkpoint or map changes start cold.
No output of either mode is used to select inputs for the other.
"""
import numpy as np
from delta import receive, score


def groups(x):
    # Stable first use, byte identity including signed zeros. No hash collisions.
    raw = np.ascontiguousarray(x).view(np.dtype((np.void, x.shape[1]*x.itemsize)))
    _, first, inverse = np.unique(raw.ravel(), return_index=True, return_inverse=True)
    order = first.argsort()
    return x[first[order]], order.argsort()[inverse]


def infer(core, w, mapping, coef, panel, *, delta=False, report=None):
    """Return binary64 scores. Default to separate key projections.

    delta=True changes floating point evaluation order. This is for the
    qualified paired scores, never for callers requiring bitwise parity.
    """
    core.finite(panel, (len(panel), 48))
    core.require(len(panel) > 0, 'empty')
    distinct, index = groups(panel)
    queries, back = groups(distinct[:, 32:])
    camera = np.random.default_rng(169730).normal(0, .04, (16, 768))
    prefix = np.empty((len(queries), 2, 768), dtype=float)
    for start in range(0, len(queries), 16):
        q = queries[start:start+16]
        v = core.query(w, lambda x: (x @ camera).astype('<f4'), q)
        prefix[start:start+len(q)] = v.reshape(-1, 2, 768)
    answers = np.empty(len(distinct), dtype=float)
    for start in range(0, len(distinct), 16):
        J = distinct[start:start+16, :32]
        h = core.lift(J, mapping)
        pair = core.pair(h, prefix[back[start:start+len(h)]].reshape(-1, 768))
        y = receive(core, w, pair, delta=delta)
        answers[start:start+len(h)] = score(core, y, coef)
    if report is not None:
        report.update(rows=len(panel), requests=len(distinct), queries=len(queries),
                      prefix_bytes=prefix.nbytes,
                      retained_arrays_bytes=sum(v.nbytes for v in
                          (distinct, index, queries, back, camera, prefix, answers)))
    return answers[index]
