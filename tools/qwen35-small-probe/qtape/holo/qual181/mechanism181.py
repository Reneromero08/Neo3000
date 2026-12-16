"""Descriptive diagnostics, with no new fit, selection gate or model call."""
import numpy as np
import blind181 as b
from audit181 import arrays
from launch181 import file,encode,save,check


def concentration():
    a=arrays('diagnose')
    state=a['terminal'][:,0].reshape(128,2,4,768)
    gap=np.linalg.norm(state[:,0]-state[:,1],axis=-1)
    traces=a['layer_gap'].transpose(0,2,1,3).reshape(128,8,4)
    check(np.max(np.abs(gap-traces[:,-1]))<1e-11,'final gaps')
    e=np.sum(traces**2,axis=-1)
    raw=a['raw'][:,0].reshape(128,2,4)
    energy=np.sum(np.diff(raw,axis=1)**2,axis=(1,2))
    hottest=[int(np.argmax(v))+i for i,v in [(0,energy[:64]),(64,energy[64:])]]
    share=e[hottest].sum(0)/e.sum(0)
    return dict(peak_pair=hottest,combined_share=share.tolist(),layers=list(range(4,12)),
                final_gap_median=float(np.median(gap)),pairwise_peak=gap[hottest].max(1).tolist(),
                scalar_share=(energy[hottest]/energy.sum()).tolist(),
                peak_layer_pairs=e.argmax(0).tolist())


def fixed():
    # Analytic control consumes only two decoded axes and the same physical
    # instruction code. The world and operation keys are used only for scoring.
    rows=arrays('predict')
    q,h,first,_=b.instructions()
    x=b.cues().reshape(96,4,2,16)/524288.
    score=h[:,4:,:8].reshape(96,4,2,4)@np.array([1.,-1.,1.,1.])
    select=score>0
    result={}
    def oracle(obj):
        a,d=(obj@q.swapaxes(-1,-2)).transpose(3,0,1,2)*4
        return np.where(select[:,:,None],a[...,None],(a*d)[...,None])
    u,v=np.moveaxis(x@q.swapaxes(-1,-2),-1,0)
    truth=np.stack([u,u*v],axis=3)
    truth=np.where(first[:,:,None,None]==0,truth,truth[...,::-1])
    def rank(t):
        return np.sign(np.diff(t,axis=2))
    for i,sender in enumerate(['Qwen','MPNet']):
        z=rows['z'][:,i].reshape(96,4,2,16)
        pred=oracle(z)
        live=rows['margins'][:,i,0].reshape(96,4,2,2)
        for key,k in [('attribute',slice(0,64)),('stroke',slice(64,96))]:
            t=truth[k]
            r=pred[k]
            s=live[k]
            check(min(abs(r).min(),abs(np.diff(r,axis=2)).min(),abs(s).min(),
                      abs(np.diff(s,axis=2)).min())>1.e-10,'tie')
            result[key+'_'+sender]=dict(correct=int((r*t>0).sum()),
                    correct_ranks=int((rank(r)==rank(t)).sum()),
                    different_signs=int((r*s<0).sum()),different_ranks=int((rank(r)!=rank(s)).sum()),
                    cosine=float(np.mean((x[k]*z[k]).sum(-1)/np.linalg.norm(x[k],axis=-1)
                                         /np.linalg.norm(z[k],axis=-1))))
    return dict(prototype_correct=int(np.sum(select==np.stack([first==0,first==1],axis=2))),
                instructions=int(select.size),cells=result)


if __name__=='__main__':
    r=dict(concentration=concentration(),analytic=fixed())
    if not file('mechanism.json').exists():
        save('mechanism.json',encode(r))
    check(file('mechanism.json').read_bytes()==encode(r),'control')
    print(r)
