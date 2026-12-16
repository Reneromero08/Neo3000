"""Independent offline replay of the public CatCAS response panel."""
import json
from pathlib import Path
import sys
import numpy as np

from neo_secant import (N, M, WIDTH, SCALE, WORKER, MODEL, MOD, REFERENCE, digest,
                        amplitudes, need, points, predict, predictions, word)

LAB = Path(__file__).resolve().parents[1]/'lab'


def ulp(x):
    # Larger adjacent spacing, including the zero and normal boundaries.
    return 1 << max(0, ((int(np.float32(x).view('u4')) >> 23) & 255) - 1)


def obstruction(rows):
    """Rows are observed outputs along one line, including base at index 0.

    Select columns in float64. The proof below only uses integer inequalities.
    For each observation allow an independent +/- one FP32 ULP displacement.
    """
    y = rows.astype(float)
    d = y[1:] - y[:1]
    residual = d.copy()
    cols = []
    for _ in range(len(d)):
        j = int((residual**2).sum(0).argmax())
        norm = np.linalg.norm(residual[:, j])
        if norm == 0 or j in cols:
            return None
        v = residual[:,j] / norm
        residual -= np.outer(v, v @ residual)
        cols.append(j)
    try:
        approx = np.linalg.inv(d[:,cols])
    except np.linalg.LinAlgError:
        return None
    if not np.isfinite(approx).all():
        return None
    w = [[round(float(x)*(1 << 60)) for x in row] for row in approx]
    unit = 1 << (149+60)
    c = [[word(r[j])-word(rows[0,j]) for j in cols] for r in rows[1:]]
    e = [[ulp(r[j])+ulp(rows[0,j]) for j in cols] for r in rows[1:]]
    bound = 0
    for i, weights in enumerate(w):
        total = 0
        for j in range(len(cols)):
            a = sum(b*r[j] for b,r in zip(weights,c))
            b = sum(abs(b)*r[j] for b,r in zip(weights,e))
            total += abs((unit if i==j else 0)-a) + b
        bound = max(bound,total)
    if bound >= unit:
        return None
    return dict(rank=len(cols), columns=cols, norm_upper=bound/unit)


def parse(data):
    size = WIDTH*4
    n = size*N*2
    h = np.frombuffer(data[:n], '<f4').reshape(N,2,WIDTH)
    seed, seal = data[n:n+32], data[n+32:n+64]
    start = n+64
    end = start+size*N*M
    oracle = np.frombuffer(data[start:end], '<f4').reshape(N,M,WIDTH)
    meta = json.loads(data[end:])
    need(meta['model']==MODEL and meta['worker']==WORKER and
         meta['reference']==REFERENCE and meta['calls']==7+N*(M+2), 'source')
    need(np.isfinite(h).all() and np.isfinite(oracle).all(), 'nonfinite')
    need(digest(h.tobytes())==meta['anchors'] and digest(oracle.tobytes())==meta['oracle'],
         'output integrity')
    need(meta['events']['oom']==meta['events']['oom_kill']==0 and
         0 < meta['peak'] <= 5*2**30, 'resource')
    t = amplitudes(seed)
    y = predictions(h,t)
    need(digest(y.tobytes())==seal.hex(),'prediction seal')
    return meta,h,t,y,oracle


def score(y, oracle):
    err = y.astype(float) - oracle
    rel = np.linalg.norm(err, axis=-1)/np.linalg.norm(oracle.astype(float),axis=-1)
    eq = y.view('<u4') == oracle.view('<u4')
    return dict(exact_rows=int(eq.all(-1).sum()), exact_words=int(eq.sum()),
                max_abs=float(abs(err).max()), median_relative=float(np.median(rel)),
                worst_relative=float(rel.max()), best_relative=float(rel.min()))


def audit(data):
    meta,h,t,y,oracle = parse(data)
    times = np.column_stack([np.zeros(N,int), np.full(N,SCALE), t])
    x = points(times)
    need(len(np.unique(x.reshape(-1,WIDTH),axis=0))==N*(M+2),'cache hit')
    wrong,mute,plain = [np.empty_like(y) for _ in range(3)]
    restored = 0
    for i, (a,b) in enumerate(h):
        for j,k in enumerate(t[i]):
            k = int(k)
            plain[i,j] = predict(a,b,k)
            for initial in (0, MOD-1, MOD//3):
                cell = [initial]
                mute[i,j] = predict(a,b,k,cell,True)
                wrong[i,j] = predict(a,h[(i+1)%N,1],k,cell)
                rescue = predict(a,b,k,cell)
                need(cell[0]==initial and rescue.tobytes()==y[i,j].tobytes(), 'restore')
                restored += 1
    need(plain.tobytes()==y.tobytes(),'ordinary equivalent')
    need(np.array_equal(mute,np.broadcast_to(h[:,:1],y.shape)), 'mute')
    nearest = h[np.arange(N)[:,None], (2*t>SCALE).astype(int)]
    def changed(a,b):
        return int((a.view('<u4')!=b.view('<u4')).any(-1).sum())
    target = np.concatenate([h,oracle],axis=1)
    checks = [obstruction(rows) for rows in target]
    return dict(receipt=digest(data), contact=meta, interior=t.tolist(),
                primary=score(y,oracle), nearest=score(nearest,oracle),
                disabled=score(mute,oracle), wrong=score(wrong,oracle),
                wrong_changes=changed(y,wrong), mute_changes=changed(y,mute),
                ordinary_changes=changed(y,plain), restored_groups=restored,
                certificates=checks, credit=0, distinct_inputs=N*(M+2))


if __name__ == '__main__':
    obj = audit((LAB/'neo-secant-v1.bin').read_bytes())
    print(json.dumps(obj,indent=2,sort_keys=True,allow_nan=False))
