"""Post-opening oracle substitution for failure analysis only."""
import numpy as np
import blind181 as b
from audit181 import arrays,reference
from launch181 import encode,file,save,check


def diagnose():
    q,h,first,_=b.instructions()
    x=b.cues().reshape(96,4,2,16)/524288.
    z=arrays('predict')['z']
    w=b.frozen()
    clean=np.stack([reference(v,k,w)['margins'][0] for v,k in
                    zip(x.reshape(-1,8,16),h,strict=True)]).reshape(96,4,2,2)
    clean=np.where(first[:,:,None,None]==0,clean,clean[...,::-1])
    y=x@q.swapaxes(-1,-2)
    truth=y.copy()
    truth[...,1]*=truth[...,0]
    result={}
    for name,s in [('attribute',slice(64)),('stroke',slice(64,96))]:
        t=truth[s]
        v=clean[s]
        check(min(abs(v).min(),abs(np.diff(v,axis=2)).min())>1.e-10,'ambiguous')
        item=dict(clean_signs=(v*t>0).sum((0,1,2)).tolist(),
                  clean_ranks=(np.diff(t,axis=2)*np.diff(v,axis=2)>0).sum((0,1,2)).tolist())
        for i,k in enumerate(['Qwen','MPNet']):
            proj=z[s,i].reshape(-1,4,2,16)@q[s].swapaxes(-1,-2)
            check(abs(proj).min()>1.e-10,'projection tie')
            u,r=np.moveaxis(proj*y[s]<0,-1,0)
            item[k]=dict(only_u=int((u&~r).sum()),only_v=int((r&~u).sum()),
                         both=int((u&r).sum()),agreement_errors=int((u^r).sum()))
        result[name]=item
    return result


if __name__=='__main__':
    r=diagnose()
    if not file('stress.json').exists():
        save('stress.json',encode(r))
    check(file('stress.json').read_bytes()==encode(r),'stress')
    print(r)
