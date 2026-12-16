"""Frozen components and an explicitly constructed two-way cross-attention route.
One row contains two independent continuous messages and two numerical probes.
"""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import io
import json
import math
import os
from pathlib import Path
import sys
import time
from types import ModuleType

import numpy as np

ID='neo-infinity-joint-172'
WEIGHTS='78c0197b6159d92658e319bc1d72e4c73a9a03dd03815e70e555c5ef05615658'
FIT='158be5eb943f82954065e78f01caae4a08cf984717e7a26a6a601af91d1c2ed1'
BLOCK='57d6e888ef7225c174d1d4907aa5282057dd95d2d0682dfeb670cb05f29f0d15'
RECEIVER='308b23f8f72c5b5afb229f2567cb61df5a2196d131979521418d059b24816ebd'
WIRE='54dcd72230b2c221fe7d7749edaae52b818377b827f2f405fe89d05b8854eed1'
MASKED=('models', 'bin/g-nscene-65d28f8c4d69cd', 'bin/g-nd-f4924c436097c2', 'bin/g-nj-11d160605db5ae', 'bin/g-nx-db2b46cd55aa00', 'relay/neo-infinity-cross-167-live.json', 'relay/neo-infinity-cross-167-taps.npz', 'relay/neo-infinity-cross-167-trace.npz', 'relay/neo-infinity-cross-167-camera-out.npz', 'relay/neo-infinity-cross-167-direct-out.npz', 'relay/neo-infinity-cross-167-neural-out.npz')
BATCH=32
NCPU=6
TAGS=('active','left','right','cut_left','cut_right','camera','pre5','swapped','direct','linear')


def check(b,s):
    if not b:
        raise ValueError(s)


def norm(x):
    return np.sqrt(np.sum(x*x,axis=-1,keepdims=True))


def unit(x):
    d=norm(x)
    return np.divide(x,d,out=np.zeros_like(x),where=d>0)


def cosine(x,y):
    return np.sum(unit(x)*unit(y),axis=-1)


def delta(x):
    return x[:,0]-x[:,1]


def mix(x,u,y,cut=None):
    # There is no left/right decision in the input to block five.
    check(cut in (None,'left','right'),'unknown cut')
    n=len(y)
    def keys(a):
        return delta(a).reshape(n,12,64)
    logits=cosine(keys(x),keys(u))
    if cut=='left':
        logits.fill(0)
    pair=np.stack((logits,-logits),axis=2)
    prob=np.exp(pair-pair.max(2,keepdims=True))
    prob/=prob.sum(2,keepdims=True)
    values=y.reshape(n,2,12,64).transpose(0,2,1,3)
    if cut=='right':
        values=np.repeat(values[:,:,:1],2,axis=2)
    mat=np.stack((prob,prob[:,:,::-1]),axis=2)
    mixed=(mat[...,None]*values[:,:,None]).sum(3).transpose(0,2,1,3).reshape(n,2,768)
    return mixed


def compact(x,u,y):
    a,b,r=(delta(z).reshape(len(x),12,64) for z in (x,u,y))
    denom=norm(a)*norm(b)
    dot=(a*b).sum(2,keepdims=True)
    gamma=np.tanh(np.divide(dot,denom,out=np.zeros_like(dot),where=denom>0))
    return (gamma*r).reshape(len(x),768)


def fifth(core,w,h):
    return core.block(w,h.reshape(-1,1,768),4).reshape(h.shape)


def trial(core,w,z4,z5):
    x,u,y,v=z4
    active=mix(x,u,y)
    left_cut=mix(x,u,y,'left')
    right_cut=mix(x,u,y,'right')
    swap=mix(y,v,x)
    h=np.concatenate((active,left_cut,right_cut,swap))
    routed,a,b,flipped=np.split(fifth(core,w,h),4)
    # Measure the output of the interaction before computing any diagnostic signs.
    dv=delta(z5[3])
    joint=cosine(delta(routed),dv)
    cut0=cosine(delta(a),dv)
    cut1=cosine(delta(b),dv)
    swap_score=cosine(delta(flipped),delta(z5[1]))
    scalar=compact(x,u,y)
    err=float(np.max(abs(scalar-delta(active))))
    scores=dict(active=joint,cut_left=cut0,cut_right=cut1,swapped=swap_score,
                pre5=cosine(scalar,delta(v)),left=cosine(delta(x),delta(u)),
                right=cosine(delta(z5[2]),dv))
    return scores,err,float(max(np.max(abs(delta(a))),np.max(abs(delta(b))))),active,routed


def load(h,nick):
    p=Path('bin')/('g-'+nick+'-'+h[:14])
    check(p.is_file() and not p.is_symlink(),'immutable path')
    with p.open('rb') as f:
        check(__import__('hashlib').file_digest(f,'sha256').hexdigest()==h,nick)
    return p


def module(path):
    mod=ModuleType(path.name)
    exec(compile(path.read_bytes(),str(path),'exec'),mod.__dict__)
    return mod


def weights(path):
    # No vocabulary, tokenizer or unused tail tensors are mapped.
    with path.open('rb') as f:
        n=int.from_bytes(f.read(8),'little')
        table=json.loads(f.read(n))
    prefix=tuple('encoder.layer.'+str(i)+'.' for i in range(5))
    out={}
    for key,r in table.items():
        if not key.startswith((*prefix,'embeddings.LayerNorm.','embeddings.position_embeddings.')):
            continue
        if '.attn.q.' in key or '.attn.k.' in key:
            continue  # singleton attention has one probability, identically one
        lo,hi=r['data_offsets']
        check(hi-lo==math.prod(r['shape'])*4 and r['dtype']=='F32','weight precision')
        v=np.memmap(path,dtype='<f4',mode='r',offset=8+n+lo,shape=tuple(r['shape'])).astype(float)
        check(np.isfinite(v).all(),'weights')
        v.setflags(write=False)
        out[key]=v
    return out


def camera(v,mat):
    raw=(unit(v)@mat).astype('<f4')
    return np.stack((raw,-raw),1)


def reference(w,raw,start,stop):
    # Independent full-precision affine sums and GELU identity on audited rows.
    def linear(x,name):
        return np.einsum('ij,kj->ik',x,w[name+'.weight'],optimize=False)+w[name+'.bias']
    def normalized(x,name):
        d=x-x.mean(axis=1,keepdims=True)
        return w[name+'.bias']+w[name+'.weight']*d/np.sqrt(np.var(x,axis=1,keepdims=True)+1.e-5)
    x=raw.reshape(-1,768).astype(float)
    if not start:
        x=normalized(x+w['embeddings.position_embeddings.weight'][2],'embeddings.LayerNorm')
    for level in range(start,stop):
        q='encoder.layer.'+str(level)+'.'
        v=linear(x,q+'attention.attn.v')
        a=normalized(x+linear(v,q+'attention.attn.o'),q+'attention.LayerNorm')
        t=linear(a,q+'intermediate.dense')
        g=np.fromiter((.5*z*(1+math.erf(z/math.sqrt(2))) for z in t.flat),float,count=t.size)
        x=normalized(a+linear(g.reshape(t.shape),q+'output.dense'),q+'output.LayerNorm')
    return x.reshape(raw.shape)


def verify(core,w,raw,h4,h5,scores,mid,out):
    # No deduplication, reverse presentation and change exactly one probe at a time.
    fresh=[core.prefix(w,z[::-1].reshape(-1,768),0).reshape(z.shape) for z in raw]
    last=[fifth(core,w,z) for z in fresh]
    reverse,_,_,_,_=trial(core,w,fresh,last)
    order=max(float(np.max(abs(scores[k]-v[::-1]))) for k,v in reverse.items())
    flips=[]
    for k in (1,3):
        x,y=fresh.copy(),last.copy()
        x[k]=x[k][:,::-1]
        y[k]=y[k][:,::-1]
        alt=trial(core,w,x,y)[0]
        flips.append(float(np.max(abs(alt['active'][::-1]+scores['active']))))
    # First physical row of each chunk selected for full reference recomputation.
    r4=[reference(w,z[:1],0,4) for z in raw]
    r5=[reference(w,z,4,5) for z in r4]
    layers=max(float(np.max(abs(a[:1]-b))) for a,b in zip(h4+h5,r4+r5,strict=True))
    route=np.stack([r4[2].mean(1)+sgn*.5*compact(*r4[:3]) for sgn in (1,-1)],1)
    z=reference(w,route,4,5)
    score=cosine(delta(z),delta(r5[3]))
    return dict(order=order,negate=max(flips),prefix=layers,route=float(abs(route-mid[:1]).max()),
                activation=float(abs(z-out[:1]).max()),score=float(abs(scores['active'][0]-score[0])),
                sign_changes=int(sum(np.count_nonzero(np.sign(v[::-1])!=np.sign(scores[k]))
                    for k,v in reverse.items() if k not in ('cut_left','cut_right'))))


def wire_bank(rows,decoder,params):
    messages,ids=np.unique(np.stack([rows[:,0:32],rows[:,48:80]],1).reshape(-1,32),
                           axis=0,return_inverse=True)
    ids=ids.reshape(-1,2)
    a=decoder.predict(messages,params)
    probes=np.stack([rows[:,32:48],rows[:,80:96]],1)
    check(np.all(abs(probes)==.25) and np.all(norm(messages)>0),'wire structure')
    vectors=a['residual'][ids]
    inp=np.stack((vectors[:,0],probes[:,0],vectors[:,1],probes[:,1]),axis=1)
    unique,index=np.unique(inp.reshape(-1,16),axis=0,return_inverse=True)
    index=index.reshape(-1,4)
    check(np.array_equal(unique[index],inp) and np.isfinite(inp).all(),'row mapping')
    return a,ids,probes,unique,index


def forward(rows,core,w,decoder,params):
    heads,ids,probes,unique,index=wire_bank(rows,decoder,params)
    mat=np.random.default_rng(169730).normal(0,.04,(16,768))
    raw=camera(unique,mat)
    n,m=len(rows),len(raw)
    h4=np.empty(raw.shape,float)
    h5=np.empty_like(h4)
    def prepare(i):
        os.sched_setaffinity(0,{i})
        check(os.sched_getaffinity(0)=={i},'pin')
        for l in range(i*BATCH,m,BATCH*NCPU):
            a=raw[l:l+BATCH]
            p=core.prefix(w,a.reshape(-1,768),0).reshape(a.shape)
            h4[l:l+BATCH]=p
            h5[l:l+BATCH]=fifth(core,w,p)
        return i
    bank=np.empty((n,len(TAGS)),dtype='<f8')
    def worker(i):
        os.sched_setaffinity(0,{i})
        check(os.sched_getaffinity(0)=={i},'pin')
        start=time.thread_time()
        count=0
        compact_error=gap=0.
        for l in range(i*BATCH,n,BATCH*NCPU):
            sl=slice(l,l+BATCH)
            r=index[sl]
            a,b,z=([g[k] for k in r.T] for g in (h4,h5,raw))
            y,err,cut,mid,out=trial(core,w,a,b)
            compact_error=max(compact_error,err)
            gap=max(gap,cut)
            if count==0:
                checks=verify(core,w,z,a,b,y,mid,out)
            z=[v.astype(float) for v in z]
            y['camera']=cosine(delta(mix(*z[:3])),delta(z[3]))
            for k,tag in [('residual','direct'),('linear','linear')]:
                y[tag]=(heads[k][ids[sl]]*probes[sl]).sum(2).prod(1)
            bank[sl]=np.stack([y[k] for k in TAGS],1)
            count+=len(r)
            if i==0 and count%256==0:
                print('per leading worker',count,flush=True)
        return dict(cpu=i,rows=count,seconds=time.thread_time()-start,checks=checks,
                    compact=compact_error,cut_gap=gap)
    with ThreadPoolExecutor(max_workers=NCPU) as pool:
        check(list(pool.map(prepare,range(NCPU)))==list(range(NCPU)),'prefix')
        for v in (raw,h4,h5):
            check(np.isfinite(v).all(),'nonfinite layer')
            v.setflags(write=False)
        print('independent signed inputs',m,'rows',n,flush=True)
        audit=list(pool.map(worker,range(NCPU)))
    check(sum(x['rows'] for x in audit)==n and np.isfinite(bank).all(),'all predictions')
    arrays=dict(scores=bank,residual=heads['residual'],linear=heads['linear'])
    counts=dict(distinct_inputs=m,distinct_messages=len(heads['linear']),rows=n,
                prefix_positions=2*m+NCPU*(8*BATCH+8),
                fifth_positions=2*m+8*n+NCPU*(32*BATCH+10),
                cached_signed_bytes=raw.nbytes+h4.nbytes+h5.nbytes,
                map_bytes=index.nbytes+ids.nbytes,parameters_bytes=sum(t.nbytes for t in w.values()))
    return arrays,counts,audit


def saved(path,raw):
    with path.open('xb') as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    check(path.read_bytes()==raw,'receipt readback')


def main(driver):
    t=time.monotonic()
    check(os.geteuid()==1000 and os.uname().nodename=='catcas','host')
    cg=Path('/sys/fs/cgroup/system.slice/neo-catcas-q38-n172-neural.service')
    check(Path('/proc/self/cgroup').read_text().strip()=='0::/system.slice/'+cg.name
          and os.sched_getaffinity(0)==set(range(6)) and os.getpriority(os.PRIO_PROCESS,0)>=10,'unit')
    for k,v in [('memory.max',8<<30),('memory.high',6<<30),('memory.swap.max',0)]:
        check(int((cg/k).read_text())==v,'limits')
    check(load(driver,'n172').resolve()==Path(__file__).resolve(),'controller')
    check(not any(os.access(p,os.R_OK) for p in MASKED),'isolation')
    info=Path('/proc/meminfo').read_text().split('MemAvailable:')[1].split()[0]
    check(int(info)>12*1024*1024,'initial memory')
    rows=np.frombuffer(load(WIRE,'n172input').read_bytes(),'<f8').reshape(10108,96)
    core=module(load(BLOCK,'bridge'))
    decoder=module(load(RECEIVER,'decoder'))
    fit=Path('relay/neo-janchors-20261215-fit.npz')
    check(not fit.is_symlink() and sha256(fit.read_bytes()).hexdigest()==FIT,'receiver')
    with np.load(fit,allow_pickle=False) as f:
        params={k:f[k] for k in f}
    for v in params.values():
        v.setflags(write=False)
    check(sum(x.size for x in params.values())==43952 and np.isfinite(rows).all(),'frozen')
    path=load(WEIGHTS,'mpnet')
    base=Path('relay')/ID
    saved(base.with_suffix('.start'),(driver+' '+WIRE+'\n').encode())
    w=weights(path)
    arrays,counts,audit=forward(rows,core,w,decoder,params)
    check(sha256(fit.read_bytes()).hexdigest()==FIT and load(WEIGHTS,'mpnet')==path,'after')
    stream=io.BytesIO()
    np.savez(stream,**arrays)
    payload=stream.getvalue()
    saved(base.with_suffix('.npz'),payload)
    ev=dict(a.split() for a in (cg/'memory.events').read_text().splitlines())
    result=dict(id=ID,driver=driver,mpnet=WEIGHTS,block=BLOCK,decoder=RECEIVER,fit=FIT,
                input=WIRE,output=sha256(payload).hexdigest(),tags=TAGS,counts=counts,workers=audit,
                peak=int((cg/'memory.peak').read_text()),swap=int((cg/'memory.swap.peak').read_text()),
                memory_events=ev,masked=MASKED,elapsed=time.monotonic()-t,cpu_seconds=time.process_time(),
                np_version=np.__version__)
    raw=(json.dumps(result,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
    saved(base.with_suffix('.json'),raw)
    print('sealed',ID,sha256(raw).hexdigest(),result['output'],flush=True)


if __name__=='__main__':
    main(*sys.argv[1:])
