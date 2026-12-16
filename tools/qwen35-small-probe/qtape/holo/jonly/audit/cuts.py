"""After-opening sensitivity to removing the shared receiver, without tuning."""
import numpy as np
import verify178 as v


def cuts():
    v.key = v.read('opening')
    u = v.unit(v.arrays('encode')['J'].reshape(-1,32))
    bank = v.arrays('fit')
    truth = np.vstack([v.answer(2),v.answer(3)])
    signs = v.signs(truth)[0]
    for k in ('feral','ridge','kernel','expanded','permuted'):
        d = v.reconstruct(k,bank,u).reshape(truth.shape)
        hits = (v.signs(d)[0]==signs).sum((1,2))
        cos = (v.unit(d)*v.unit(truth)).sum(-1)
        print(k,[(int(hits[t].sum()),float(cos[t].mean())) for t in (slice(64),slice(64,None))])


if __name__=='__main__':
    cuts()
