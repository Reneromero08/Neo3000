"""Local custodian only. Separate irreversible draw, encode, query, read and open."""
from pathlib import Path
import io
import json
import secrets
import subprocess
import sys
import numpy as np
import submit180 as submit
from study import ROOT, git, rev, encode, sha, image
from engine import check
import loans
import edges as e
import driver

HERE = Path(__file__).resolve().parent
H = HERE.parent
sys.path.insert(0,str(H/'compact179'))
import compact as wire

DESIGN = ['design.json']
ENC = ['encode.json','encode.npz']
QUERY = ['query.json']
READ = ['read.json','read.npz']
KEYS = ['source.json','late.json']
RESULT = ['results.json']
ALL = DESIGN+ENC+QUERY+READ+KEYS+RESULT


def sources():
    return [HERE/k for k in ('trial.py','edges.py','driver.py','submit180.py','PROTOCOL.md',
                             'score180.py','pilot.py')] + [H/k for k in (
        'decision/study.py','decision/launch.py','decision/loans.py','decision/engine.py',
        'compact179/compact.py','compact179/driver.py','receiver/decoder.py',
        'receiver/continuation.py','receiver/mp_trace.py','certified/rig166.py','certified/checkwire.py')]


def path(k):
    return ROOT/'lab'/(e.ID+'-'+k)


def load(k):
    return json.loads(path(k).read_bytes())


def publish(k,b):
    with path(k).open('xb') as f:
        f.write(b)
    check(path(k).read_bytes()==b,'publication')


def bind(commit,yes,no):
    check(len(commit)==40 and not set(commit)-set('abcdef0123456789'),'commit')
    git('merge-base','--is-ancestor',commit,rev())
    for f in sources()+[path(k) for k in yes]:
        check(not f.is_symlink() and git('show',commit+':'+str(f.relative_to(ROOT)))==f.read_bytes(),str(f))
    for k in no:
        check(not git('ls-tree',commit,'--',str(path(k).relative_to(ROOT))),'premature '+k)


def pack(**data):
    f = io.BytesIO()
    np.savez(f,**data)
    return f.getvalue()


def arrays(role):
    with np.load(path(role+'.npz'),allow_pickle=False) as t:
        a = {k:t[k] for k in t.files}
    for v in a.values():
        check(np.isfinite(v).all(),'finite')
        v.setflags(write=False)
    return a


def cues():
    return image(load('source.json')['seed'])[:e.N]


def late():
    keys = load('late.json')
    g = np.random.default_rng(int(keys['axes'],16))
    a = g.normal(size=(e.N,4,2,16))
    a[:,:,0] /= np.linalg.norm(a[:,:,0],axis=-1,keepdims=True)
    a[:,:,1] -= (a[:,:,0]*a[:,:,1]).sum(-1,keepdims=True)*a[:,:,0]
    a[:,:,1] /= np.linalg.norm(a[:,:,1],axis=-1,keepdims=True)
    pads = np.random.default_rng(int(keys['pads'],16)).bytes(8192*(e.N//8))
    return a,np.frombuffer(pads,'u1')


def draw():
    bind(rev(),[],ALL)
    check(not any(path(k).exists() for k in ALL) and np.__version__=='2.3.5','spent or NumPy')
    publish('source.json',encode(dict(seed=secrets.token_hex(32))))
    publish('design.json',encode(dict(code=rev(),key=sha(path('source.json').read_bytes()),
           packet=sha(pack(x=cues())),numpy=np.__version__)))


def query():
    bind(rev(),DESIGN+ENC,QUERY+READ+KEYS+RESULT)
    check(not path('late.json').exists() and not path('query.json').exists(),'spent')
    audit('encode')
    publish('late.json',encode({k:secrets.token_hex(32) for k in ('axes','pads')}))
    a,pads = late()
    publish('query.json',encode(dict(encoded=rev(),key=sha(path('late.json').read_bytes()),
           packet=sha(pack(J=arrays('encode')['J'],axes=a,pads=pads)))))


def verify(role,commit):
    design = load('design.json')
    bind(design['code'],[],ALL)
    check(design['key']==sha(path('source.json').read_bytes()) and
          design['numpy']==np.__version__ and sha(pack(x=cues()))==design['packet'],'source')
    if role=='encode':
        bind(commit,DESIGN,ENC+QUERY+READ+KEYS+RESULT)
        return pack(x=cues()),'none'
    check(role=='read','role')
    bind(commit,DESIGN+ENC+QUERY,READ+KEYS+RESULT)
    q = load('query.json')
    bind(q['encoded'],DESIGN+ENC,QUERY+READ+KEYS+RESULT)
    git('merge-base','--is-ancestor',q['encoded'],commit)
    axes,pads = late()
    raw = pack(J=arrays('encode')['J'],axes=axes,pads=pads)
    check(sha(path('late.json').read_bytes())==q['key'] and sha(raw)==q['packet'],'late packet')
    return raw,design['packet']


def fetch(role):
    check(role in ('encode','read'),'role')
    for ext in ('.json','.npz'):
        k = role+ext
        raw = subprocess.check_output(submit.SSH+['cd ~neo3000/neo-inference && cat relay/'+e.ID+'-'+k])
        if ext=='.json':
            check('resources' in json.loads(raw),'not finished')
        else:
            check(sha(raw)==load(role+'.json')['arrays_sha'],'file')
        if path(k).exists():
            check(path(k).read_bytes()==raw,'mutation')
        else:
            publish(k,raw)


def audit(role):
    r = load(role+'.json')
    raw,block = verify(role,r['revision'])
    check(r['packet']==sha(raw) and r['id']==e.ID+'-'+role and
          sha(path(role+'.npz').read_bytes())==r['arrays_sha'],'artifact')
    for tag,src in zip(('controller','algebra','loans','reader'),submit.FILES,strict=True):
        check(r[tag]==sha((HERE/src).read_bytes()),tag)
    check(r['transport']==driver.RIG==sha((H/'certified/rig166.py').read_bytes()) and
          r['wire']==driver.WIRE==sha((H/'compact179/compact.py').read_bytes()) and
          r['base']==driver.BASE==sha((H/'compact179/driver.py').read_bytes()) and
          r['firmware']=='d6a307fc37804c4cc62f1f1f15c9da1a932d8efe576a1124e397f46e6346a8d7','V16')
    res = r['resources']
    check(res['swap']==res['oom']==0 and all(int(res['memory_events'][k])==0
          for k in ('high','max','oom','oom_kill')),'pressure')
    a = arrays(role)
    if role=='encode':
        check(set(a)=={'J'} and a['J'].shape==(e.N,8,32) and a['J'].dtype=='<f8' and
              r['worker']=='288b62688bd3346ba76cbf40ac7d32193c710c8c572fbf71f87d82d85628e135'
              and r['io'][0]['steps']==8*e.N+8 and r['j_error']<2e-5,'sender')
        return
    ref = json.loads((ROOT/'lab/neo-infinity-compact-179-read.json').read_bytes())
    check(r['blocked']==block and r['arrays']==ref['arrays'] and r['receiver']==ref['receiver']
          and r['decoder']==sha((H/'receiver/decoder.py').read_bytes()) and r['decoder_error']<1.e-11
          and tuple(r['arms'])==e.ARMS and r['core']==sha((H/'receiver/continuation.py').read_bytes())
          and r['reference']==sha((H/'receiver/mp_trace.py').read_bytes())
          and (r['model'],r['alignment'],r['probe'])==(driver.MP,driver.ALIGN,driver.DW),'receiver')
    check(a['raw'].shape==(e.N,8,4,2,4) and a['errors'].max()<1e-8 and
          np.max(abs(a['raw'][:,0]-a['raw'][:,-1]))<1e-8 and
          np.max(abs(a['raw'][:,0]-a['raw'][:,3,:,::-1]))<1e-8 and
          np.max(abs(np.diff(a['raw'][:,5],axis=2)))<1e-8,'replay')
    j = arrays('encode')['J']
    for i in range(e.N):
        check(loans.seal({k:v[i] for k,v in a.items()})==r['seals'][i]
              and loans.seal({k:a[k][i] for k in ('wire','z')})==r['marks'][i]
              and a['wire'][i].tobytes().hex()==sha(j[i].tobytes()),'live seals')
    sys.path.insert(0,str(H/'certified'))
    import checkwire as cw
    check(len(r['events'])==len({v['owner'] for v in r['events']})==e.N//8,'owners')
    pads = late()[1].tobytes()
    traffic = []
    for b,event in enumerate(r['events']):
        obs = []
        jobs = [wire.lease(chunk,obs.append) for row in j[8*b:8*b+8] for chunk in wire.split(row)]
        trace,cost = cw.boot(event,pads[8192*b:8192*(b+1)],18001+b,16,0,jobs,None)
        check(len(obs)==16 and len(trace)==240 and all(m==255 and not st.any()
              for m,_,st,_,_ in trace),'loan')
        for i in range(8):
            check(wire.join(obs[2*i:2*i+2]).tobytes()==j[b*8+i].tobytes(),'J')
        traffic.append(cost)
    return np.sum(traffic,axis=0).tolist()


def run(role):
    if role=='read':
        audit('encode')
    check(not path(role+'.json').exists(),'spent')
    commit = rev()
    raw,mask = verify(role,commit)
    submit.run(role,commit,raw,mask)
    fetch(role)
    audit(role)


if __name__=='__main__':
    action, = sys.argv[1:]
    if action=='draw':
        draw()
    elif action=='query':
        query()
    elif action in ('encode','read'):
        run(action)
    else:
        raise ValueError(action)
