"""Local custodian. The draw and scoring program never go to CatCAS."""
from hashlib import sha256
from pathlib import Path
import io
import json
import os
import secrets
import subprocess
import sys

import numpy as np
import submit as launch
import reader as f
from study import calibration as historical
import engine as e
from engine import check
import loans

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[4]
N = f.N
DESIGN = ['design.json']
FIRST = ['first.json','first.npz']
PAID = ['paid.json','paid.npz']
OPEN = ['opening.json']


def git(*args):
    return subprocess.check_output(['git','-C',str(ROOT),*args])


def sha(b):
    return sha256(b).hexdigest()


def path(name):
    return ROOT/'lab'/(f.ID+'-'+name)


def read(name):
    return json.loads(path(name).read_bytes())


def encode(obj):
    return json.dumps(obj,sort_keys=True,separators=(',',':'),allow_nan=False).encode()+b'\n'


def publish(name,raw):
    final = path(name)
    tmp = final.with_name(final.name+'.pending')
    check(not final.exists() and not final.is_symlink(),'already present')
    with tmp.open('xb') as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    check(tmp.read_bytes()==raw,'stage')
    check(not final.exists() and not final.is_symlink(),'race')
    tmp.rename(final)
    check(final.read_bytes()==raw,'publication')


def arrays(name):
    with np.load(path(name),allow_pickle=False) as src:
        return {k:src[k] for k in src.files}


def image(key):
    # Independent two-segment scenes from the OP165 camera law, Q19 storage.
    rng = np.random.default_rng(int(key,16))
    grid = np.indices((4,4)).reshape(2,-1).T
    t = rng.uniform(-.3,3.3,(512,2,2,2))
    # Same iid law on the first half. Second half interpolates two
    # independent configurations of segment endpoints, lane by lane.
    ends = rng.uniform(-.3,3.3,(64,2,2,2,2))
    a = np.linspace(0,1,8)[None,:,None,None,None]
    seq = (1-a)*ends[:,0:1]+a*ends[:,1:2]
    t = np.concatenate([t,seq.reshape(t.shape)])
    u,d = t[:,:,0],t[:,:,1]-t[:,:,0]
    r = grid-u[:,:,None]
    a = np.clip((r*d[:,:,None]).sum(-1)/(d*d).sum(-1)[:,:,None],0,1)
    x = np.exp(-((r-d[:,:,None]*a[...,None])**2).sum(-1)/.38).sum(1)
    x -= x.mean(1,keepdims=True)
    x /= np.linalg.norm(x,axis=1,keepdims=True)
    return np.rint(x*524288).astype('<i4').reshape(N,8,16)


def calibration():
    # Original unreflected, answered views only. The other view is excluded.
    sys.path.insert(0,str(HERE.parent/'conjunction'))
    import replicate as r
    x,_ = r.verify_draw()
    t,end,_,_ = r.sender(x)
    _,idx,ok = r.grid(t,end,r.key('shuffle'))
    q = t['reply'][2::3].reshape(32,6,8,16)[:,2]
    keys = end.reshape(32,6,8,32)[:,2][ok]
    values = np.rint(q[ok]/32).astype('<i4')
    check(len(keys)==248 and values.shape==(248,16),'bank')
    u = f.unit(keys)
    d = u@u.T
    np.fill_diagonal(d,-np.inf)
    ix = np.argsort(-d,axis=1,kind='stable')[:,:3]
    cut = np.quantile(np.take_along_axis(d,ix,axis=1)[:,-1],.1)
    coh = f.norm(f.unit(values.astype(float))[ix].mean(1))
    m = np.column_stack([u,np.ones(len(u))])
    fit = np.linalg.solve(m.T@m+.01*np.diag([1.]*32+[0.]),m.T@(values/524288))
    return dict(cal=historical(),keys=keys.tolist(),values=values.tolist(),cut=float(cut),
                coherence=float(np.quantile(coh,.1)),ridge=fit.tolist(),
                permutation=np.random.default_rng(177).permutation(len(u)).tolist())


def states(keys):
    w = np.random.default_rng(int(keys['world'],16)).integers(4,size=(N,8))
    ok = np.random.default_rng(int(keys['noise'],16)).integers(4,size=(N,8,2))!=0
    return w,ok


def reports(keys,masks):
    w,ok = states(keys)
    return np.where(e.BITS[masks]&ok[...,None,:],e.CODE[w][...,None,:],-1).astype('i1')


def envelope(role,keys,cal):
    offset = 0 if role=='first' else 1
    pads = np.random.default_rng(int(keys['pads'],16)).bytes(32*8192)
    fields = dict(pads=np.frombuffer(pads[offset*131072:][:131072],'u1'))
    if not offset:
        fields.update(x=image(keys['image']),cal=np.frombuffer(encode(cal),'u1'))
    else:
        a = arrays('first.npz')
        fields.update(first=sha(path('first.npz').read_bytes()),seals=read('first.json')['seals'],
                      reports=reports(keys,a['masks']))
    buf = io.BytesIO()
    np.savez(buf,**fields)
    return buf.getvalue()


def pins(keys):
    return {k:sha(bytes.fromhex(v)) for k,v in keys.items()}


def rev():
    return git('rev-parse','HEAD').decode().strip()


def bind(commit,yes,no):
    check(len(commit)==40 and set(commit)<=set('abcdef0123456789'),'revision')
    git('merge-base','--is-ancestor',commit,rev())
    for f in yes:
        file = f if isinstance(f,Path) else path(f)
        check(not file.is_symlink() and file.read_bytes()==git('show',commit+':'+str(file.relative_to(ROOT))),str(f))
    for f in no:
        check(not git('ls-tree',commit,'--',str(path(f).relative_to(ROOT))),'early disclosure')


def codes():
    base = HERE.parent/'decision'
    return sorted(HERE.glob('*.py'))+[HERE/'PROTOCOL.md']+[
        base/k for k in ('engine.py','loans.py','study.py','score.py','launch.py')]


def draw():
    bind(rev(),codes(),DESIGN+FIRST+PAID+OPEN)
    check(not any(path(k).exists() for k in DESIGN+FIRST+PAID+OPEN),'spent')
    check(np.__version__=="2.3.5","local NumPy")
    cal = calibration()
    keys = {k:secrets.token_hex(32) for k in ('image','pads','world','noise')}
    pack = envelope('first',keys,cal)
    # Outside the public index until both predictions are committed.
    publish('opening.json',encode(keys))
    publish('design.json',encode(dict(id=f.ID,code=rev(),commitments=pins(keys),
              numpy=np.__version__,calibration=cal,first=sha(pack),questions=sha(e.Q.tobytes()),
              files={x.name:sha(x.read_bytes()) for x in codes()})))


def verify(role,commit):
    d,keys = read('design.json'),read('opening.json')
    bind(d['code'],codes(),DESIGN+FIRST+PAID+OPEN)
    git('merge-base','--is-ancestor',d['code'],commit)
    check(d['commitments']==pins(keys) and len(set(keys.values()))==4 and
          d['numpy']==np.__version__ and d['questions']==sha(e.Q.tobytes()) and
          d['files']=={x.name:sha(x.read_bytes()) for x in codes()},'commitments')
    bind(commit,DESIGN+(FIRST if role=='paid' else []),PAID+OPEN+([] if role=='paid' else FIRST))
    pack = envelope(role,keys,d['calibration'])
    if role=='first':
        check(sha(pack)==d['first'],'binding')
    return pack


def fetch(role):
    for suffix in ('.json','.npz'):
        name = role+suffix
        b = subprocess.check_output(launch.SSH+['cd ~neo3000/neo-inference && cat relay/'+f.ID+'-'+name])
        if suffix=='.json':
            check(json.loads(b)['id']==f.ID+'-'+role and 'resources' in json.loads(b),'unfinished')
        else:
            check(read(role+'.json')['arrays_sha']==sha(b),'wire')
        if path(name).exists():
            check(b==path(name).read_bytes(),'changed')
        else:
            publish(name,b)


def run(role):
    check(role in ('first','paid') and not path(role+'.json').exists(),'role')
    commit = rev()
    if role=='paid':
        audit('first')
    launch.run(role,commit,verify(role,commit))
    fetch(role)
    audit(role)


def audit(role):
    r = read(role+'.json')
    pack = verify(role,r['revision'])
    check(r['firmware']=='d6a307fc37804c4cc62f1f1f15c9da1a932d8efe576a1124e397f46e6346a8d7'
          and r['transport']==sha((HERE.parent/'certified/rig166.py').read_bytes()),'transport')
    check(r['packet']==sha(pack) and r['arrays_sha']==sha(path(role+'.npz').read_bytes())
          and r['id']==f.ID+'-'+role,'payload')
    for field,name in zip(('controller','algebra','loans','reader'),launch.FILES):
        check(r[field]==sha((HERE/name).read_bytes()),'code')
    a = arrays(role+'.npz')
    check(all(len(v)==N and np.isfinite(v).all() for v in a.values()) and
          [loans.seal({k:v[i] for k,v in a.items()}) for i in range(N)]==r['seals'],'pre-return')
    with np.load(io.BytesIO(pack),allow_pickle=False) as data:
        pads = data['pads'].tobytes()
        if role=='first':
            x = data['x']
            check(r['receiver']=='158be5eb943f82954065e78f01caae4a08cf984717e7a26a6a601af91d1c2ed1'
                  and r['decoder']==sha((HERE.parent/'receiver/decoder.py').read_bytes())
                  and r['arrays']==json.loads((ROOT/'lab/neo-infinity-frames-174-read.json').read_bytes())['arrays']
                  and r['worker']=='288b62688bd3346ba76cbf40ac7d32193c710c8c572fbf71f87d82d85628e135'
                  and r['io'][0]['steps']==8*N+8 and r['decoder_error']<1e-11 and r['j_error']<2e-5,'model')
            bank = read('design.json')['calibration']
            rebuilt = []
            payloads = []
            for i in range(N):
                j = a['message'][i]
                # Independent stable rank check, including ties.
                A = np.array(bank['keys'])
                K = (j@A.T)/np.outer(np.linalg.norm(j,axis=1),np.linalg.norm(A,axis=1))
                ix = np.argsort(-K,axis=1,kind='stable')[:,:3]
                check(np.array_equal(a['index'][i],ix),'rank')
                rows = f.table_rows(bank,ix)
                payloads.append(rows)
                h = f.predict(x[i],j,a['z'][i],a['base'][i],bank,rows)
                h['row_digest'] = np.frombuffer(sha256(rows.tobytes()).digest(),'u1')
                rebuilt.append(h)
            expected = {k:np.stack([r[k] for r in rebuilt]) for k in rebuilt[0]}
        else:
            prev = arrays('first.npz')
            expected = f.paid(prev,prev['masks'],data['reports'])
            x = np.stack([loans.pack(v) for v in data['reports']])
    for k,v in expected.items():
        if k in ('mass','third','coherence','directions'):
            check(np.allclose(a[k],v,rtol=0,atol=2e-12),'float replay '+k)
        else:
            check(np.array_equal(a[k],v),'clean replay '+k)
    res = r['resources']
    check(len(r['events'])==N//8 and res['oom']==res['swap']==0 and
          all(int(res['memory_events'][k])==0 for k in ('high','max','oom','oom_kill')),'resources')
    sys.path.insert(0,str(HERE.parent/'certified'))
    import checkwire as cw
    traffic = []
    for b,event in enumerate(r['events']):
        observed = []
        jobs = []
        for i in range(b*8,b*8+8):
            if role=='first':
                def select(value,i=i):
                    check(np.array_equal(value,x[i]),'cue')
                    return payloads[i]
                jobs.append(f.lease(x[i],select,observed.append))
            else:
                jobs.append(loans.job(x[i],observed.append))
        seed = (17701 if role=='first' else 17721)+b
        rows,cost = cw.boot(event,pads[b*8192:(b+1)*8192],seed,8,0,jobs,None)
        check(len(observed)==8 and all(m==255 and not st.any() for m,_,st,_,_ in rows),'route')
        targets = payloads if role=='first' else x
        check(np.array_equal(observed,targets[b*8:b*8+8]),'returned rows')
        traffic.append(cost)
    print(role,N,'loans verified, bytes',np.sum(traffic,0).tolist())


if __name__=='__main__':
    action, = sys.argv[1:]
    if action=='draw':
        draw()
    else:
        run(action)
