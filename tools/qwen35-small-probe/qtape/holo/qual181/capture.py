"""Revisit only opened Study 180 images. No new Qwen run or blind inputs."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path
from types import SimpleNamespace
import io
import math
import os
import runpy
import sys
import numpy as np

ID='neo-infinity-qual-181'
RIG='f602f69afd611738450d26254d24da93c85773053be676af6d950a304c03804c'
PRE='a76b2081df9e1f4874e4081260db9227a392b907fc7ca95e3d3927df017a4ad6'


def context():
    p=Path('bin/g-certrig-'+RIG[:14])
    if p.is_symlink() or sha256(p.read_bytes()).hexdigest()!=RIG:
        raise ValueError('rig')
    v=SimpleNamespace(**runpy.run_path(str(p)))
    s=v.context()
    return s,v,s.api.load('g-decide',PRE)


def mp(s,pre):
    mapping,alignment=s.driver.load_map(s.a,s.t,s.e,pre.ALIGN)
    study=s.api.load('g-study',s.e.STUDY)
    cam=study.Camera(s.api,s.rig,'D')
    s.api.need(cam.sha==s.a.MP==pre.MP and cam.depth==12,'MPNet')
    for v in [*mapping.values(),*cam.w.values()]:
        v.setflags(write=False)
    return cam,mapping,s.api.load('g-bridge',pre.CORE)


def publish(s,attempt,arrays,**fields):
    s.api.need(all(np.isfinite(v).all() for v in arrays.values()),'finite')
    buf=io.BytesIO()
    np.savez_compressed(buf,**arrays)
    raw=buf.getvalue()
    p=Path('relay')/(attempt.name+'.npz')
    s.rig.svc['durable_write'](p,raw)
    s.api.need(p.read_bytes()==raw,'publication')
    attempt.finish(**fields,arrays_sha=sha256(raw).hexdigest())


def pool():
    lanes=iter(range(1,6))
    def pin():
        os.sched_setaffinity(0,{next(lanes)})
    return ThreadPoolExecutor(max_workers=5,initializer=pin)


def inspect(core,w,state,i,clamp=None):
    """Separate the direct incoming change from the accumulated query response."""
    r=f'encoder.layer.{i}.'
    att=r+'attention.attn.'
    n=len(state)
    mate=np.arange(n)^4
    q,k,v=[core.dense(state,w,att+name).reshape(n,2,12,64) for name in 'qkv']
    bias=w['encoder.relative_attention_bias.weight'].astype(float)
    def incoming(km,vm):
        d=(q[:,1]*(km-k[:,1])).sum(-1)/8+(bias[1]-bias[0])
        p=np.exp(-np.logaddexp(0.,-d))[...,None]
        return p*vm+(1-p)*v[:,1]
    native=incoming(k[:,0],v[:,0])
    alt=incoming(k[mate,0],v[mate,0])
    effect=np.linalg.norm(native-alt,axis=-1)
    if clamp is None:
        return effect
    h=clamp
    native[:,h]=(native[:,h]+alt[:,h])*.5
    y=core.norm(state[:,1]+core.dense(native.reshape(n,768),w,att+'o'),w,r+'attention.LayerNorm')
    z=core.dense(y,w,r+'intermediate.dense')
    cdf=np.fromiter(map(math.erfc,(-z/math.sqrt(2.)).flat),float,count=z.size)
    return core.norm(y+core.dense(z*.5*cdf.reshape(z.shape),w,r+'output.dense'),w,r+'output.LayerNorm')


def run(role,revision,packet,controller):
    s,_,pre=context()
    api=s.api
    api.need(role=='diagnose' and api.pin('g-q181',controller).resolve()==Path(__file__).resolve(),'entry')
    with np.load(api.pin('g-batch',packet),allow_pickle=False) as data:
        x,j,axes=np.ldexp(data['x'].astype(float),-19),data['J'],data['axes']
    api.need(x.shape==(32,8,16) and j.shape==(32,8,32) and axes.shape==(32,4,2,16),'opened')
    attempt=api.Attempt(s.rig,ID+'-'+role,controller)
    cam,m,core=mp(s,pre)
    study=api.load('g-study',s.e.STUDY)
    par,_=study.parameters(api,s.e.CAL)
    coef=par['Dw']
    api.need(s.a.digest(coef)==pre.DW,'functional')
    w=cam.w
    def prepare(i):
        a=np.array([[1,1],[1,-1],[-1,1],[-1,-1]])@axes[i]/np.sqrt(2.)
        raw=cam.sensor(1.5*a.reshape(-1,16))
        query=np.repeat(core.prefix(w,raw,1).reshape(4,4,768),2,axis=0).reshape(32,768)
        msg=np.repeat(core.lift(j[i],m),4,axis=0)
        return np.stack([msg,query],axis=1),raw
    def each(i):
        pair,raw=prepare(i)
        head,hidden=[],[]
        state=pair
        cut=pair[:,:,:].copy()
        for k in range(4,12):
            head.append(inspect(core,w,state,k))
            state=core.block(w,state,k)
            hidden.append(np.linalg.norm(state.reshape(4,2,4,2,768)[:,0,:,1]-state.reshape(4,2,4,2,768)[:,1,:,1],axis=-1))
            cut=core.block(w,cut,k,True)
        obj=cam.sensor(x[i])
        joined=np.stack([np.repeat(obj,4,axis=0),
                         np.repeat(raw.reshape(4,4,768),2,axis=0).reshape(32,768)],axis=1)
        early=core.norm(joined.astype(float)+w['embeddings.position_embeddings.weight'][2:4],
                        w,'embeddings.LayerNorm')
        for k in range(12):
            early=core.block(w,early,k)
        late=pair.copy()
        late[:,0]=np.repeat(core.prefix(w,obj,0),4,axis=0)
        late=core.finish(w,late)
        terminal=np.stack([v[:,1] for v in (state,early,late,cut)])
        return dict(head=np.stack(head),layer_gap=np.stack(hidden),
                    terminal=terminal,raw=terminal@coef)
    def clamp(i):
        pair,_=prepare(i)
        for k in range(4,layer):
            pair=core.block(w,pair,k)
        common=core.block(w,pair,layer)
        joint=np.concatenate([common,common],axis=0)
        for index,h in enumerate((top,control)):
            joint[index*32:(index+1)*32,1]=inspect(core,w,pair,layer,h)
        for k in range(layer+1,12):
            joint=core.block(w,joint,k)
        return (joint[:,1]@coef).reshape(2,32)
    with pool() as workers:
        rows=[]
        for row in workers.map(each,range(32)):
            rows.append(row)
            s.rig.room()
            print('captured',len(rows),flush=True)
        arrays={k:np.stack([row[k] for row in rows]) for k in rows[0]}
        # Select one incoming edge on first 64 pairs only.
        power=np.mean(arrays['head'][:16]**2,axis=(0,2))
        choice=int(np.argmax(power))
        layer,top=4+choice//12,choice%12
        control=int(np.argsort(power[layer-4],kind='stable')[5])
        arrays['clamp']=np.stack(list(workers.map(clamp,range(32))))
    publish(s,attempt,arrays,revision=revision,packet=packet,model=pre.MP,alignment=pre.ALIGN,
            probe=pre.DW,core=pre.CORE,layer=layer,head=top,control=control)


if __name__=='__main__':
    run(*sys.argv[1:])
