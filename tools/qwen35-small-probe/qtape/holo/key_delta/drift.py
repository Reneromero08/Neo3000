"""Post hoc localization on the single worst cross-platform batch. No refitting."""
from pathlib import Path
import json
import sys
import numpy as np
from study import batches, core, custody, load, receive, score, sha256


def diagnostic(folder, weights):
    rows, mapping, coef, w = load(folder, weights)
    packet, = batches(rows[320:336], mapping, w)
    ref = core.finish(w, packet)
    raw = core.read(ref, coef)
    changed = score(core, receive(core, w, packet), coef)
    with np.load(custody.path('neural-out.npz')) as f:
        saved = f['score'][320:336]
        states = f['states'][320:336]
    libs = sorted({line.split()[-1] for line in Path('/proc/self/maps').read_text().splitlines()
                   if '/libblas.so' in line})
    result = dict(numpy=np.__version__, blas=[Path(p).parent.name for p in libs],
                  blas_sha=[sha256(Path(p).read_bytes()).hexdigest() for p in libs],
                  input=sha256(packet.tobytes()).hexdigest(),
                  matches=int((custody.runner.fingerprint(ref)==states).all(axis=1).sum()))
    for name, y in [('dense',raw), ('candidate',changed)]:
        diff = np.abs(y - saved)
        result[name] = dict(peak_abs=float(diff.max()), worst=320+int(np.argmax(diff)),
                            above_limit=int(sum(diff > 1e-8)), delta_323=float(y[3]-saved[3]))
    return result


if __name__ == '__main__':
    print(json.dumps(diagnostic(*map(Path, sys.argv[1:])), allow_nan=False))
