"""Additional check of sealed history, scalar scoring and four-pair dependence."""
import math
from fractions import Fraction
import numpy as np
import diagnostic
import blind181 as b
from launch181 import git,check,sha,file,encode,save,ROOT,ID
from audit181 import meta,arrays

NAMES='live replace0 replace1 restore neutral constant noB noA shuffle swapcue'.split()


def history():
    chain=[meta('design')['code'],meta('encode')['revision'],meta('instructions')['messages'],
           meta('predict')['revision'],meta('result')['predictions']]
    expected=set()
    for index,(commit,new) in enumerate(zip(chain,[[],b.DRAW,b.ENC,b.LATE,b.PRED],strict=True)):
        if index:
            check(commit!=chain[index-1],'duplicate')
            git('merge-base','--is-ancestor',chain[index-1],commit)
        expected.update(new)
        paths=git('ls-tree','-r','--name-only',commit,'--','lab').decode().splitlines()
        seen={p.split(ID+'-',1)[1] for p in paths if p.startswith('lab/'+ID+'-')}
        check(seen.intersection(b.ALL)==expected,'chronology')
    sensitivity=b.HERE/'SENSITIVITY.md'
    check(git('show',chain[2]+':'+str(sensitivity.relative_to(ROOT)))==sensitivity.read_bytes(),
          'block check')
    for key in b.OPEN:
        check(not git('log','--format=%H',chain[-1],'--',str(file(key).relative_to(ROOT))),'early key')
    return chain


def exact(d):
    w=sum(v>0 for v in d)
    l=sum(v<0 for v in d)
    n=w+l
    p=1-sum((Fraction(math.comb(n,j),1<<n) for j in range(w)),Fraction())
    return dict(win=w,loss=l,p=float(p))


def target(obj,axes):
    a,h=[4*math.fsum(float(i)*float(j) for i,j in zip(obj,axis,strict=True)) for axis in axes]
    return [a,a*h]


def success(s,y):
    return int(abs(s)>1e-10 and s*y>0)


def diff(a,h):
    return [i-j for i,j in zip(a,h,strict=True)]


def cell(data,reference,x,q,first,start,end,sender):
    ranks={k:[] for k in reference['table']}
    hits={k:[] for k in ranks}
    totals={k:[0,0] for k in ranks}
    joint={k:[0,0] for k in ranks}
    mismatch={k:[0,0] for k in ['linear','decoded']}
    disagree=both=0
    gate=[]
    for i in range(start,end):
        for j in range(4):
            worlds=[2*j,2*j+1]
            truth=[target(x[i,w],q[i,j]) for w in worlds]
            order=[int(first[i,j]),1-int(first[i,j])]
            live={}
            for k,arm in enumerate(NAMES):
                live[arm]=[data['margins'][i,sender,k,w,order].tolist() for w in worlds]
            live['rotation']=[data['rotation'][i,sender,w,order].tolist() for w in worlds]
            live['camera']=truth
            live['swap']=live['live'][::-1]
            live['wrong']=[s[::-1] for s in live['live']]
            for k,src in [('linear','linear'),('decoded','z')]:
                live[k]=[target(data[src][i,sender,w],q[i,j]) for w in worlds]
            p=data['mix'][i,sender,2*j,order]
            gate.extend([float(p[0]),1-float(p[1])])
            for k,s in live.items():
                signs=[[success(v,t) for v,t in zip(row,y)] for row,y in zip(s,truth)]
                ranks[k].append([success(v,t) for v,t in zip(diff(*s),diff(*truth))])
                hits[k].append(sum(all(a) for a in signs))
                for op in range(2):
                    a=signs[0][op]+signs[1][op]
                    totals[k][op]+=a
                    joint[k][op]+=int(a==2 and truth[0][op]*truth[1][op]<0)
                    if k in mismatch:
                        mismatch[k][op]+=sum(int(d[op]*r[op]<0) for d,r in zip(s,live['live']))
                if k=='live':
                    for row,y in zip(signs,truth):
                        if y[0]*y[1]<0:
                            disagree+=1
                            both+=int(all(row))
    check(reference['conditional']==dict(disagree=disagree,both_correct=both),'conflict')
    for k,ref in reference['table'].items():
        check(ref['rank']==list(map(sum,zip(*ranks[k]))) and ref['single']==totals[k]
              and ref['joint']==joint[k] and ref['dual']==sum(hits[k])
              and ref['dual_rank']==sum(all(a) for a in ranks[k]),k)
    tests={}
    arithmetic={}
    for op,name in enumerate(('direction','agreement')):
        def column(k):
            return [row[op] for row in ranks[k]]
        u=column('live')
        tests[name+'_chance']=[2*v-1 for v in u]
        for k in ['rotation','wrong']:
            tests[name+'_'+k]=diff(u,column(k))
        tests[name+'_route']=diff(column('replace'+str(1-op)),column('replace'+str(op)))
        for k in mismatch:
            arithmetic[name+'_'+k]=exact(diff(u,column(k)))
    for k in ('shuffle','neutral'):
        tests['dual_'+k]=[v/2 for v in diff(hits['live'],hits[k])]
    blocks={}
    for k,d in tests.items():
        check(reference['tests'][k]==dict(gain=sum(d)/len(d),**exact(d)),k)
        blocks[k]=exact([sum(d[t:t+4]) for t in range(0,len(d),4)])
    return dict(block=blocks,block_support=all(v['p']<.05/40 for v in blocks.values()),
                arithmetic=arithmetic,opposite_signs=mismatch,gate_min=min(gate),gate_mean=sum(gate)/len(gate))


def verify():
    chain=history()
    check(meta('analysis')['diagnosis']==diagnostic.diagnose(),'opened diagnosis')
    check(meta('analysis')['qualification']==b.audit.qualification(),'duplicate qualification')
    result=meta('result')
    data=arrays('predict')
    axes,_,first,_=b.instructions()
    x=b.cues()/524288.
    cells={}
    for panel,start,end in [('attribute',0,64),('stroke',64,96)]:
        for index,name in enumerate(('Qwen','MPNet')):
            key=panel+'_'+name
            cells[key]=cell(data,result['panels'][key],x,axes,first,start,end,index)
    record=dict(chain=chain,cells=cells,result=sha(file('result.json').read_bytes()))
    if not file('independent.json').exists():
        save('independent.json',encode(record))
    check(encode(record)==file('independent.json').read_bytes(),'independent')
    print('Verified four cells and 40 tests', {k:v['block_support'] for k,v in cells.items()})


if __name__=='__main__':
    verify()
