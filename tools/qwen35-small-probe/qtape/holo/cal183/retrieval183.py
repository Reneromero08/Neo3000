"""Supplemental descriptive matching. No new fits, no change to registered decisions."""
import numpy as np
from fit183 import TAGS,check,encode,file,save,sha,fit
from wire183 import data


def unit(a):
    r=np.linalg.norm(a,axis=-1,keepdims=True)
    check(np.min(r)>1.e-12,'zero norm')
    return a/r


def match(source,target):
    # Four banks of 64 original candidates + 64 exchanged twins in each.
    # All comparisons stay within the same shape and radius stratum.
    scores=[]
    for j in range(4):
        sl=slice(j*64,j*64+64)
        queries=source[:256][sl]
        candidates=np.vstack([target[:256][sl],target[256:][sl]])
        dots=unit(queries)@unit(candidates).T
        true=dots.diagonal().copy()
        np.fill_diagonal(dots,-np.inf)
        rival=dots.max(1)
        twin=dots[np.arange(64),np.arange(64)+64]
        scores.append(dict(first=int((true>rival+1.e-12).sum()),
                           over_twin=int((true>twin+1.e-12).sum()),
                           cosine=float(true.mean()),gap=float((true-rival).mean())))
    return dict(first=sum(s['first'] for s in scores),groups=scores)


def examine(a,w):
    u,s,_=np.linalg.svd(w[:-1],full_matrices=False)
    check(len(s)==16 and s[-1]>1.e-10,'rank')
    projector=u@u.T
    codes={k:a[k+'code'].reshape(512,32) for k in TAGS}
    seen={k:v@projector for k,v in codes.items()}
    null={k:v-seen[k] for k,v in codes.items()}
    energy={}
    for k,t in null.items():
        check(abs(t@w[:-1]).max()<1.e-10,'invisible')
        energy[k]=float((t*t).sum()/(codes[k]**2).sum())
    out={}
    for i in TAGS:
        for j in TAGS:
            if i==j:
                continue
            out[i+j]=dict(full=match(codes[i],codes[j]),visible=match(seen[i],seen[j]),
                          null=match(null[i],null[j]),wrong=match(codes[i],np.roll(codes[j],11,axis=1)))
    return dict(singular=s.tolist(),null_energy=energy,rankings=out)


if __name__=='__main__':
    result=sha(file('result.json').read_bytes())
    report=examine(data('blind'),fit()[0]['decoder'])
    payload=encode(dict(result=result,**report))
    if not file('retrieval.json').exists():
        save('retrieval.json',payload)
    check(payload==file('retrieval.json').read_bytes(),'retrieval')
    print({k:[v[n]['first'] for n in ('full','visible','null','wrong')]
           for k,v in report['rankings'].items()},report['null_energy'])
