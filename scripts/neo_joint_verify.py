"""Offline proof and matched ordinary baseline. No model calls."""
import json
from pathlib import Path
from fractions import Fraction as Q

import numpy as np

from neo_joint import MODEL, WORKER, REF, SIZE, design, digest, forecast, cw06, require

DIR = Path(__file__).resolve().parents[1]/'lab'


def contrast(y):
    # Every sum of proper-subset terms vanishes under this signed contrast.
    # Grant even the full larger adjacent ULP for *every* rounded observation.
    signs = [(-1)**i.bit_count() for i in range(16)]
    gaps = np.nextafter(abs(y),np.float32(np.inf)) - abs(y)
    separated = 0
    worst = Q(0)
    witness = None
    for j in range(y.shape[1]):
        mixed = sum(s*Q(float(v)) for s,v in zip(signs,y[:,j]))
        radius = sum(Q(float(g)) for g in gaps[:,j])
        margin = abs(mixed) - radius
        separated += int(margin>0)
        if margin>worst:
            worst = margin
            witness = dict(index=j,contrast=str(mixed),radius=str(radius))
    return dict(separated=separated, witness=witness, absolute_floor=float(worst/16))


def audit(data):
    seed = data[:32]
    x,held = design(seed)
    cut = 32+60*SIZE
    prior,seal = data[32:cut],data[cut:cut+32]
    tests = data[cut+32:cut+32+4*SIZE]
    meta = json.loads(data[cut+32+4*SIZE:])
    require((meta['model'],meta['worker'],meta['ref'],meta['calls'])==(MODEL,WORKER,REF,71),'source')
    require(meta['target']==digest(tests) and meta['events']['oom']==0 and
            meta['events']['oom_kill']==0 and 0<meta['peak']<=5*2**30, 'receipt')
    direct = np.bitwise_xor.reduce(np.frombuffer(prior,'<u4').reshape(4,15,1024),axis=1)
    require(bytes.fromhex(digest(direct.tobytes()))==seal,'ordinary forecast mismatch')
    rows = []
    for i,h in enumerate(held):
        pack = prior[i*15*SIZE:(i+1)*15*SIZE]
        available = [j for j in range(16) if j!=h]
        history = {j:int.from_bytes(pack[l*SIZE:(l+1)*SIZE],'little')
                   for l,j in enumerate(available)}
        f = int.from_bytes(direct[i].tobytes(),'little')
        target = int.from_bytes(tests[i*SIZE:(i+1)*SIZE],'little')
        for owner in range(16):
            require(forecast(history,h,owner)==f,'catalytic divergence')
        # Positive control with the answer explicitly supplied. Never score this.
        table = dict(history)
        table[h] = target
        for owner in range(16):
            for q in range(16):
                require(cw06(table.__getitem__,q,owner)==table[q],'table control')
        cube = np.frombuffer(b''.join(table[k].to_bytes(SIZE,'little') for k in range(16)),
                             '<f4').reshape(16,1024)
        require(np.isfinite(cube).all(),'nonfinite reference')
        error_bits = direct[i]^cube[h].view('<u4')
        invalid = int(np.count_nonzero((direct[i]&0x7f800000)==0x7f800000))
        correction = f^target
        wrong = int.from_bytes(tests[((i+1)%4)*SIZE:((i+1)%4+1)*SIZE],'little')
        other = int.from_bytes(direct[(i+1)%4].tobytes(),'little')^wrong
        require((correction^f)==target, 'rescue')
        rows.append(dict(held=h, missing_bits=correction.bit_count(),
                         invalid_forecast_words=invalid, exact_words=int((error_bits==0).sum()),
                         exact=target==f, wrong_correction_exact=(f^other)==target,
                         target_within_priors=target in history.values(),
                         real=contrast(cube)))
    return dict(panel=digest(data), input_sha256=digest(x.tobytes()), seal=seal.hex(),
                contact=meta, scenes=rows, table_replays=4*16*16, owner_replays=4*16,
                matched_ordinary=4, verified_catalytic_omissions=0)


if __name__=='__main__':
    print(json.dumps(audit((DIR/'neo-joint-v1.bin').read_bytes()),sort_keys=True,
                     indent=2,allow_nan=False))
