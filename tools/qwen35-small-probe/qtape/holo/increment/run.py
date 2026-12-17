"""One isolated CPU acquisition. Transport supplies immutable sources in a zip."""
import hashlib
import io
import json
import os
from pathlib import Path
import sys
import time
import numpy as np

import attention
import evaluate
import patch

P=Path
WEIGHT=P('bin/mini-six-53aa51172d142c')


def save(path,data):
    target=P(path)
    tmp=target.with_suffix(target.suffix+'.pending')
    if target.exists() or target.is_symlink():
        raise ValueError('already captured')
    h=hashlib.sha256(data).digest()
    with tmp.open('xb') as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    if hashlib.sha256(tmp.read_bytes()).digest()!=h:
        raise ValueError('pending')
    tmp.rename(target)
    if hashlib.sha256(target.read_bytes()).digest()!=h:
        raise ValueError('final')
    return h.hex()


def main():
    import minilm
    import neural
    check=evaluate.check
    check(os.uname().nodename=='catcas' and os.getuid()==os.geteuid()==1000,'machine')
    cg=P('/sys/fs/cgroup')/P('/proc/self/cgroup').read_text().strip().split('::')[-1].lstrip('/')
    read=lambda n:int((cg/n).read_text())
    check(cg.name=='neo-increment-v1.service' and read('memory.max')==3*2**30 and read('memory.swap.max')==0,'job')
    check(int(P('/proc/meminfo').read_text().split('MemAvailable:')[1].split()[0])>10*2**20,'room')
    check(len(sys.argv)==3,'args')
    study=P('runs/neo-increment-v1')
    stream=P(sys.argv[1]).read_bytes()
    check(hashlib.sha256(stream).hexdigest()==sys.argv[2] and len(stream)==800*65,'panel')
    x=np.frombuffer(stream,dtype=np.uint8,count=800*64).reshape(800,64).copy()
    check(len(np.unique(x,axis=0))==800 and (patch.parts(x)[500:,3].sum(1)>0).all(),'pairing')
    check(not WEIGHT.is_symlink(),'model')
    w=minilm.weights(WEIGHT)
    save(study.with_suffix('.start'),sys.argv[2].encode())
    start=time.monotonic()
    p=patch.run(x)
    split=time.monotonic()
    m=attention.run(w,neural,x)
    end=time.monotonic()
    fields={}
    trace={}
    for name,group in [('native',p),('mini',m)]:
        fields[name]={k:v for k,v in group.items() if not isinstance(v,np.ndarray)}
        trace.update({name+'_'+k:v for k,v in group.items() if isinstance(v,np.ndarray)})
    buf=io.BytesIO()
    np.savez(buf,**trace)
    fields['trace']=save(study.with_suffix('.npz'),buf.getvalue())
    y=np.frombuffer(stream,dtype=np.uint8,offset=800*64)
    check(np.array_equal(np.bincount(y[:500]),np.full(10,50)) and
          np.array_equal(np.bincount(y[500:]),np.full(10,30)),'labels')
    fields['score']=evaluate.score(x,y,p,m)
    events=dict((k,int(v)) for k,v in (line.split() for line in (cg/'memory.events').read_text().splitlines()))
    fields['service']=dict(peak=read('memory.peak'),swap=read('memory.swap.peak'),events=events,
                           native_seconds=split-start,mini_seconds=end-split)
    fields.update(worker=hashlib.sha256(P(sys.argv[0]).read_bytes()).hexdigest(),
                  weights=minilm.CHECKPOINT,panel=sys.argv[2],numpy=np.__version__)
    check(not (read('memory.swap.peak') or events['oom'] or events['oom_kill']),'service')
    save(study.with_suffix('.json'),(json.dumps(fields,sort_keys=True,allow_nan=False)+'\n').encode())


if __name__=='__main__':
    main()
