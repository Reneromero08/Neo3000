"""Freeze network, check controls, qualify on spent J, then leave it unchanged."""
import numpy as np
import fit181 as f
from launch181 import H,HERE,check,packet,old,run,rev,file,save,sha,encode,sys
import receiver181 as neural

MODULES=[HERE/'device181.py',HERE/'capture.py',HERE/'receiver181.py',
         H/'decision/engine.py',H/'decision/loans.py']


def generate(rng,n,primary):
    q=rng.normal(size=(n,4,2,16))
    q[:primary,:,:,8:]=0.
    a,b=q[:,:,0],q[:,:,1]
    a[:]=f.unit(a)
    b[:]=f.unit(b-(b*a).sum(-1,keepdims=True)*a)
    return q


def late(rng,q):
    # Order differs per pair. There is no branch or operation index in the network.
    first=rng.integers(2,size=q.shape[:2])
    code=(1-2*first[...,None,None])*np.array([[1.],[-1.]])*np.array([.5,-.5,.5,.5])
    code=f.unit(code+rng.normal(0,.12,code.shape))
    h=np.zeros((len(q),8,32))
    h[:,:4]=q.reshape(len(q),4,32)
    h[:,4:,:8]=code.reshape(len(q),4,8)
    return h,first


def raw(blob):
    # Distinct distribution check with both instructions per continuous image.
    rng=np.random.default_rng(893115)
    n=128
    z=f.unit(rng.normal(size=(n,8,16)))
    axes=generate(rng,n,n//2)
    h,first=late(rng,axes)
    p=neural.unpack(blob)
    rows=np.stack([neural.read(v,k,p)['margins'] for v,k in zip(z,h,strict=True)])
    y=np.einsum('nawi,napi->nawp',z.reshape(n,4,2,16),axes)
    y[:,:,:,1]*=y[:,:,:,0]
    x=rows[:,0].reshape(n,4,2,2)
    x=np.where(first[:,:,None,None]==0,x,x[...,::-1])
    single=(x*y>0).mean((0,1,2))
    rank=(np.diff(x,axis=2)*np.diff(y,axis=2)>0).mean((0,1,2))
    check(min(single.min(),rank.min())>.97,'positive control')
    return dict(n=n*8,single=single.tolist(),rank=rank.tolist())


def freeze():
    blob=f.fit()
    check(len(blob)==4400 and sha(blob)=='f0fe89c61fb272e0dbafad717830dcf941add4e35db5781350be735012de859d','fit')
    meta=dict(code=rev(),sha=sha(blob),size=len(blob),qualification=raw(blob),parameters=len(blob)//8)
    save('freeze.json',encode(meta))
    print(meta)


def spent_meta(key):
    import json
    return json.loads((HERE.parents[4]/'lab'/('neo-infinity-compact-179-'+key+'.json')).read_bytes())


def spent(role,name):
    src=HERE.parents[4]/'lab'/('neo-infinity-compact-179-'+role+'.npz')
    check(sha(src.read_bytes())==spent_meta(role)['arrays_sha'],'historical sender')
    with np.load(src,allow_pickle=False) as data:
        return data[name][:32]


def prepare(n):
    rng=np.random.default_rng(183401)
    j=spent('encode','J')[:n]
    axes=generate(rng,n,0)
    h,first=late(rng,axes)
    buf=packet(j=np.stack([j,j],axis=1),late=h,
               pads=np.frombuffer(rng.bytes(8192*(n//2)),'u1'),
               blob=np.frombuffer(f.fit(),'u1'))
    return buf,[spent_meta('encode')['packet']],first


if __name__=='__main__':
    role,=sys.argv[1:]
    if role=='freeze':
        freeze()
    else:
        check(role in ('recheck','pilot'),'role')
        data,deny,_=prepare(2 if role=='pilot' else 32)
        run(role,data,MODULES,deny)
