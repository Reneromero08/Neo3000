"""Secondary replay. No calls to the registered scoring or head evaluation functions."""
import json
import math
from fractions import Fraction
import numpy as np
import blind182 as b
from station_launch import file,check,ROOT,git,sha,save,encode
from geometry182 import meta,data


def chronology():
    chain=[meta('design')['code'],meta('blind')['revision'],meta('late')['forecasts'],
           meta('relay')['revision'],meta('result')['seal']]
    seen=[]
    for i,(revision,new) in enumerate(zip(chain,[[],b.D,b.F,b.L,b.R],strict=True)):
        if i:
            check(chain[i-1]!=revision,'phase')
            git('merge-base','--is-ancestor',chain[i-1],revision)
        seen+=new
        paths=git('ls-tree','-r','--name-only',revision,'--','lab').decode().splitlines()
        for k in b.ALL:
            check((str(file(k).relative_to(ROOT)) in paths)==(k in seen),k)
    for k in b.K:
        check(not git('log','--format=%H',chain[-1],'--',str(file(k).relative_to(ROOT))),'early key')
    return chain


def votes(yes,delta,margin):
    w=sum(float(v)>1e-12 for v in delta)
    l=sum(float(v)< -1e-12 for v in delta)
    n=w+l
    p=float(Fraction((1<<n)-sum(math.comb(n,i) for i in range(w)),1<<n))
    avg=math.fsum(delta)/len(delta)
    check((yes['win'],yes['loss'],yes['p'])==(w,l,p) and
          abs(yes['gain']-avg)<1e-10 and yes['passed']==(avg>=margin and p<.05/29),'votes')


def answers(x,q):
    # Dot products evaluated separately, indexing the two versions explicitly.
    out=[]
    for t,row in enumerate(x):
        probes=q[t%256]
        half=[]
        for a in [row[:8],row[8:]]:
            u,v=(math.fsum(float(i)*float(j) for i,j in zip(r,a)) for r in probes)
            half.append([u,u*v])
        out.append(half)
    a=np.array(out)
    return np.where(abs(a)>1.e-12,np.sign(a),0)


def audit_transfer(r,x,q,z):
    truth=answers(x,q)
    check(np.array_equal(truth[:256],truth[256:,::-1]) and np.all(truth),'counterbalance')
    scores={}
    count=0
    for label,table in r['table'].items():
        for i,name in enumerate(['own','direct','chain','joint','wrong']):
            vals=z[label][:,i].reshape(512,16)
            seen=(answers(vals,q)==truth).reshape(2,256,2,2)
            scores[label,name]=seen.mean(axis=(0,3))
            for panel,part in [('sphere',slice(128)),('stroke',slice(128,None))]:
                val=seen[:,part]
                target=table[name][panel]
                check(val.mean()==target['accuracy'] and val.mean((0,1,3)).tolist()==target['half']
                      and val.mean((0,1,2)).tolist()==target['op'],'count')
                count+=1
    for tag in 'ADB':
        get=lambda key:scores[key,'direct']
        n=get('N'+tag+'256')
        t=get('T'+tag+'256')
        tests=r['cases'][tag]['tests']
        votes(tests['tail'],n[:,1]-t[:,1],.05)
        votes(tests['overall'],(n-t).mean(1),.02)
        votes(tests['chance'],n.mean(1)-.5,.10)
        votes(tests['wrong'],(n-scores['N'+tag+'256','wrong']).mean(1),.10)
        votes(tests['width'],(n-get('N'+tag+'32')).mean(1),.01)
    return count


def audit_orders(r,x,u,z):
    # Explicit right-acting matrices. D shifts right by three, B reverses.
    transform={'D':np.eye(16)[:,(np.arange(16)-3)%16],'B':np.eye(16)[:,::-1]}
    operands={'D':u[:,0].reshape(256,16),'B':u[:,1].reshape(256,16)}
    extra={}
    for p,k in ['DB','BD']:
        q=transform[p]@transform[k]
        body=operands[p]@transform[k]*.5+operands[k]*math.sqrt(.5)
        y=x@q*.5+body
        output=lambda tag,n:z[tag+'answer'][:,n].reshape(256,16)
        live=output(p,0)
        controls=dict(first_cut=output(p,1),second_cut=output(p,2),
                      mutation=z[p+'mutation'].reshape(256,16),private=body,
                      reverse=output(k,0),omitted=z[p+'bridge'][:,:,:16].reshape(256,16),
                      arithmetic=z['z'].reshape(256,16)@q*.5+body)
        loss=lambda v:np.square(v-y).reshape(128,32).sum(1)/32
        for key,v in dict(live=live,**controls).items():
            row=r[p+k]['table'][key]
            d=v[::2]-v[1::2]
            counts=((abs(d)>1e-12)&(d*(y[::2]-y[1::2])>0)).reshape(2,-1).mean(1)
            check(counts.tolist()==row['rank'] and abs(row['mse']-float(loss(v).mean()))<1e-10,key)
            if key!='live':
                values=loss(v)
                votes(r[p+k]['tests'][key],(values-loss(live))/values.mean(),.10)
        # Order test centered on x. Fixed private terms alone can identify the order.
        first=live[::2]-live[1::2]
        other=controls['reverse'][::2]-controls['reverse'][1::2]
        target=y[::2]-y[1::2]
        def paired(v):
            return float(np.mean((v-target)**2))
        original=z['z'].reshape(256,16)
        baseline=paired((original[::2]-original[1::2])@q*.5)
        extra[p+k]=dict(live=paired(first),reverse=paired(other),arithmetic=baseline,
                        zero=paired(target*0),mutation=paired(controls['mutation'][::2]-controls['mutation'][1::2]))
    return extra


def verify():
    chain=chronology()
    r=meta('result')
    x=b.cues()/524288.
    q,u=b.questions()
    count=audit_transfer(r['transfer'],x,q,data('blind'))
    gap=audit_orders(r['chain'],x[:256],u,data('relay'))
    result=dict(history=chain,cells=count,tests=29,pair_differences=gap,
                result=sha(file('result.json').read_bytes()))
    if not file('independent.json').exists():
        save('independent.json',encode(result))
    check(encode(result)==file('independent.json').read_bytes(),'changed')
    print(count,'panels and 29 tests verified',gap)


if __name__=='__main__':
    verify()
