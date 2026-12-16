"""Separate post-seal recipient check. Reuse the independent 182 binary64 kernel."""
from hashlib import sha256
import sys
import json
from pathlib import Path
import numpy as np
import runpy
ID='neo-infinity-swap-184'


def remote(controller,prior,kernel,blocked,*receipts):
    path=Path('bin/g-n182-'+prior[:14])
    if path.is_symlink() or sha256(path.read_bytes()).hexdigest()!=prior:
        raise ValueError('station')
    m=runpy.run_path(str(path))
    _,s,_,_,study=m['context']()
    api=s.api
    api.need(api.pin('g-n182',controller).resolve()==Path(__file__).resolve(),'runner')
    s.a.masked(['bin/g-batch-'+blocked[:14]])
    reference=api.load('g-n182',kernel)
    att=api.Attempt(s.rig,ID+'-precision',controller)
    cameras=m['cameras'](s,study)
    stats={}
    for role,digest in zip(('relay','swap-relay'),receipts,strict=True):
        r=Path('relay')/(ID+'-'+role+'.json')
        api.need(sha256(r.read_bytes()).hexdigest()==digest,'sealed')
        row=json.loads(r.read_bytes())
        p=r.with_suffix('.npz')
        api.need(sha256(p.read_bytes()).hexdigest()==row['arrays_sha'],'arrays')
        with np.load(p,allow_pickle=False) as payload:
            a={k:payload[k] for k in payload.files}
        with np.load(api.pin('g-batch',row['packet']),allow_pickle=False) as req:
            u=req['private']
            api.need(int(req['Dlayer'])==int(req['Blayer'])==1,'depth')
        for i,(k,cam) in enumerate(zip('DB',cameras)):
            api.need(cam.sha==row['models'][k],'model')
            other='BD'[i]
            v=u[:,i].reshape(-1,16)
            bridge=a[other+'bridge']
            second=np.concatenate([bridge[:,:,:16],bridge[:,:,16:]],axis=1)
            for label,x,target,operand in [
                ('first',a['z'],a[k+'one'],v),
                ('second',second,a[other+'two'],np.tile(u[:,i],(1,2,1)).reshape(-1,16)),
                ('mutation',a[other+'altered'][:,:,:16],a[other+'wrong'],v)]:
                x=x.reshape(-1,16)
                h=target.reshape(len(x),2,-1)
                errors=[]
                for j in range(0,len(x),32):
                    s.rig.room()
                    out=reference.compute(cam.w,k,x[j:j+32],operand[j:j+32])
                    errors.append(np.abs(h[j:j+32]-out))
                gap=np.vstack(errors)
                stats[role+'-'+k+label]=dict(count=len(x),maximum=float(gap.max()),
                                              rms=float(np.sqrt(np.mean(gap**2))))
    att.finish(kernel=kernel,prior=prior,receipts=receipts,blocked=blocked,stats=stats)


def local():
    from heads184 import l,file,save,meta,Q
    OLD=Q.parent/"neutral182"
    import shlex,subprocess
    seal=meta('result')['history'][-1]
    receipts=[]
    for role in ['relay','swap-relay']:
        p=file(role+'.json')
        l.check(l.git('show',seal+':'+str(p.relative_to(l.ROOT)))==p.read_bytes(),'seal')
        receipts.append(l.sha(p.read_bytes()))
    paths=[Path(__file__).resolve(),OLD/'station.py',OLD/'reference182.py']
    for p in paths:
        l.check(l.git('show',l.rev()+':'+str(p.relative_to(l.ROOT)))==p.read_bytes(),'source')
    l.check(not file('precision.json').exists(),'spent')
    digest,prior,kernel=[l.send('n182',p.read_bytes()) for p in paths]
    mask=meta('design')['blind']
    opts=['PrivateNetwork=yes','NoNewPrivileges=yes','ProtectSystem=strict','PrivateDevices=yes',
          'MemoryMax=8G','MemoryHigh=6G','MemorySwapMax=0','RuntimeMaxSec=900','Nice=12',
          'IOSchedulingClass=idle','CPUAffinity=0-5','LimitCORE=0','UMask=0077','TasksMax=80']
    args=['systemd-run','--unit=neo-catcas-q38-n184-precision','--wait','--collect',
          '--uid=neo3000','--gid=neo3000','--setenv=OPENBLAS_NUM_THREADS=1',
          '--setenv=OMP_NUM_THREADS=1']+['-p'+v for v in opts]
    cmd=shlex.join(args)+' --working-directory="$PWD" -p"ReadWritePaths=$PWD/runs $PWD/relay" '
    cmd+='-p"InaccessiblePaths=$PWD/bin/g-batch-'+mask[:14]+'" '
    cmd+=shlex.join(['/usr/bin/python3','-B','-u','bin/g-n182-'+digest[:14],digest,prior,kernel,
                     mask,*receipts])
    root='cd ~neo3000/neo-inference && '
    subprocess.run(l.SSH+[root+cmd],check=True)
    raw=subprocess.check_output(l.SSH+[root+'cat relay/'+ID+'-precision.json'])
    report=json.loads(raw)
    l.check(report['receipts']==receipts and report['controller']==digest and
            report['kernel']==kernel and report['prior']==prior and report['blocked']==mask,'receipt')
    save('precision.json',raw)
    print(len(report['stats']),'groups',max(v['maximum'] for v in report['stats'].values()))


if __name__=='__main__':
    if len(sys.argv)==1:
        local()
    else:
        remote(*sys.argv[1:])
