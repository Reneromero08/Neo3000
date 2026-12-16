"""Additional post-seal CatCAS check. Re-evaluate receiving slots using binary64 logistic attention."""
import math
import json
import sys
from hashlib import sha256
from pathlib import Path
from types import SimpleNamespace
import runpy
import numpy as np


def compute(w,k,x,u):
    d=768 if k=='D' else 384
    seed=169730 if k=='D' else 8033
    bank=np.random.default_rng(seed).normal(0,.04,(16,d))
    # Use the original binary32 camera boundary then independent binary64 arithmetic.
    z=(np.stack([x,u],axis=1)@bank).astype('<f4').astype(float)
    def ln(p,v):
        v=v-v.mean(-1,keepdims=True)
        eps=1.e-5 if k=='D' else 1.e-12
        return v*w[p+'.weight']/np.sqrt((v*v).mean(-1,keepdims=True)+eps)+w[p+'.bias']
    def mm(p,v):
        return np.einsum('...i,ji->...j',v,w[p+'.weight'],dtype=float)+w[p+'.bias']
    layer='encoder.layer.0.'
    if k=='D':
        z+=w['embeddings.position_embeddings.weight'][2:4]
        prefix=layer+'attention.attn.'
        query,key,value,proj=[prefix+j for j in 'qkvo']
        bias=w['encoder.relative_attention_bias.weight'].astype(float)
        bias=bias[1]-bias[0]
    else:
        z+=w['embeddings.token_type_embeddings.weight'][0].astype(float)
        z+=w['embeddings.position_embeddings.weight'][:2]
        query,key,value=[layer+'attention.self.'+j for j in ('query','key','value')]
        proj=layer+'attention.output.dense'
        bias=0.
    z=ln('embeddings.LayerNorm',z)
    q=mm(query,z[:,1]).reshape(-1,12,d//12)
    gap=mm(key,z[:,0])-mm(key,z[:,1])
    odds=(q*gap.reshape(q.shape)).sum(2)/math.sqrt(d//12)+bias
    gate=np.exp(-np.logaddexp(0.,-odds))
    vals=mm(value,z)
    mix=vals[:,1]+np.repeat(gate,d//12,axis=1)*(vals[:,0]-vals[:,1])
    a=np.stack([mix,vals[:,1]],axis=1)
    norm_key='attention.LayerNorm' if k=='D' else 'attention.output.LayerNorm'
    t=ln(layer+norm_key,z[:,1:]+mm(proj,a))
    h=mm(layer+'intermediate.dense',t)
    cdf=np.fromiter(map(math.erfc,(-h/math.sqrt(2.)).flat),float,count=h.size)
    return ln(layer+'output.LayerNorm',t+mm(layer+'output.dense',.5*h*cdf.reshape(h.shape)))


def remote(controller,station,receipt,blocked):
    p=Path('bin/g-n182-'+station[:14])
    if p.is_symlink() or sha256(p.read_bytes()).hexdigest()!=station:
        raise ValueError('station')
    m=SimpleNamespace(**runpy.run_path(str(p)))
    _,s,_,_,study=m.context()
    api=s.api
    api.need(api.pin('g-n182',controller).resolve()==Path(__file__).resolve(),'runner')
    s.a.masked(['bin/g-batch-'+blocked[:14]])
    r=Path('relay')/(m.ID+'-relay.json')
    api.need(sha256(r.read_bytes()).hexdigest()==receipt,'sealed relay')
    row=json.loads(r.read_bytes())
    p=r.with_suffix('.npz')
    api.need(sha256(p.read_bytes()).hexdigest()==row['arrays_sha'],'arrays')
    with np.load(p,allow_pickle=False) as payload:
        a={k:payload[k] for k in payload.files}
    with np.load(api.pin('g-batch',row['packet']),allow_pickle=False) as req:
        u=req['private']
        api.need(int(req['Dlayer'])==int(req['Blayer'])==1,'depth')
    att=api.Attempt(s.rig,m.ID+'-reference-v2',controller)
    stats={}
    for i,(k,cam) in enumerate(zip('DB',m.cameras(s,study))):
        api.need(cam.sha==row['models'][k],'model')
        other='BD'[i]
        v=u[:,i].reshape(-1,16)
        for label,x,target,operand in [
               ('first',a['z'],a[k+'one'],v),
               ('second',np.concatenate(np.split(a[other+'bridge'],2,axis=2),axis=1),
                a[other+'two'],np.repeat(u[:,i],2,axis=0).reshape(-1,16)),
               ('mutation',a[other+'altered'][:,:,:16],a[other+'wrong'],v)]:
            x=x.reshape(-1,16)
            h=target.reshape(len(x),2,-1)
            errors=[]
            for j in range(0,len(x),32):
                s.rig.room()
                out=compute(cam.w,k,x[j:j+32],operand[j:j+32])
                errors.append(np.abs(h[j:j+32]-out))
            gap=np.vstack(errors)
            stats[k+label]=dict(count=len(x),maximum=float(gap.max()),rms=float(np.sqrt(np.mean(gap**2))))
    att.finish(station=station,receipt=receipt,blocked=blocked,stats=stats)


def local():
    import station_launch as l
    import shlex,subprocess
    sha=l.sha
    pilot=l.file('relay.json')
    seal=json.loads(l.file('result.json').read_bytes())['seal']
    l.check(not l.file('reference.json').exists() and
            l.git('show',seal+':'+str(pilot.relative_to(l.ROOT)))==pilot.read_bytes(),'seal')
    src=Path(__file__).resolve()
    l.check(l.git('show',l.rev()+':'+str(src.relative_to(l.ROOT)))==src.read_bytes(),'source')
    digest=l.send('n182',src.read_bytes())
    row=json.loads(pilot.read_bytes())
    mask=row['extras'][-1]
    opts=['PrivateNetwork=yes','NoNewPrivileges=yes','ProtectSystem=strict','PrivateDevices=yes',
          'MemoryMax=8G','MemoryHigh=6G','MemorySwapMax=0','RuntimeMaxSec=900','Nice=12',
          'IOSchedulingClass=idle','CPUAffinity=0-5','LimitCORE=0','UMask=0077','TasksMax=80']
    args=['systemd-run','--unit=neo-catcas-q38-n182-reference','--wait','--collect',
          '--uid=neo3000','--gid=neo3000','--setenv=OPENBLAS_NUM_THREADS=1',
          '--setenv=OMP_NUM_THREADS=1']+['-p'+v for v in opts]
    cmd=shlex.join(args)+' --working-directory="$PWD" -p"ReadWritePaths=$PWD/runs $PWD/relay" '
    cmd+='-p"InaccessiblePaths=$PWD/bin/g-batch-'+mask[:14]+'" '
    cmd+=shlex.join(['/usr/bin/python3','-B','-u','bin/g-n182-'+digest[:14],digest,row['controller'],
                     sha(pilot.read_bytes()),mask])
    root='cd ~neo3000/neo-inference && '
    subprocess.run(l.SSH+[root+cmd],check=True)
    raw=subprocess.check_output(l.SSH+[root+'cat relay/'+l.ID+'-reference-v2.json'])
    report=json.loads(raw)
    l.check(report['receipt']==sha(pilot.read_bytes()) and report['controller']==digest,'receipt')
    l.save('reference.json',raw)
    print(report['stats'])


if __name__=='__main__':
    if len(sys.argv)==1:
        local()
    else:
        remote(*sys.argv[1:])
