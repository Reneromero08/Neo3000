"""Binary64 two-position MPNet continuation. Opt-in, no checkpoint edits."""
import math
import numpy as np


def receive(core, w, states, *, delta=True, cut=False, observe=None, wrong=False):
    """Return the final query slot, the only consumer in continuation.read.

    The first interaction stays ordinary. Once both slots depend on each
    other, apply the shared key matrix to their difference. In either arm
    evaluate only the needed query and FFN in the last block.
    """
    n = len(states)
    x = core.finite(states, (n, 2, 768))
    core.require(n > 0 and (not wrong or (delta and n > 1)), 'packet')
    bias = w['encoder.relative_attention_bias.weight'].astype(float)
    offsets = np.stack((bias[0]-bias[17], bias[1]-bias[0]))
    for layer in range(4, 12):
        p = f'encoder.layer.{layer}.'
        att = p + 'attention.attn.'
        query = x[:, 1:] if layer == 11 else x
        q = core.dense(query, w, att+'q').reshape(n, len(query[0]), 12, 64)
        v = core.dense(x, w, att+'v').reshape(n, 2, 12, 64)
        if delta and layer > 4:
            inputs = x[:, 0] - x[:, 1]
            key = inputs @ w[att+'k.weight'].T
            if wrong:
                key = np.roll(key, 1, axis=0)
        else:
            inputs = x.reshape(-1, 768)
            keys = core.dense(x, w, att+'k')
            key = keys[:, 0] - keys[:, 1]
        if observe is not None:
            observe(layer, inputs)
        logits = (q * key.reshape(n, 1, 12, 64)).sum(-1)/8.
        logits += offsets[-q.shape[1]:]
        gate = np.exp(-np.logaddexp(0., -logits))[..., None]
        if cut:
            gate[:, -1] = 0.
        mix = gate*v[:, :1] + (1.-gate)*v[:, 1:]
        y = core.norm(query + core.dense(mix.reshape(query.shape), w, att+'o'),
                      w, p+'attention.LayerNorm')
        z = core.dense(y, w, p+'intermediate.dense')
        cdf = np.fromiter(map(math.erfc, (-z/math.sqrt(2.)).flat), float, count=z.size)
        x = core.norm(y + core.dense(z*.5*cdf.reshape(z.shape), w, p+'output.dense'),
                      w, p+'output.LayerNorm')
        core.finite(x, query.shape)
    return x[:, 0]


def score(core, received, coef):
    core.finite(received, (len(received), 768))
    core.finite(coef, (768,))
    core.require(len(received) % 2 == 0, 'orientation')
    return core.finite((.5*(received[::2]-received[1::2])) @ coef, (len(received)//2,))
