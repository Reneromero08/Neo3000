"""Verify all frozen decoder and rotated-control outputs. Read weights into memory only."""
import io
import sys
import subprocess
import numpy as np
from launch181 import SSH,check,sha,file,save,encode
from audit181 import meta,arrays,reference
import blind181 as b


def verify(raw):
    metadata=meta('predict')
    check(sha(raw)==metadata['frozen']==meta('recheck')['frozen'],'archive')
    with np.load(io.BytesIO(raw),allow_pickle=False) as archive:
        w={k:archive[k] for k in archive.files}
    check({k:sha(v.tobytes()) for k,v in w.items()}==metadata['weight_hashes'],'weights')
    def decode(x):
        features=np.column_stack([x,np.ones(len(x))])
        z=features@w['whiten']
        linear=features@w['linear']
        r=np.linalg.norm(z,axis=1,keepdims=True)/np.sqrt(z.shape[1])
        radial=np.column_stack([z/np.maximum(.25,r),np.log(np.maximum(.25,r))])
        corrections=[]
        for i in range(4):
            y=radial if i%2 else z
            for a in range(0,6,2):
                y=y@w[f'm{i}_{a}']+w[f'm{i}_{a+1}']
                if a<4:
                    y=y*.5*(1+np.tanh(.5*y))
            corrections.append(y*w['scale'])
        return linear,linear+sum(corrections)/4
    pred=arrays('predict')
    j=arrays('encode')['j'].reshape(-1,32)
    linear,z=decode(j)
    _,rot=decode(np.roll(j,7,axis=1))
    late=b.instructions()[1]
    weights=b.frozen()
    errors={}
    for k,val in [('linear',linear),('z',z)]:
        errors[k]=float(np.max(abs(val.reshape(pred[k].shape)-pred[k])))
    for tag,val in [('margins',z),('rotation',rot)]:
        rebuilt=np.stack([reference(v,late[i//2],weights)['margins']
                          for i,v in enumerate(val.reshape(-1,8,16))])
        if tag=='rotation':
            rebuilt=rebuilt[:,0]
        rebuilt=rebuilt.reshape(pred[tag].shape)
        check(np.array_equal(np.sign(rebuilt),np.sign(pred[tag])),tag)
        errors[tag]=float(np.max(abs(rebuilt-pred[tag])))
    check(max(errors.values())<1.e-10,'disagreement')
    result=dict(archive=sha(raw),parameters=sum(t.size for t in w.values()),
                rows=len(j),errors=errors)
    if not file('decoder-check.json').exists():
        save('decoder-check.json',encode(result))
    print(result)
    check(meta('decoder-check')['archive']==sha(raw) and meta('decoder-check')['rows']==len(j),'binding')


if __name__=='__main__':
    mode,=sys.argv[1:]
    check(mode in ('catcas','stdin'),'input')
    verify(sys.stdin.buffer.read() if mode=='stdin' else subprocess.check_output(SSH+[
        'cd ~neo3000/neo-inference && cat relay/neo-janchors-20261215-fit.npz']))
