"""Six frozen MiniLM blocks, one continuous position, evaluation mode.

No token lookup. The fast path uses softmax([qk]) = [1]. A separate
reference explicitly splits into heads and evaluates all Q/K/V projections.
"""
import hashlib
import json
import math
from pathlib import Path

import numpy as np

CHECKPOINT = "53aa51172d142c89d9012cce15ae4d6cc0ca6895895114379cacb4fab128d9db"


def weights(path):
    path = Path(path)
    with path.open("rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() != CHECKPOINT:
            raise ValueError("wrong encoder")
    with path.open("rb") as f:
        n = int.from_bytes(f.read(8), "little")
        header = json.loads(f.read(n))
    result = {}
    for key, desc in header.items():
        if key in ("__metadata__", "embeddings.position_ids", "embeddings.word_embeddings.weight"):
            continue
        start, end = desc["data_offsets"]
        shape = tuple(desc["shape"])
        if desc["dtype"] != "F32" or math.prod(shape)*4 != end-start:
            raise ValueError(key)
        result[key] = np.memmap(path, mode="r", offset=8+n+start, shape=shape, dtype="<f4")
    return result


def norm(w, prefix, x):
    u = x-x.mean(axis=1, keepdims=True)
    u /= np.sqrt(np.mean(u*u, axis=1, keepdims=True)+1e-12)
    return u*w[prefix+".weight"] + w[prefix+".bias"]


def dense(w, prefix, x):
    return (x @ w[prefix+".weight"].T) + w[prefix+".bias"]


def encode(w, rows):
    x = np.asarray(rows, dtype=np.float32)
    if x.ndim != 2 or x.shape[1] != 384 or not np.isfinite(x).all():
        raise ValueError("continuous observation")
    x = norm(w, "embeddings.LayerNorm", x + w["embeddings.token_type_embeddings.weight"][0]
             + w["embeddings.position_embeddings.weight"][0])
    for level in range(6):
        p = f"encoder.layer.{level}."
        v = dense(w, p+"attention.self.value", x)
        x = norm(w, p+"attention.output.LayerNorm", x+dense(w, p+"attention.output.dense", v))
        a = dense(w, p+"intermediate.dense", x)
        erf = np.fromiter(map(math.erf, (a/np.sqrt(2.)).flat), dtype=np.float32, count=a.size)
        h = .5*a*(1+erf.reshape(a.shape))
        x = norm(w, p+"output.LayerNorm", x+dense(w, p+"output.dense", h))
    if not np.isfinite(x).all():
        raise ValueError("nonfinite receiver")
    return x.astype(float)


def reference(w, row):
    # Float64 single-sample calculation independent of the batch routines.
    def linear(key, value):
        return w[key+".weight"].astype(float).dot(value) + w[key+".bias"]

    def layer(key, value):
        centered = value - sum(value)/384
        return w[key+".bias"] + w[key+".weight"]*centered/math.sqrt(
            sum(centered**2)/384 + 1e-12)

    x = np.asarray(row, dtype=np.float32).astype(float)
    x = layer("embeddings.LayerNorm", x+w["embeddings.position_embeddings.weight"][0]
              + w["embeddings.token_type_embeddings.weight"][0])
    for depth in range(6):
        p = f"encoder.layer.{depth}."
        q, k, v = (linear(p+"attention.self."+name, x).reshape(12, 1, 32)
                   for name in ("query", "key", "value"))
        s = (q @ k.transpose(0, 2, 1))/math.sqrt(32)
        a = np.exp(s-s.max(axis=-1, keepdims=True))
        context = ((a/a.sum(axis=2, keepdims=True)) @ v).ravel()
        x = layer(p+"attention.output.LayerNorm", x+linear(p+"attention.output.dense", context))
        t = linear(p+"intermediate.dense", x)
        act = np.array([z*.5*math.erfc(-z/math.sqrt(2)) for z in t])
        x = layer(p+"output.LayerNorm", x+linear(p+"output.dense", act))
    return x


def conformance(w):
    x = np.random.default_rng(83763).normal(0, .04, (4, 384))
    y = encode(w, x)
    ref = np.stack([reference(w, z) for z in x])
    delta = np.abs(y-ref)
    if not np.isfinite(delta).all() or delta.max() > 3e-4:
        raise ValueError("reference disagreement")
    return dict(maximum=float(delta.max()), rms=float(np.sqrt(np.mean(delta*delta))),
                reference="FP64 full 12-head single-position", rows=len(x))
