"""Single-custodian blind protocol. This module is never sent to either CatCAS role."""
from functools import lru_cache
import secrets
import numpy as np
import audit181 as audit
from audit181 import p,meta,arrays,check_stage
from launch181 import HERE,H,ROOT,check,git,rev,file,encode,run,packet,sha,save
from study import image
import score181

QUAL=['freeze.json','recheck.json','recheck.npz','diagnose.json','diagnose.npz','analysis.json']
DRAW=['design.json']
ENC=['encode.json','encode.npz']
LATE=['instructions.json']
PRED=['predict.json','predict.npz']
OPEN=['image-key.json','instruction-key.json']
RES=['result.json']
ALL=DRAW+ENC+LATE+PRED+OPEN+RES


def sources():
    return [HERE/k for k in ('capture.py','launch181.py','receiver181.py','fit181.py',
          'prepare.py','device181.py','audit181.py','diagnostic.py','score181.py',
          'blind181.py','PROTOCOL.md','DIAGNOSIS.md')]+[H/k for k in (
          'decision/launch.py','decision/study.py','decision/engine.py','decision/loans.py',
          'receiver/decoder.py','compact179/compact.py','certified/checkwire.py','certified/rig166.py')]


def bind(commit,yes,no):
    check(len(commit)==40 and not set(commit)-set('abcdef0123456789'),'revision')
    git('merge-base','--is-ancestor',commit,rev())
    for path in sources()+[file(k) for k in QUAL+yes]:
        check(not path.is_symlink() and sha(git('show',commit+':'+str(path.relative_to(ROOT))))==
              sha(path.read_bytes()),path.name)
    for k in no:
        check(not git('ls-tree',commit,'--',str(file(k).relative_to(ROOT))),'early '+k)


def cues():
    keys=meta('image-key')
    g=np.random.default_rng(int(keys['shift'],16))
    a=g.uniform(.1,1.9,(512,8))*g.choice([-1.,1.],(512,8))
    b=g.normal(0,.50,(512,8))
    x=p.f.unit(np.column_stack([a,b]))
    first=np.rint(524288*x).astype('<i4').reshape(64,8,16)
    return np.concatenate([first,image(keys['stroke'])[:32]])


def instructions():
    keys=meta('instruction-key')
    rng=lambda k:np.random.default_rng(int(keys[k],16))
    axes=p.generate(rng('axes'),96,64)
    h,first=p.late(rng('cue'),axes)
    pads=np.frombuffer(rng('pads').bytes(8192*48),'u1')
    return axes,h,first,pads


def secret(name,labels):
    check(not file(name).exists(),'spent')
    data=encode({k:secrets.token_hex(32) for k in labels})
    save(name,data)
    return sha(data)


@lru_cache(maxsize=1)
def frozen():
    blob=p.f.fit()
    check(sha(blob)==meta('freeze')['sha'] and p.raw(blob)==meta('freeze')['qualification'],'weights')
    return np.frombuffer(blob,'u1')


def draw():
    bind(rev(),[],ALL)
    check(not any(file(k).exists() for k in ALL) and np.__version__=='2.3.5','draw')
    check(meta('analysis')['qualification']==audit.qualification() and len(frozen())==4400,'qualification')
    key=secret(OPEN[0],('shift','stroke'))
    save(DRAW[0],encode(dict(code=rev(),key=key,packet=sha(packet(x=cues())),numpy=np.__version__)))


def sender(commit):
    d=meta('design')
    bind(d['code'],[],ALL)
    bind(commit,DRAW,ENC+LATE+PRED+OPEN+RES)
    body=packet(x=cues())
    check(d['key']==sha(file(OPEN[0]).read_bytes()) and sha(body)==d['packet']
          and d['numpy']==np.__version__,'draw validation')
    return body


def sender_check():
    check_stage('encode',sender(meta('encode')['revision']),[])


def body():
    _,h,_,pads=instructions()
    return packet(j=arrays('encode')['j'],late=h,pads=pads,blob=frozen())


def late():
    bind(rev(),DRAW+ENC,LATE+PRED+OPEN+RES)
    sender_check()
    key=secret(OPEN[1],('axes','cue','pads'))
    save(LATE[0],encode(dict(messages=rev(),key=key,packet=sha(body()))))


def reader(commit):
    sender_check()
    d=meta('instructions')
    bind(d['messages'],DRAW+ENC,LATE+PRED+OPEN+RES)
    bind(commit,DRAW+ENC+LATE,PRED+OPEN+RES)
    raw=body()
    check(d['key']==sha(file(OPEN[1]).read_bytes()) and sha(raw)==d['packet'],'late validation')
    return raw,[meta('design')['packet']]


def result(sealed):
    bind(sealed,DRAW+ENC+LATE+PRED,OPEN+RES)
    replay=check_stage('predict',*reader(meta('predict')['revision']))
    axes,_,first,_=instructions()
    panels=score181.score(arrays('predict'),axes,first,np.ldexp(cues().astype(float),-19))
    return dict(predictions=sealed,replay=replay,panels=panels,
        transfer=all(panels['attribute_'+k]['passed'] for k in ('Qwen','MPNet')),
        robust=all(v['passed'] for v in panels.values()),
        sha={k:sha(file(k).read_bytes()) for k in QUAL+ALL[:-1]})


if __name__=='__main__':
    import sys
    role,=sys.argv[1:]
    if role=='draw':
        draw()
    elif role=='encode':
        run(role,sender(rev()),p.MODULES)
        sender_check()
    elif role=='late':
        late()
    elif role=='predict':
        raw,deny=reader(rev())
        run(role,raw,p.MODULES,deny)
        print(check_stage(role,raw,deny))
    elif role in ('open','verify'):
        if role=='open':
            check(not file(RES[0]).exists(),'spent')
            r=result(rev())
            save(RES[0],encode(r))
        else:
            r=result(meta('result')['predictions'])
            check(encode(r)==file(RES[0]).read_bytes(),'changed analysis')
        for k,v in r['panels'].items():
            print(k,v['table']['live'],v['gates'])
    else:
        raise ValueError(role)
