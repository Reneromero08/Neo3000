"""Continuous-input, evaluation-only MPNet encoder. No vocabulary, pooling or text."""
import math

import numpy as np

SHA = "78c0197b6159d92658e319bc1d72e4c73a9a03dd03815e70e555c5ef05615658"
D = 768
LEVELS = 12


def positions(t):
    if t not in (1, 2):
        raise ValueError("one object and at most one query")
    # For these lengths every relative distance is in the exact bucket range.
    delta = np.arange(t)[None, :] - np.arange(t)[:, None]
    return np.arange(2, 2+t), np.abs(delta)+16*(delta > 0)


def norm(w, p, x):
    y = x-x.mean(-1, keepdims=True)
    v = (y*y).mean(-1, keepdims=True)
    return (y/np.sqrt(v+np.float32(1e-5)))*w[p+".weight"]+w[p+".bias"]


def dense(w, p, x):
    flat = x.reshape(-1, x.shape[-1])
    z = flat @ w[p+".weight"].T+w[p+".bias"]
    return z.reshape(*x.shape[:-1], -1)


def embed(w, x):
    idx, _ = positions(x.shape[1])
    return norm(w, "embeddings.LayerNorm", x.astype("<f4")+w["embeddings.position_embeddings.weight"][idx])


def blocks(w, x, start=0, stop=LEVELS, cut_edge=False):
    n, t, width = x.shape
    if not (width == D and 0 <= start <= stop <= LEVELS and (not cut_edge or t == 2)):
        raise ValueError("MPNet dimensions")
    _, rel = positions(t)
    bias = w["encoder.relative_attention_bias.weight"][rel].transpose(2, 0, 1)
    for layer in range(start, stop):
        p = f"encoder.layer.{layer}."
        att = p+"attention.attn."
        if t == 1:
            mix = dense(w, att+"v", x)
        else:
            q, k, v = (dense(w, att+name, x).reshape(n,t,12,64).transpose(0,2,1,3)
                       for name in ("q","k","v"))
            scores = (q @ k.swapaxes(-1,-2))/np.float32(8)+bias
            if cut_edge:
                scores[:,:,1,0] = -np.inf
            prob = np.exp(scores-scores.max(-1,keepdims=True))
            mix = ((prob/prob.sum(-1,keepdims=True)) @ v).transpose(0,2,1,3).reshape(x.shape)
        y = norm(w, p+"attention.LayerNorm", x+dense(w, att+"o", mix))
        h = dense(w, p+"intermediate.dense", y)
        erf = np.fromiter(map(math.erf, (h/np.float32(math.sqrt(2))).flat),
                          dtype=np.float32, count=h.size).reshape(h.shape)
        x = norm(w, p+"output.LayerNorm", y+dense(w, p+"output.dense", h*.5*(1+erf)))
    if not np.isfinite(x).all():
        raise ValueError("nonfinite MPNet output")
    return x


def independent(w, inputs):
    """Separate float64 row/head reference with the 2-position logistic identity."""
    def linear(key, v):
        return np.einsum("ij,j->i", w[key+".weight"], v, dtype=np.float64)+w[key+".bias"]

    def ln(key, v):
        if v.dtype != np.float64:
            raise ValueError("precision")
        return w[key+".weight"]*((v-np.mean(v))/math.sqrt(float(np.var(v))+1.e-5))+w[key+".bias"]

    states = [ln("embeddings.LayerNorm", row.astype(float)+w["embeddings.position_embeddings.weight"][i+2])
              for i, row in enumerate(inputs)]
    for layer in range(12):
        p = f"encoder.layer.{layer}."
        att = p+"attention.attn."
        q, k, v = [np.stack([linear(att+name,x).reshape(12,64) for x in states]) for name in "qkv"]
        out = []
        for i, row in enumerate(states):
            gate = []
            for head in range(12):
                a = float(q[i,head] @ (k[1,head]-k[0,head]))/8
                b = w["encoder.relative_attention_bias.weight"][:,head]
                a += (float(b[17])-float(b[0])) if i==0 else (float(b[0])-float(b[1]))
                gate.append(1/(1+math.exp(a)))
            g = np.asarray(gate)[:,None]
            y = ln(p+"attention.LayerNorm", row+linear(att+"o",(g*v[0]+(1-g)*v[1]).ravel()))
            mid = linear(p+"intermediate.dense", y)
            h = np.array([value*.5*math.erfc(-value/math.sqrt(2)) for value in mid])
            out.append(ln(p+"output.LayerNorm", y+linear(p+"output.dense", h)))
        states = out
    return np.stack(states)


def conformance(w):
    x = np.random.default_rng(661901).normal(0,.04,(2,2,D)).astype("<f4")
    y = blocks(w, embed(w,x))
    gold = np.stack([independent(w, rows) for rows in x])
    err = float(abs(y-gold).max())
    if not err < 5.e-4:
        raise ValueError(f"MPNet reference error {err}")
    return dict(two_position_fp64_max=err, rows=len(x))
