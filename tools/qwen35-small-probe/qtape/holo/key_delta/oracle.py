"""Independent cost audit. Intercept real matrix operands, no timers.

The dense oracle memoizes any repeated input row per projection, including
internal values, across all batches. Also give it free sign/exponent changes
on repeated scalar products at each input coordinate. Count the last layer
as if its unused outputs were removed. No credit for candidate cache hits.
"""
from collections import Counter
import json
from pathlib import Path
import sys
from unittest.mock import patch

import numpy as np

from study import batches, core, load, receive, require, sha256


class Ledger:
    def __init__(self):
        self.rows = Counter()
        self.keys = Counter()
        self.dense = Counter()
        self.partial = Counter()

    def record(self, name, n, width):
        self.rows[name] += n
        self.dense[name] += n*width

    def grant(self, name, matrices, outputs):
        x = np.concatenate(matrices)
        unique = len(set(sha256(row.tobytes()).digest() for row in x))
        self.record(name, len(x), x.shape[1]*outputs)
        self.keys[name] += unique*x.shape[1]*outputs
        # More generous than caching a subvector. Reuse the product with
        # any power-of-two multiple of the same input magnitude, for free.
        # Ignore all addition, range and rounding reconstruction costs.
        for j in range(0, x.shape[1], 64):
            mantissa, _ = np.frexp(x[:, j:j+64])
            v = np.sort(np.abs(mantissa), axis=0)
            count = np.count_nonzero(v[0]) + np.count_nonzero(v[1:] != v[:-1])
            self.partial[name] += int(count)*outputs


def kind(p):
    return p.split('attention.attn.')[-1] if 'attention.attn.' in p else p.split('.')[-2]


class Weight:
    """Count operands delivered to @ rather than trusting counters in the candidate."""
    __array_priority__ = 10000

    def __init__(self, value, name, ledger):
        self.value, self.name, self.ledger = value, name, ledger

    @property
    def T(self):
        return self

    def __rmatmul__(self, x):
        require(x.ndim == 2 and x.shape[1] == self.value.shape[1], self.name)
        self.ledger.record(self.name, len(x), self.value.size)
        return x @ self.value.T


def audit(panel, mapping, coef, w):
    packets = list(batches(panel, mapping, w))
    states = packets
    ref, opt = Ledger(), Ledger()
    dense = core.dense
    for layer in range(4, 12):
        operands, sizes = {}, {}

        def count(x, checkpoint, name):
            tag = kind(name)
            used = x[:, 1:] if layer == 11 and tag not in ('k', 'v') else x
            operands.setdefault(tag, []).append(used.reshape(-1, x.shape[-1]).copy())
            sizes[tag] = len(checkpoint[name+'.bias'])
            return dense(x, checkpoint, name)

        with patch.object(core, 'dense', count):
            states = [core.block(w, x, layer) for x in states]
        require(set(operands) == {'q','k','v','o','intermediate','output'}, 'dense ledger')
        for tag, mats in operands.items():
            ref.grant(tag, mats, sizes[tag])
        print('audited layer', layer, file=sys.stderr, flush=True)
    wrapped = {p: Weight(v, kind(p[:-7]), opt) if p.endswith('.weight') and v.ndim == 2
               and p.startswith('encoder.layer.') else v for p,v in w.items()}
    y = [receive(core, wrapped, x) for x in packets]
    error = max(float(abs(a - b[:, 1]).max()) for a,b in zip(y, states))
    require(error <= 1e-10, 'instrumented states')
    require(opt.rows['k'] == 18*len(panel) and ref.rows['k'] == 32*len(panel), 'key operands')
    require(all(opt.rows[tag] == ref.rows[tag] for tag in ref.rows if tag != 'k'), 'other projections')
    return dict(inputs=sha256(panel.tobytes()).hexdigest(), state_max_abs=error,
                rows_sliced=ref.rows, rows_candidate=opt.rows, sliced=ref.dense, unlimited=ref.keys,
                scalar_oracle=ref.partial, candidate=opt.dense,
                saved_vs_row=sum(ref.keys.values())-sum(opt.dense.values()),
                saved_vs_scalar=sum(ref.partial.values())-sum(opt.dense.values()))


if __name__ == '__main__':
    data, mapping, coef, w = load(*map(Path, sys.argv[1:]))
    second = data[:128].copy()
    second[:, 32:] = np.roll(second[:, 32:], (-1, 1), axis=(0, 1))
    print(json.dumps(dict(primary=audit(data, mapping, coef, w),
                          recombined=audit(second, mapping, coef, w)), sort_keys=True, indent=2))
