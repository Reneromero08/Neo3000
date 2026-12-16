"""Offline opened-data audit of the MPNet key difference kernel."""
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
from time import perf_counter

import numpy as np

from delta import receive, score

H = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(H/'paired'), str(H/'receiver'), str(H/'guarded'), str(H)]
import continuation as core
import custody
import minilm
import mpnet
from continuation import require

LAB = custody.LAB
MAP = 'neo-jdonor-20261215-map.npz'
READOUT = 'neo-guarded-j-20261215-parameters.npz'
PACKET = '11d160605db5aef936cfd750b0b2314bafb9b644cf958718065c4ab04f0bc3b6'


def pin(path, digest):
    require(sha256(path.read_bytes()).hexdigest() == digest, path)
    return path


def load(folder, weights):
    pin(Path(core.__file__), custody.runner.CORE)
    tape = json.loads(custody.path('opening.json').read_bytes())
    with np.load(custody.path('taps.npz'), allow_pickle=False) as t:
        blob = custody.arrange(t, t['terminal'], bytes.fromhex(tape['probe']))[0]['neural']
    require(sha256(blob).hexdigest() == PACKET, 'original inputs')
    data = np.frombuffer(blob, '<f8').reshape(3072, 48)[:1024]
    align = json.loads((LAB/'neo-jdonor-20261215-alignment.json').read_bytes())
    params = json.loads((LAB/'neo-guarded-j-20261215-calibration.json').read_bytes())
    with np.load(pin(folder/MAP, align['mapping']), allow_pickle=False) as f:
        mapping = dict(f)
    with np.load(pin(folder/READOUT, params['parameters']), allow_pickle=False) as f:
        coef = f['Dw']
    require(sha256(coef.tobytes()).hexdigest() == params['arrays']['Dw'], 'readout')
    require(mpnet.SHA == align['mpnet']['model'], 'checkpoint')
    old = minilm.CHECKPOINT
    try:
        minilm.CHECKPOINT = mpnet.SHA
        w = minilm.weights(weights)
    finally:
        minilm.CHECKPOINT = old
    for a in [*mapping.values(), coef, *w.values()]:
        a.setflags(write=False)
    return data, mapping, coef, w


def batches(panel, mapping, w):
    camera = np.random.default_rng(169730).normal(0, .04, (16, 768))
    for x in np.split(panel, len(panel)//16):
        h = core.lift(x[:, :32], mapping)
        q = core.query(w, lambda v: (v@camera).astype('<f4'), x[:, 32:])
        yield core.pair(h, q)


class Traffic:
    """Count matrix rows actually issued. Unlimited cache keys on reference only."""
    def __init__(self):
        self.seen = {i:set() for i in range(4, 12)}
        self.rows = {i:0 for i in self.seen}

    def __call__(self, i, x):
        self.rows[i] += len(x)
        self.seen[i].update(sha256(a.tobytes()).digest() for a in x)


def original(w, x, traffic):
    for i in range(4, 12):
        traffic(i, x.reshape(-1, 768))
        x = core.block(w, x, i)
    return x


def controls(w, packet, coef, ref):
    bad = receive(core, w, packet, wrong=True)
    cut = receive(core, w, packet, cut=True)
    golden = core.finish(w, packet, True)[:, 1]
    recover = receive(core, w, packet)
    y = score(core, ref, coef)
    return dict(wrong_key_changed=int(np.sum(abs(score(core, bad, coef)-y) > 1.e-8)),
                cut_changed=int(np.sum(abs(score(core, cut, coef)-y) > 1.e-8)),
                cut_max_abs=float(abs(cut-golden).max()),
                restored_bitwise=ref.tobytes() == recover.tobytes())


def measure(panel, mapping, coef, w, saved=None):
    # Never supply output observations to the kernel. Capture dense oracle
    # costs before running the alternative. Both arms see the exact same inputs.
    inputs = list(batches(panel, mapping, w))
    base, opt = Traffic(), Traffic()
    target = [original(w, x, base) for x in inputs]
    gold = np.concatenate([core.read(x, coef) for x in target])
    expected = np.vstack([x[:, 1] for x in target])
    digest = lambda a: sha256(a.tobytes()).hexdigest()
    result = dict(inputs=digest(panel), rows=len(panel), dense_scores=digest(gold))
    if saved is not None:
        result['archive_score_max_abs'] = float(abs(gold - saved).max())
    times = [[], []]
    live, sliced = [], []
    for i, packet in enumerate(inputs):
        # Alternate order. Exclude telemetry from both timed kernels.
        for j in (i % 2, 1 - i % 2):
            start = perf_counter()
            y = receive(core, w, packet, delta=bool(j))
            times[j].append(perf_counter()-start)
            (sliced, live)[j].append(y)
        observed = receive(core, w, packet, observe=opt)
        require(observed.tobytes() == live[-1].tobytes(), 'instrumentation drift')
        if i % 8 == 7:
            print('completed', i+1, 'of', len(inputs), file=sys.stderr, flush=True)
    pred = np.concatenate([score(core, v, coef) for v in live])
    alt = np.vstack(live)
    err = abs(gold-pred)
    full = sum(base.rows.values())
    best = sum(map(len, base.seen.values()))
    issued = sum(opt.rows.values())
    result.update(key_rows=dict(dense=full, unlimited=best, delta=issued,
                  unique_by_layer=[len(rows) for rows in base.seen.values()],
                  issued_by_layer=list(opt.rows.values())),
                  macs_saved_vs_cache=(best-issued)*768**2,
                  seconds_sliced=times[0], seconds_delta=times[1],
                  delta_scores=digest(pred), score_max_abs=float(err.max()),
                  score_min_margin=float(abs(gold).min()),
                  score_bit_changes=int(np.sum(gold.view('u8') != pred.view('u8'))),
                  sliced_max_abs=float(abs(np.vstack(sliced)-expected).max()),
                  state_max_abs=float(abs(alt-expected).max()),
                  sign_changes=int(np.sum(np.signbit(gold) != np.signbit(pred))),
                  binary32_changes=int(np.sum(gold.astype('f4').view('u4') != pred.astype('f4').view('u4'))),
                  controls=controls(w, inputs[0], coef, live[0]))
    c = result['controls']
    result['passed'] = bool(result['state_max_abs'] <= 1e-10 and result['sliced_max_abs'] <= 1e-10
        and result.get('archive_score_max_abs', 0.) <= 1e-8 and err.max() <= 1e-8
        and result['sign_changes'] == result['binary32_changes'] == 0 and issued < best
        and c['cut_max_abs'] <= 1e-10 and c['wrong_key_changed'] and c['cut_changed'] and c['restored_bitwise'])
    return result


def run(folder, weights):
    require(os.environ.get('OPENBLAS_NUM_THREADS') == '1', 'use one BLAS thread')
    data, mapping, coef, w = load(folder, weights)
    secondary = data[:128].copy()
    secondary[:, 32:] = np.roll(secondary[:, 32:], (-1, 1), axis=(0, 1))
    require(len(set(map(bytes, secondary)) & set(map(bytes, data))) == 0, 'overlap')
    with np.load(pin(custody.path('neural-out.npz'),
                 '68609243f3db740851f5d3c5fdaa80683786cab751e3edde480c6a5483202a9b')) as f:
        saved = f['score'][:len(data)]
    return dict(checkpoint=mpnet.SHA, packet=PACKET, numpy=np.__version__,
                primary=measure(data, mapping, coef, w, saved),
                recombined=measure(secondary, mapping, coef, w))


if __name__ == '__main__':
    report = run(*map(Path, sys.argv[1:]))
    print(json.dumps(report, sort_keys=True, indent=2, allow_nan=False))
    sys.exit(0 if report['primary']['passed'] and report['recombined']['passed'] else 1)
