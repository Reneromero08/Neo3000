"""Use an existing public alignment backwards in a frozen MPNet continuation.

This module takes numerical arrays only. No lookup, supervised fit, answers,
tokenizer, packet metadata or access to training labels is needed.
"""
import math

import numpy as np


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def finite(x, shape):
    require(x.shape == shape and x.dtype == np.float64 and np.isfinite(x).all(),
            "invalid shape, precision or value")
    return x


def lift(j, p):
    """Minimal centered norm inverse, unique within the public PCA subspace."""
    finite(j, (len(j), 32))
    a = finite(p["basis"], (768, 32))
    r = finite(p["emit"], (32, 32))
    c = finite(p["center"], (768,))
    m = finite(p["mean"], (32,))
    g = float(p["gain"])
    require(math.isfinite(g) and g > 0, "gain")
    back = r.T / (g * g)
    require(np.max(abs(a.T @ a - np.eye(32))) < 1.e-10 and
            np.max(abs(r @ back - np.eye(32))) < 1.e-10, "geometry")
    return finite(((j - m) @ back) @ a.T + c, (len(j), 768))


def dense(x, w, name):
    flat = x.reshape(-1, x.shape[-1])
    return (flat @ w[name + ".weight"].T + w[name + ".bias"]).reshape(*x.shape[:-1], -1)


def norm(x, w, name):
    v = x - x.mean(-1, keepdims=True)
    return v / np.sqrt(np.mean(v * v, axis=-1, keepdims=True) + 1.e-5) * w[name + ".weight"] + w[name + ".bias"]


def block(w, x, layer, cut=False):
    """Singleton prefix or two-slot continuation with exact binary softmax."""
    n, length, width = x.shape
    finite(x, (n, length, 768))
    require(length in (1, 2) and 0 <= layer < 12 and (not cut or length == 2), "layer geometry")
    prefix = f"encoder.layer.{layer}."
    att = prefix + "attention.attn."
    v = dense(x, w, att + "v")
    if length == 2:
        q, k = [dense(x, w, att + name).reshape(n, 2, 12, 64) for name in "qk"]
        v = v.reshape(n, 2, 12, 64)
        # At the first position, the second key is one step to the right
        # (bucket 17). At the second, the first key is in bucket 1.
        bias = w["encoder.relative_attention_bias.weight"].astype(float)
        odds = (q * (k[:, 0:1] - k[:, 1:2])).sum(-1) / 8.
        odds += np.stack((bias[0] - bias[17], bias[1] - bias[0]))
        first = np.exp(-np.logaddexp(0., -odds))[..., None]
        if cut:
            first[:, 1] = 0.
        v = (first * v[:, 0:1] + (1. - first) * v[:, 1:2]).reshape(n, 2, width)
    y = norm(x + dense(v, w, att + "o"), w, prefix + "attention.LayerNorm")
    z = dense(y, w, prefix + "intermediate.dense")
    cdf = np.fromiter(map(math.erfc, (-z / math.sqrt(2.)).flat), float, count=z.size)
    y = norm(y + dense(z * .5 * cdf.reshape(z.shape), w, prefix + "output.dense"),
             w, prefix + "output.LayerNorm")
    return finite(y, x.shape)


def prefix(w, raw, slot):
    require(slot in (0, 1) and raw.ndim == 2 and raw.shape[1] == 768 and
            raw.dtype == np.float32 and np.isfinite(raw).all(), "camera input")
    x = raw.astype(float) + w["embeddings.position_embeddings.weight"][slot + 2]
    x = norm(x, w, "embeddings.LayerNorm")[:, None, :]
    for i in range(4):
        x = block(w, x, i)
    return x[:, 0]


def query(w, sensor, q):
    """Prepare signed queries at the second position with no message access."""
    finite(q, (len(q), 16))
    raw = sensor(1.5 * q)
    return prefix(w, np.stack((raw, -raw), 1).reshape(-1, 768), 1)


def pair(h, probe):
    finite(h, (len(h), 768))
    finite(probe, (2 * len(h), 768))
    return np.stack((np.repeat(h, 2, axis=0), probe), axis=1)


def finish(w, states, cut=False):
    finite(states, (len(states), 2, 768))
    for i in range(4, 12):
        states = block(w, states, i, cut)
    return states


def read(states, coef):
    finite(states, (len(states), 2, 768))
    finite(coef, (768,))
    require(len(states) % 2 == 0, "orientation")
    diff = .5 * (states[::2, 1] - states[1::2, 1])
    return finite(diff @ coef, (len(states) // 2,))
