"""Offline, post-opening falsifier of the 184 dependence criterion.

No service, guest, remote model, new seed, challenge, or score selection.
Read only the opened coordinates, private operands and published snapshots.
"""
import json
import sys
from hashlib import sha256
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools/qwen35-small-probe/qtape/holo/swap184'))
import study184 as study
import score183
from score184 import ALPHA

RESULT = '03508f551363a661da139cf3c86140dec64f02201ba77d0d8354ed44f7504984'


def need(condition, explanation):
    if not condition:
        raise ValueError(explanation)


def arithmetic(message, private):
    """Recipient replacement with the same public laws, independently implemented.

    D and B are the scorer's shift and reversal labels. No model identity
    enters the function. A missing input contributes zero on that edge.
    """
    zero = np.zeros_like(message)
    steps = {
        'D': lambda v: (np.roll(v, 3, axis=1) + private[:, 0].reshape(-1, 16)) / np.sqrt(2.),
        'B': lambda v: (v[:, ::-1] + private[:, 1].reshape(-1, 16)) / np.sqrt(2.),
    }
    out = {}
    for p, k in ('DB', 'BD'):
        first, second = steps[p], steps[k]
        mid = first(message)
        out[p+'bridge'] = mid.reshape(32, 8, 16)
        out[p+'mutation'] = second(mid[np.arange(len(mid)) ^ 1])
        out[p+'answer'] = np.stack([
            second(mid), second(first(zero)), second(zero)
        ]).reshape(3, 32, 8, 16).swapaxes(0, 1)
    return out


def evaluate(truth, private, message, comparator):
    # Comparator enters scoring only. Do not give the decoded-input
    # comparator an artificial handicap when testing raw transport.
    rows = score183.relay(truth, private, dict(arithmetic(message, private), z=comparator),
                          ideal=np.array_equal(truth, comparator))
    out = {}
    for label, row in rows.items():
        live = row['table']['live']
        tests = row['tests']
        controls = [t for name, t in tests.items() if name != 'arithmetic']
        passes = all(t['gain'] >= .1 and t['p'] < ALPHA for t in controls)
        out[label] = dict(mse=live['mse'], ranks=live['rank'],
                          dependence=passes and min(live['rank']) >= .60,
                          savings_vs_private=tests['private']['gain'],
                          worst_control_p=max(t['p'] for t in controls),
                          reference_mse=row['table']['arithmetic']['mse'])
    return out


def host_roundtrip(message):
    """Feed the released callbacks from host tables, without emulating a guest.

    This uses only the scheduled words and fixed lane order. It tests
    identifiability of the returned payload, never a restoration receipt.
    """
    wire = study.audit.wire
    parts = []
    for half in wire.split(message):
        _, keys, _, first, tables, callback = wire.lease(half, parts.append)
        for table in tables:
            need(np.array_equal(callback(first), keys[1:9]), 'nonconstant address')
            need(np.array_equal(callback(table[1:9, :16]), keys[[0]*8]), 'unexpected routing')
            need(np.array_equal(callback(np.zeros_like(first)), keys[[0]*8]), 'nonzero terminal')
    return wire.join(parts)


def reproduce():
    need(sha256(study.file('result.json').read_bytes()).hexdigest() == RESULT, '184 result drift')
    result = study.meta('result')
    for name, digest in result['hashes'].items():
        need(sha256(study.file(name).read_bytes()).hexdigest() == digest, name)
    raw = study.cues()[:256]
    truth = raw.astype(float) / 524288.
    private = study.private()
    records = study.audit.data('relay')
    other = study.audit.data('swap-relay')
    for name in ('in', 'z'):
        need(np.array_equal(records[name], other[name]), name)
    frames = 0
    for capture in (records, other):
        for name in ('in', 'Dbridge', 'Bbridge', 'Daltered', 'Baltered'):
            for row in capture[name]:
                need(host_roundtrip(row).tobytes() == row.tobytes(), 'transfer mismatch')
                frames += 1
    need(frames == 320, 'incomplete transfers')
    z = records['z'].reshape(-1, 16)
    same = evaluate(truth, private, z, z)
    # Send the original input through an ordinary byte buffer. Different
    # end-to-end budget question, never a same-z arithmetic challenger.
    decoded = np.frombuffer(raw.tobytes(), dtype='<i4').reshape(raw.shape) / 524288.
    direct = evaluate(truth, private, decoded, decoded)
    negative = evaluate(truth, private, np.zeros_like(z), z)
    for order in ('DB', 'BD'):
        need(same[order]['dependence'] and direct[order]['dependence'], 'expected counterexample')
        need(not negative[order]['dependence'], 'zero message passed')
        need(same[order]['mse'] == same[order]['reference_mse'], 'same-z baseline differs')
        need(direct[order]['mse'] == direct[order]['reference_mse'] == 0, 'raw baseline differs')
        for arm in result['relays'].values():
            need(abs(arm['table']['arithmetic']['mse'] - same[order]['mse']) < 1.e-12, 'baseline')
    return dict(interpretation='Dependence alone cannot distinguish an arithmetic recipient.',
                result=RESULT, host_reproduced_frames=frames,
                raw_bytes_per_subject=raw[0].nbytes,
                j_bytes_per_subject=records['in'][0, 0].nbytes,
                uncompressed_arrays_one_arm=sum(t.nbytes for t in records.values()),
                same_decoded_input=same, raw_buffer=direct, zero_message=negative)


if __name__ == '__main__':
    print(json.dumps(reproduce(), indent=2, allow_nan=False))
