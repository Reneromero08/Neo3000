"""Local-only keys, stage guards, historical assets and independent wire replay."""
import io
import json
from pathlib import Path
import secrets
import subprocess
import sys
import numpy as np
import submit
import study
import reduce179 as fit
from reduce179 import HERE, ROOT
import compact as c
from engine import check
from study import sha, encode, git, rev
import loans

FIT = ['fit.json']
DESIGN = ['design.json']
ENC = ['encode.json','encode.npz']
READ = ['read.json','read.npz']
OPEN = ['opening.json']
RESULT = ['results.json']


def path(k):
    return ROOT/'lab'/(c.ID+'-'+k)


def load(k):
    return json.loads(path(k).read_bytes())


def pack(**arrays):
    buf = io.BytesIO()
    np.savez(buf,**arrays)
    return buf.getvalue()


def arrays(k):
    if k=='fit':
        return regenerate()
    with np.load(path(k+'.npz'),allow_pickle=False) as src:
        result = {name:src[name] for name in src.files}
    for x in result.values():
        check(np.isfinite(x).all(),'array')
        x.setflags(write=False)
    return result


def publish(k,raw):
    final = path(k)
    tmp = final.with_name(final.name+'.pending')
    check(not final.exists() and not final.is_symlink(),'spent')
    with tmp.open('xb') as stream:
        stream.write(raw)
        stream.flush()
        import os
        os.fsync(stream.fileno())
    check(tmp.read_bytes()==raw and not final.exists() and not final.is_symlink(),'stage')
    tmp.rename(final)
    check(final.read_bytes()==raw,'publication')


def sources():
    return sorted(HERE.glob('*.py'))+[HERE/'PROTOCOL.md']+[
        HERE.parent/'decision'/k for k in ('study.py','launch.py','loans.py','engine.py','score.py')]


def bind(commit,yes,no):
    check(len(commit)==40 and set(commit)<=set('abcdef0123456789'),'revision')
    git('merge-base','--is-ancestor',commit,rev())
    for name in yes:
        file = name if isinstance(name,Path) else path(name)
        rel = str(file.relative_to(ROOT))
        check(not file.is_symlink() and git('show',commit+':'+rel)==file.read_bytes(),rel)
    for name in no:
        check(not git('ls-tree',commit,'--',str(path(name).relative_to(ROOT))),'early publication')


from functools import lru_cache


@lru_cache(maxsize=1)
def regenerate():
    meta = load('fit.json')
    bank,log = fit.fitbank()
    check(meta['sha']==sha(pack(**bank)) and meta['selection']==log and
          meta['models']=={k:[v.nbytes,sha(v.tobytes())] for k,v in bank.items()},'rebuild')
    return bank


def prepare():
    bind(rev(),sources(),FIT+DESIGN+ENC+READ+OPEN+RESULT)
    models,choices = fit.fitbank()
    raw = pack(**models)
    publish('fit.json',encode(dict(code=rev(),selection=choices,history=fit.PINS,scipy=fit.scipy.__version__,
            sha=sha(raw),models={k:[v.nbytes,sha(v.tobytes())] for k,v in models.items()})))


def images(keys):
    # New independent 2- and 3-stroke scenes, with identical Q19 camera law.
    normal = study.image(keys['two'])
    rng = np.random.default_rng(int(keys['three'],16))
    t = rng.uniform(-.3,3.3,(512,3,2,2))
    grid = np.indices((4,4)).reshape(2,-1).T
    u,d = t[:,:,0],t[:,:,1]-t[:,:,0]
    r = grid-u[:,:,None]
    a = np.clip((r*d[:,:,None]).sum(-1)/(d*d).sum(-1)[:,:,None],0,1)
    x = np.exp(-((r-d[:,:,None]*a[...,None])**2).sum(-1)/.38).sum(1)
    x -= x.mean(1,keepdims=True)
    shifted = np.rint(c.unit(x)*524288).astype('<i4').reshape(64,8,16)
    return np.vstack((normal,shifted))


def commitments(keys):
    return {k:sha(bytes.fromhex(v)) for k,v in keys.items()}


def draw():
    bind(rev(),FIT+sources(),DESIGN+ENC+READ+OPEN+RESULT)
    check(np.__version__=='2.3.5' and not any(path(k).exists() for k in DESIGN+ENC+READ+OPEN+RESULT),'spent')
    keys = {k:secrets.token_hex(32) for k in ('two','three','pads')}
    publish('opening.json',encode(keys))
    publish('design.json',encode(dict(id=c.ID,fit=rev(),pins=commitments(keys),
           source=sha(pack(x=images(keys))),numpy=np.__version__)))


def verify(role,commit):
    d,meta,keys = load('design.json'),load('fit.json'),load('opening.json')
    bind(meta['code'],sources(),FIT+DESIGN+ENC+READ+OPEN+RESULT)
    bind(d['fit'],FIT+sources(),DESIGN+ENC+READ+OPEN+RESULT)
    git('merge-base','--is-ancestor',meta['code'],d['fit'])
    git('merge-base','--is-ancestor',d['fit'],commit)
    check(role in ('encode','read') and d['pins']==commitments(keys)
          and d['numpy']==np.__version__ and d['id']==c.ID and len(set(keys.values()))==3,'design')
    bind(commit,DESIGN+FIT+(ENC if role=='read' else []),READ+OPEN+RESULT+([] if role=='read' else ENC))
    check(arrays('fit') and meta['history']==fit.PINS,'fit custody')
    if role=='encode':
        raw = pack(x=images(keys))
        check(sha(raw)==d['source'],'draw')
        return raw,'none'
    pads = np.random.default_rng(int(keys['pads'],16)).bytes(17*8192)
    return pack(J=arrays('encode')['J'],pads=np.frombuffer(pads,'u1'),**arrays('fit')),d['source']


def fetch(role):
    for ext in ('.json','.npz'):
        name = role+ext
        data = subprocess.check_output(submit.SSH+['cd ~neo3000/neo-inference && cat relay/'+c.ID+'-'+name])
        if ext=='.json':
            check('resources' in json.loads(data),'unfinished')
        else:
            check(sha(data)==load(role+'.json')['arrays_sha'],'download')
        if path(name).exists():
            check(data==path(name).read_bytes(),'modified')
        else:
            publish(name,data)


def audit(role):
    r = load(role+'.json')
    raw,block = verify(role,r['revision'])
    check(r['packet']==sha(raw) and r['arrays_sha']==sha(path(role+'.npz').read_bytes())
          and r['id']==c.ID+'-'+role,'identity')
    for tag,src in zip(('controller','algebra','loans','reader'),submit.FILES,strict=True):
        check(r[tag]==sha((HERE/src).read_bytes()),tag)
    check(r['transport']==sha((HERE.parent/'certified/rig166.py').read_bytes()) and
          r['firmware']=='d6a307fc37804c4cc62f1f1f15c9da1a932d8efe576a1124e397f46e6346a8d7','transport')
    res = r['resources']
    check(res['swap']==res['oom']==0 and all(int(res['memory_events'][k])==0
          for k in ('high','max','oom','oom_kill')),'pressure')
    a = arrays(role)
    if role=='encode':
        check(set(a)=={'J'} and a['J'].shape==(128,8,32) and a['J'].dtype=='<f8' and
              r['worker']=='288b62688bd3346ba76cbf40ac7d32193c710c8c572fbf71f87d82d85628e135'
              and r['io'][0]['steps']==1032 and r['j_error']<2e-5,'sender')
        return
    check(block==r['blocked'] and r['receiver']=='158be5eb943f82954065e78f01caae4a08cf984717e7a26a6a601af91d1c2ed1'
          and r['decoder']==sha((HERE.parent/'receiver/decoder.py').read_bytes())
          and r['arrays']==json.loads((ROOT/'lab/neo-infinity-frames-174-read.json').read_bytes())['arrays']
          and r['decoder_error']<1e-11 and len(r['events'])==16,'freeze')
    bank = arrays('fit')
    check(a['directions'][:,0].tobytes()==a['directions'][:,1].tobytes()
          and a['prob'][:,0].tobytes()==a['prob'][:,1].tobytes(),'exact compression')
    check({k:sha(v.tobytes()) for k,v in bank.items()}==r['bank'],'readout mutation')
    j = arrays('encode')['J']
    check([loans.seal({k:v[i] for k,v in a.items()}) for i in range(128)]==r['seals'],'seals')
    for i,row in enumerate(j):
        directions,prob = c.read(row,a['z'][i],bank)
        check(np.allclose(directions,a['directions'][i],atol=1e-10,rtol=0) and
              np.array_equal(prob,a['prob'][i]) and a['wire'][i].tobytes().hex()==sha(row.tobytes()),'plain replay')
    sys.path.insert(0,str(HERE.parent/'certified'))
    import checkwire as cw
    with np.load(io.BytesIO(raw),allow_pickle=False) as packet:
        pads = packet['pads'].tobytes()
    obs = []
    trace,cost = cw.boot(r['install'],pads[:8192],17917,16,0,c.install_jobs(bank,obs),None)
    check(len(trace)==240 and all(m==255 and not st.any() for m,_,st,_,_ in trace),'asset route')
    loaded = c.install(obs,bank)
    check(all(loaded[k].tobytes()==v.tobytes() for k,v in bank.items()),'tape load')
    check(len({ev['owner'] for ev in [r['install'],*r['events']]})==17,'distinct owners')
    pads = pads[8192:]
    traffic = [cost]
    for b,ev in enumerate(r['events']):
        obs = []
        jobs = [c.lease(chunk,obs.append) for row in j[8*b:8*b+8] for chunk in c.split(row)]
        trace,cost = cw.boot(ev,pads[8192*b:8192*(b+1)],17901+b,16,0,jobs,None)
        check(len(obs)==16 and len(trace)==240 and all(m==255 and not st.any()
              for m,_,st,_,_ in trace),'wire')
        for i in range(8):
            check(c.join(obs[2*i:2*i+2]).tobytes()==j[b*8+i].tobytes(),'lossless J')
        traffic.append(cost)
    print('272 loans verified, bytes',np.sum(traffic,axis=0).tolist())


def run(role):
    check(role in ('encode','read') and not path(role+'.json').exists(),'role')
    if role=='read':
        audit('encode')
    commit = rev()
    submit.run(role,commit,*verify(role,commit))
    fetch(role)
    audit(role)


if __name__=='__main__':
    action, = sys.argv[1:]
    if action=='fit':
        prepare()
    elif action=='draw':
        draw()
    else:
        run(action)
