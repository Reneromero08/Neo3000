"""Post hoc matched-cache check using the full signed query prefix."""
import json
from pathlib import Path
import sys
from unittest.mock import patch

import numpy as np

from cached import infer
from oracle import Ledger, Weight, kind
from study import load, core, require, custody, sha256


def measured(panel, mapping, coef, w, enabled):
    meter = Ledger()
    wrapped = {p: Weight(v, kind(p[:-7]), meter) if p.endswith('.weight') and v.ndim == 2
               and p.startswith('encoder.layer.') else v for p,v in w.items()}
    prefix = {}
    dense = core.dense

    def watch(x, weights, name):
        # The first four blocks are the signed singleton query calculation.
        if int(name.split('.')[2]) < 4 and not enabled:
            prefix.setdefault(name, []).append(x.reshape(-1,x.shape[-1]).copy())
        return dense(x, weights, name)

    stats = {}
    with patch.object(core, 'dense', watch):
        raw = infer(core, wrapped, mapping, coef, panel, delta=enabled, report=stats)
    stats.update(issued=meter.dense, total=sum(meter.dense.values()),
                 digest=sha256(raw.tobytes()).hexdigest())
    if not enabled:
        grant = Ledger()
        require(len(prefix) == 16, 'prefix projections')
        for name, rows in prefix.items():
            grant.grant(kind(name), rows, w[name+'.weight'].shape[0])
        stats.update(prefix_issued=sum(grant.dense.values()),
                     prefix_oracle=sum(grant.partial.values()))
    return stats, raw


def run(folder, weights):
    panel, mapping, coef, w = load(folder, weights)
    a, baseline = measured(panel, mapping, coef, w, False)
    b, optimized = measured(panel, mapping, coef, w, True)
    require(a['requests']==b['requests'] and a['queries']==b['queries'], 'different budget')
    with np.load(custody.path('neural-out.npz')) as archive:
        saved = archive['score'][:len(panel)]
    return dict(dense=a, delta=b, score_max_abs=float(abs(baseline-optimized).max()),
                archive_delta_max_abs=float(abs(optimized-saved).max()),
                bitwise_changes=int(sum(optimized.view('u8') != baseline.view('u8'))),
                binary32_changes=int(sum(optimized.astype('f4')!=baseline.astype('f4'))),
                sign_changes=int(sum(np.signbit(optimized)!=np.signbit(baseline))))


if __name__ == '__main__':
    print(json.dumps(run(*map(Path, sys.argv[1:])), indent=2, sort_keys=True, allow_nan=False))
