"""Supplement only. No effect on the registered Cross-167 score."""
from fractions import Fraction as F
from pathlib import Path
import sys
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'paired'))
import custody as c
from exact import target

Q=1<<24
MASK=(1<<26)-1


def pack(x,y):
    c.check(all(max(map(abs,a))<Q and abs(sum(a))<=8 for a in (x,y)),'Q24 bounds')
    d=[a-b for a,b in zip(x,y,strict=True)]
    n=sum((v&MASK)<<(26*k) for k,v in enumerate(d[:-1]))+((16+sum(d))<<390)
    return n.to_bytes(50,'little')


def unpack(b):
    n=int.from_bytes(b,'little')
    c.check(len(b)==50 and (n>>390)<=32,'total')
    d=[(((n>>(26*i))&MASK)^(1<<25))-(1<<25) for i in range(15)]
    return d+[(n>>390)-16-sum(d)]


def audit():
    r=c.read('results.json')
    key=c.read('opening.json')
    source,labels=c.scenes(bytes.fromhex(key['scene']))
    seed=bytes.fromhex(key['probe'])
    q=c.rng(seed,b'isotropic').standard_normal((32,8,2,16))
    q/=np.sqrt(np.sum(q*q,axis=3,keepdims=True))
    _,_,raw,_=c.legacy.intent(c.p.split(source),labels)
    archive=c.arrays('taps',c.read('live.json')['taps'])
    live=archive['reply'].reshape(32,6,3,8,16)
    released=archive['status'].reshape(32,6,3,8)==0
    buf=bytearray()
    slack=[]; bounds=[]; errors=[]
    done=cert=correct=live_cert=0
    for s,(end,action,_,_,query,_) in enumerate(labels):
        for i,k in enumerate(query):
            t=[target(end[int(k)^w],int(action[k])) for w in range(2)]
            xy=(raw[s,:2,i]*Q).astype(np.int64).tolist()
            for a,b in zip(t,xy,strict=True):
                c.check(all(round(v*Q)==z for v,z in zip(a,b,strict=True)),'rounding')
            ok=released[s,:2,2,i].all()
            if ok:
                c.check(np.array_equal(live[s,:2,2,i],xy),'live')
            done+=int(ok)
            encoded=pack(*xy)
            buf.extend(encoded)
            d=unpack(encoded)
            c.check(d==[x-y for x,y in zip(*xy,strict=True)],'packing')
            f=[F(float(u))-F(float(v)) for u,v in zip(*q[s,i],strict=True)]
            gold=sum((x-y)*v for x,y,v in zip(*t,f,strict=True))
            value=sum(x*v for x,v in zip(d,f,strict=True))/Q
            bound=sum(map(abs,f))/Q
            c.check(abs(gold-value)<=bound,'bound')
            margin=abs(value)-bound-F(1.e-8)
            slack.append(margin); bounds.append(bound); errors.append(abs(gold-value))
            cert+=int(margin>0)
            live_cert+=int(ok and margin>0)
            correct+=int(value*gold>0 and abs(value)>F(1.e-8))
    c.check(done==r['actual_pairs'],'releases')
    return dict(registered=c.sha(c.data(c.path('results.json'))),packet_digest=c.sha(buf),
                bytes_per_pair=50,all_pairs=len(slack),strict_correct=correct,certified=cert,
                both_released=done,live_certified=live_cert,worst_error=float(max(errors)),
                worst_bound=float(max(bounds)),minimum_certified_slack=float(min(slack)))


if __name__=='__main__':
    a=audit()
    if c.path('rounding.json').exists():
        c.check(a==c.read('rounding.json'),'supplement drift')
    else:
        c.save('rounding.json',a)
    print(a)
