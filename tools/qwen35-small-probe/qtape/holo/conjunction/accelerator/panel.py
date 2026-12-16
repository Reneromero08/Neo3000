"""Bind an opened 174 to the device test and adjudicate its row counts."""
from pathlib import Path
import json
import sys
import numpy as np

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import replicate as r
from replicate import c,sha,check,frames
from device import NAME,VK
SOURCE='014574f25885e3890af1ae5af21b571e9e3dee00e7abd2ff21dfd78fb7c38094'
CONTROL='3f4c6c9ef56e0bbb2409c1d7dc112991aa53fdf05b4ce6fc0710e094a9107360'
CHANNELS=('first','second','mean','linear','misregistered','next','raw','first_linear')
CODE=[HERE/f for f in ('panel.py','device.py','signs.comp','audit.c','DESIGN.md','build.sh')]
N=(3**16-1)//2


def path(k):
    return c.LAB/(NAME+'-'+k+'.json')


def read(k):
    return json.loads(c.data(path(k)))


def store(k,obj):
    b=(json.dumps(obj,sort_keys=True,allow_nan=False,indent=2)+'\n').encode()
    if path(k).exists():
        check(c.data(path(k))==b,'receipt '+k)
    else:
        c.publish(path(k),b)


def dyad(x):
    pairs=[float(v).as_integer_ratio() for v in x]
    d=max(b for a,b in pairs)
    ints=[a*(d//b) for a,b in pairs]
    check(len(ints)==16 and sum(map(abs,ints))<2**126,'integer range')
    return b''.join(i.to_bytes(16,'little',signed=True) for i in ints)


def opened():
    check(sha(c.data(r.path('results.json')))==SOURCE,'opened panel')
    check(r.adjudicate()==r.record('results'),'fresh replay')
    raw,labels=r.verify_draw()
    t,end,trace,_=r.sender(raw)
    _,ix,ok=r.grid(t,end,r.key('shuffle'))
    _,x,compact,_=r.analyse.physical(c.p.split(raw),labels,t,end,trace)
    out=r.prediction()
    def head(name):
        return out[name][np.argsort(ix)].reshape(32,8,4,16).transpose(2,0,1,3)
    a,b,mean,_=head('residual')
    lin,_,linear,_=head('linear')
    v=np.stack((a,b,mean,linear,.5*(a+frames.flip(b)),.5*(a+np.roll(b,-1,axis=1)),
                compact[:,2],lin,x[:,2]),axis=2)
    check(v.shape==(32,8,9,16) and np.isfinite(v).all(),'vectors')
    blob=b''.join(dyad(z) for z in v.reshape(-1,16))+ok.astype('u1').tobytes()
    check(len(blob)==256*(9*16*16+1),'payload')
    return blob,ok


def commissioning():
    check(sha(c.data(path('fixture3')))==CONTROL,'fixture')
    test=read('fixture3')
    control=test['observation']
    ro=control['rows']
    check(ro==read('fixture2')['observation']['rows'] and control['fixture'] and
          [(v['bad_words'],v['restored']) for v in ro]==[(0,N),(N,N),(1,N),(0,N-1)] and
          test['driver']==VK and test['guard']==sha(c.data(HERE/'device.py')),'controls')
    c.pinned(test['rev'],CODE[1:])
    return test


def design(rev,blob):
    f=commissioning()
    c.pinned(rev,CODE+[path('fixture2'),path('fixture3'),r.path('results.json')])
    return dict(id=NAME,source=SOURCE,code=rev,commission=CONTROL,data=sha(blob),size=len(blob),
                channels=list(CHANNELS),rows=256,questions=N,**{k:f[k] for k in ('guard','exe','shader','driver')},
                files={p.name:sha(c.data(p)) for p in CODE})


def validate(ok,packet):
    cfg=read('design')
    c.pinned(packet['rev'],[path('design')])
    check(packet['id']==NAME+'-audit' and all(packet[k]==cfg[k] for k in
          ('guard','exe','shader','driver','data')),'bindings')
    p=packet['resource']
    d=packet['observation']
    check(not any(p['events'].values()) and p['swap']==0 and p['available_min']>7<<30
          and p['peak']<21<<30 and d['minimum_free']>256<<20 and d['cpu_mC']<67000 and d['gpu_mC']<81000
          and d['device_bytes']>=16*4*N and d['reference_bytes']==256*3*N and d['gpu_dispatch_s']>0,'room')
    rows=d['rows']
    check(not d['fixture'] and d['restored']==256*N and len(rows)==256
          and all(a['restored']==N and a['bad_words']==0 and len(a['half'])==8 and len(a['ties'])==9
                  and all(0<=h<=2*N for h in a['half']) and all(0<=t<=N for t in a['ties']) for a in rows),'census')
    z=np.array([a['half'] for a in rows],dtype=np.int64).reshape(32,8,8)
    masks={name:ok.copy() for name in CHANNELS}
    masks['next'] &= np.roll(ok,-1,axis=1)
    masks['raw'][:]=True
    halves={name:z[:,:,k] for k,name in enumerate(CHANNELS)}
    masks['matched']=ok
    halves['matched']=halves['raw']
    total=256*N
    score={k:int((a*masks[k]).sum()) for k,a in halves.items()}
    check(score['mean']==d['registered_half'] and sum(d['directions_wtl'])==N and
          total<=d['constant_half']<=2*total,'transpose')
    gains={}
    for k,a in halves.items():
        if k=='mean':
            continue
        common=masks[k]&ok
        delta=halves['mean']*ok-a*masks[k]
        gains[k]=dict(full=int(delta.sum())/(2*total),on_common=int(delta[common].sum())/(2*N*int(common.sum())),
                      common=int(common.sum()),wins=int((delta.sum(1)>0).sum()))
    passed=all(min(gains[k]['full'],gains[k]['on_common'])>0 for k in ('first','second','next','misregistered'))
    return dict(id=NAME,raw=sha(c.data(path('audit'))),source=SOURCE,rows=256,independent_scenes=32,
                total=total,sign_tests=8*total,returned_bytes=4*total,half=score,
                rates={k:h/(2*total) for k,h in score.items()},gains=gains,
                ties=np.array([a['ties'] for a in rows],dtype=np.int64).sum(0).tolist(),
                query_only_oracle=d['constant_half']/(2*total),direction_wtl=d['directions_wtl'],
                physical=True,precision_generalization=passed,resource=p,
                costs={k:v for k,v in d.items() if k not in ('rows','fixture','directions_wtl')})


def run(action):
    blob,ok=opened()
    if action=='lock':
        store('design',design(c.head(),blob))
        return
    cfg=read('design')
    check(cfg==design(cfg['code'],blob),'design')
    c.pinned(c.head(),[path('design')])
    if action=='send':
        sys.stdout.buffer.write(blob)
    elif action=='analyse':
        data=validate(ok,read('audit'))
        store('results',data)
        print(data['rates'],data['gains']['second'],data['precision_generalization'])
    else:
        raise ValueError('role')


if __name__=='__main__':
    run(*sys.argv[1:])
