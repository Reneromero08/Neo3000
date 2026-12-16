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
import engine as e
from engine import check
import loans
import launch

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[4]
BASE = '36d59abd3ef2b1e82b1f0ca5ee8555602eb650b7'
DESIGN = ['design.json']
FIRST = ['first.json','first.npz']
PAID = ['paid.json','paid.npz']
OPEN = ['opening.json']


def git(*args):
    return subprocess.check_output(['git','-C',str(ROOT),*args])


def sha(b):
    return sha256(b).hexdigest()


def path(name):
    return ROOT/'lab'/(e.ID+'-'+name)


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
    u,d = t[:,:,0],t[:,:,1]-t[:,:,0]
    r = grid-u[:,:,None]
    a = np.clip((r*d[:,:,None]).sum(-1)/(d*d).sum(-1)[:,:,None],0,1)
    x = np.exp(-((r-d[:,:,None]*a[...,None])**2).sum(-1)/.38).sum(1)
    x -= x.mean(1,keepdims=True)
    x /= np.linalg.norm(x,axis=1,keepdims=True)
    return np.rint(x*524288).astype('<i4').reshape(64,8,16)


def calibration():
    # Original unreflected, answered views only. The other view is excluded.
    sys.path.insert(0,str(HERE.parent/'conjunction'))
    import replicate as r
    x,_ = r.verify_draw()
    t,end,_,_ = r.sender(x)
    _,idx,ok = r.grid(t,end,r.key('shuffle'))
    q = t['reply'][2::3].reshape(32,6,8,16)[:,2]
    truth = e.raw(np.rint(q/32).astype('<i4'))
    out = {}
    for name,z in r.prediction().items():
        v = z[np.argsort(idx),0].reshape(32,8,16)
        out['j' if name=='residual' else name] = e.calibrate(v,truth,ok)
    check(int(ok.sum())==248,'calibration')
    return out


def states(keys):
    w = np.random.default_rng(int(keys['world'],16)).integers(4,size=(64,8))
    ok = np.random.default_rng(int(keys['noise'],16)).integers(4,size=(64,8,2))!=0
    return w,ok


def reports(keys,masks):
    w,ok = states(keys)
    return np.where(e.BITS[masks]&ok[...,None,:],e.CODE[w][...,None,:],-1).astype('i1')


def envelope(role,keys,cal):
    offset = 0 if role=='first' else 1
    pads = np.random.default_rng(int(keys['pads'],16)).bytes(16*8192)
    fields = dict(pads=np.frombuffer(pads[offset*65536:][:65536],'u1'))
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
    return sorted(HERE.glob('*.py'))+[HERE/'PROTOCOL.md']


def draw():
    bind(rev(),codes(),DESIGN+FIRST+PAID+OPEN)
    check(not any(path(k).exists() for k in DESIGN+FIRST+PAID+OPEN),'spent')
    cal = calibration()
    keys = {k:secrets.token_hex(32) for k in ('image','pads','world','noise')}
    pack = envelope('first',keys,cal)
    # Outside the public index until both predictions are committed.
    publish('opening.json',encode(keys))
    publish('design.json',encode(dict(id=e.ID,code=rev(),commitments=pins(keys),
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
        b = subprocess.check_output(launch.SSH+['cd ~neo3000/neo-inference && cat relay/'+e.ID+'-'+name])
        if suffix=='.json':
            check(json.loads(b)['id']==e.ID+'-'+role and 'resources' in json.loads(b),'unfinished')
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
          and r['id']==e.ID+'-'+role,'payload')
    for field,name in zip(('controller','algebra','loans'),launch.FILES):
        check(r[field]==sha((HERE/name).read_bytes()),'code')
    a = arrays(role+'.npz')
    check(all(len(v)==64 and np.isfinite(v).all() for v in a.values()) and
          [loans.seal({k:v[i] for k,v in a.items()}) for i in range(64)]==r['seals'],'pre-return')
    with np.load(io.BytesIO(pack),allow_pickle=False) as f:
        pads = f['pads'].tobytes()
        if role=='first':
            x = f['x']
            check(r['receiver']=='158be5eb943f82954065e78f01caae4a08cf984717e7a26a6a601af91d1c2ed1'
                  and r['decoder']==sha((HERE.parent/'receiver/decoder.py').read_bytes())
                  and r['arrays']==json.loads((ROOT/'lab/neo-infinity-frames-174-read.json').read_bytes())['arrays']
                  and r['worker']=='288b62688bd3346ba76cbf40ac7d32193c710c8c572fbf71f87d82d85628e135'
                  and r['io'][0]['steps']==520 and r['decoder_error']<1e-11 and r['j_error']<2e-5,'model')
            h = e.hypotheses(x,a['z'],a['base'],read('design.json')['calibration'])
            expected = dict(**h,masks=e.choose(h))
        else:
            prev = arrays('first.npz')
            h = {k:prev[k] for k in ('raw','j','linear','q14','shuffled')}
            expected = e.finish(h,prev['masks'],f['reports'])
            x = np.stack([loans.pack(v) for v in f['reports']])
    for k,v in expected.items():
        check(np.array_equal(a[k],v),'clean replay '+k)
    check(len(r['events'])==8 and r['resources']['oom']==r['resources']['swap']==0,'resources')
    sys.path.insert(0,str(HERE.parent/'certified'))
    import checkwire as cw
    traffic = []
    for b,event in enumerate(r['events']):
        observed = []
        jobs = [loans.job(v,lambda x:observed.append(x.copy())) for v in x[b*8:b*8+8]]
        rows,cost = cw.boot(event,pads[b*8192:(b+1)*8192],(17601 if role=='first' else 17611)+b,8,0,jobs,None)
        check(len(observed)==8 and all(m==255 and not st.any() for m,_,st,_,_ in rows),'route')
        traffic.append(cost)
    print(role,'64 loans verified, bytes',np.sum(traffic,0).tolist())


if __name__=='__main__':
    action, = sys.argv[1:]
    if action=='draw':
        draw()
    else:
        run(action)
