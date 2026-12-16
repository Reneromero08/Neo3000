"""Qualify all compact solvers first. No reader or model dependency."""
import ctypes as c
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from compact import compile_table
from fixture import DIGEST, exact, pool, questions, require, worlds

VEC = np.ctypeslib.ndpointer(dtype='<f8', shape=(32,), flags=('C_CONTIGUOUS', 'ALIGNED'))


def open_table(path):
    lookup = c.CDLL(str(path.resolve())).lookup
    lookup.argtypes = [c.c_char_p, c.c_size_t, VEC, VEC, VEC]
    lookup.restype = c.c_int

    def run(blob, start, late):
        out = np.empty(32)
        require(lookup(blob, len(blob), start, late, out) == 1, 'table rejected')
        return out
    return run


def variants(keys, edge, order):
    for label, source, target in [('base', None, None), ('first', 0, 4),
                                  ('inside', 1, 5), ('off_path', 4, 2),
                                  ('presentation', None, None)]:
        e = edge.copy()
        if source is not None:
            e[source] = target
        perm = order[::-1] if label == 'presentation' else order
        yield label, e, np.ascontiguousarray(np.stack((keys, keys[e]), axis=1)[perm])


def qualify(path):
    run = open_table(path)
    x, gap = pool()
    report = dict(capture=DIGEST, min_distance=gap, tables={})
    for fused in (False, True):
        for q6 in (False, True):
            name = ('composed' if fused else 'iterated') + ('_q6' if q6 else '_exact')
            stats = report['tables'][name] = {}
            signature = sha256()
            for keys, edge, order, _, rng in worlds(x):
                n = len(keys)
                stat = stats.setdefault(str(n), dict(correct=0, bytes=[], worlds=0))
                stat['worlds'] += 1
                # Finish all encodings before revealing the paired questions.
                cases = [(label, e, compile_table(rows, fused=fused, quantized=q6))
                         for label, e, rows in variants(keys, edge, order)]
                require(cases[0][2] == cases[-1][2], 'order leak')
                stat['bytes'].append(len(cases[0][2]))
                a, u = questions(keys, rng)
                for label, e, blob in cases:
                    for i in range(n):
                        y = run(blob, a[i], u[i])
                        require(exact(y, keys[e[e[i]]]), (name, n, label, i))
                        signature.update(y.tobytes())
                        stat['correct'] += 1
            if 'answers' in report:
                require(signature.hexdigest() == report['answers'], 'table mismatch')
            report['answers'] = signature.hexdigest()
    return report


if __name__ == '__main__':
    print(json.dumps(qualify(Path(sys.argv[1])), sort_keys=True))
