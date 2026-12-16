"""Reproduce the public feasibility test, including the endpoint-only shortcut."""
import ctypes as c
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from fixture import exact, pool, questions, require, worlds
from qualify import VEC, qualify, variants

ANSWERS = 'b19acd4cc1311fb85f3676707956916901907c3b6f1854fef3702770229f1c18'
ROWS = np.ctypeslib.ndpointer(dtype='<f8', ndim=3, flags=('C_CONTIGUOUS', 'ALIGNED'))


class Readers:
    def __init__(self, path):
        self.live = c.CDLL(str(path / 'reader.so')).chain
        self.live.argtypes = [ROWS, c.c_uint, VEC, VEC, VEC]
        self.live.restype = c.c_int
        self.inspect = c.CDLL(str(path / 'diagnostic.so')).inspect_chain
        self.inspect.argtypes = [ROWS, c.c_uint, VEC, VEC, c.c_uint, ROWS, VEC, VEC, VEC, VEC]
        self.inspect.restype = c.c_int

    @staticmethod
    def check(rows):
        require(rows.shape == (len(rows), 2, 32) and 0 < len(rows) <= 64, 'binding dimensions')

    def query(self, rows, start, cue):
        self.check(rows)
        out = np.full(32, np.nan)
        require(self.live(rows, len(rows), start, cue, out) and np.isfinite(out).all(), 'live')
        return out

    def trace(self, rows, start, cue, mode=0, donor=None, other=None):
        self.check(rows)
        if donor is None:
            donor = rows
        require(donor.shape == rows.shape, 'donor dimensions')
        result = tuple(np.full(32, np.nan) for _ in range(3))
        require(self.inspect(rows, len(rows), start, cue, mode, donor,
                             cue if other is None else other, *result), 'diagnostic')
        return result


def twins(reader, keys, cases, anchors, late):
    a = anchors[0]
    require(exact(a, anchors[3]), 'anchor')
    rows = cases['base']
    quiet = np.zeros(32)
    require(exact(reader.query(rows, a, quiet), quiet), 'ambiguous anchor')
    require(exact(reader.query(rows, a, late[0]), keys[2]), 'left')
    require(exact(reader.query(rows, a, late[3]), keys[5]), 'right')
    for i, j in ((0, 3), (3, 0)):
        seen, deleted, y = reader.trace(rows, a, late[i], 1)
        require(exact(seen, keys[i+1]) and exact(deleted, quiet) and exact(y, quiet), 'deletion')
        seen, wrong, y = reader.trace(rows, a, late[i], 2, other=late[j])
        require(exact(seen, keys[i+1]) and exact(wrong, keys[j+1]) and exact(y, keys[j+2]), 'swap')
        seen, reset, y = reader.trace(rows, a, late[i], 3)
        require(exact(reset, a+late[i]) and exact(y, seen) and not exact(y, keys[i+2]), 'restart')
    for label, mid, end in [('first', 4, 5), ('inside', 1, 5), ('off_path', 1, 2)]:
        before, passed, y = reader.trace(cases[label], a, late[0])
        require(exact(before, keys[mid]) and exact(before, passed) and exact(y, keys[end]), label)
    seen, rescued, y = reader.trace(cases['first'], a, late[0], 2, donor=rows)
    require(exact(seen, keys[4]) and exact(rescued, keys[1]) and exact(y, keys[2]), 'rescue')
    # Removing the targeted second binding cannot be repaired by a
    # correct first read. No whole graph or labels are passed as fallback.
    missing = rows[np.any(rows[:, 0] != keys[1], axis=1)]
    require(exact(reader.query(missing, a, late[0]), quiet), 'missing binding')


def replay(path):
    report = qualify(path / 'compact.so')
    require(report['answers'] == ANSWERS, 'reference changed')
    reader = Readers(path)
    x, _ = pool()
    digest = sha256()
    counts = {}
    pairs = 0
    for keys, edge, order, _, rng in worlds(x):
        cases = list(variants(keys, edge, order))
        for _, _, rows in cases:
            rows.setflags(write=False)
        a, u = questions(keys, rng)
        n = len(keys)
        stat = counts.setdefault(str(n), dict(correct=0, addresses=0, state_bytes=cases[0][2].nbytes))
        for label, e, rows in cases:
            frozen = rows.tobytes()
            for i in range(n):
                y = reader.query(rows, a[i], u[i])
                require(exact(y, keys[e[e[i]]]), (label, n, i))
                digest.update(y.tobytes())
                stat['correct'] += 1
                first, second_query, answer = reader.trace(rows, a[i], u[i])
                require(exact(first, keys[e[i]]) and exact(second_query, first)
                        and exact(answer, y), 'internal address')
                stat['addresses'] += 1
            require(rows.tobytes() == frozen, 'state mutation')
        twins(reader, keys, {label: rows for label, _, rows in cases}, a, u)
        pairs += 1
    require(digest.hexdigest() == ANSWERS, 'endpoints')
    report.update(reader=counts, reader_answers=digest.hexdigest(), twin_pairs=pairs,
                  erasures=2*pairs, swaps=2*pairs, failed_restarts=2*pairs,
                  edge_rescues=pairs, missing_link=pairs, classification='public calibration only')
    return report


if __name__ == '__main__':
    print(json.dumps(replay(Path(sys.argv[1]).resolve()), sort_keys=True, indent=2))
