"""Public replay only. Generate worlds and score labels outside the readers."""
from hashlib import sha256
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[5]
CAPTURE = ROOT / 'lab/neo-infinity-swap-184-relay.npz'
DIGEST = '4c31fad6c99cfae9904f56bf85e63ca6d0a60dcb81d2a3b4b84fa5c11bb766a4'
WIDTHS = (8, 16, 32, 64)
REPEATS = 12
NOISE = .025


def require(test, reason):
    if not test:
        raise ValueError(reason)


def pool():
    require(sha256(CAPTURE.read_bytes()).hexdigest() == DIGEST, 'capture hash')
    with np.load(CAPTURE, allow_pickle=False) as data:
        x = data['in'].reshape(256, 32)
    require(x.dtype == '<f8' and np.isfinite(x).all(), 'precision')
    gap = min(float(np.linalg.norm(x[i+1:] - key, axis=1).min())
              for i, key in enumerate(x[:-1]))
    # Every Q6 centroid is within sqrt(32)/100. Every admissible query
    # stays strictly on the correct side even if both centers are rounded.
    require(np.abs(x).max() <= .62 and gap > 2*(NOISE + np.sqrt(32)/100), 'Q6 margin')
    require(gap > .14 + NOISE and np.linalg.norm(x, axis=1).min() > .14, 'reader margin')
    return x, gap


def worlds(x):
    for n in WIDTHS:
        for replica in range(REPEATS):
            rng = np.random.default_rng([185, n, replica])
            keys = x[rng.choice(len(x), n, replace=False)]
            # Two designated chains for matched interventions. All vertices
            # are also starts. Include a self loop and a two-cycle.
            edge = rng.integers(n, size=n)
            edge[:8] = [1, 2, 0, 4, 5, 5, 7, 6]
            order = rng.permutation(n)
            stream = np.ascontiguousarray(np.stack((keys, keys[edge]), axis=1)[order])
            yield keys, edge, order, stream, rng


def questions(keys, rng):
    # Pairs share one ambiguous start. The late continuous offset selects
    # which observation to resolve, never an operation or successor.
    pairing = np.arange(len(keys)) ^ 1
    pairing[:4] = [3, 2, 1, 0]
    anchors = .5*(keys + keys[pairing])
    noise = rng.normal(size=keys.shape)
    late = keys - anchors + NOISE*noise/np.linalg.norm(noise, axis=1)[:, None]
    return anchors, late


def exact(left, right):
    return left.shape == right.shape and left.dtype == right.dtype and left.tobytes() == right.tobytes()
