"""Independent OP166 dictionary reconstruction and numeric checks on closed records."""
import numpy as np
import sys
from geometry182 import data,meta,apply,TAGS,WIDTHS
from station_launch import sha,H,ROOT,check,packet
from pilot import modules
import experiment
import qualify
import loans
sys.path.insert(0,str(H/'compact179'))
import compact as wire
sys.path.insert(0,str(H/'certified'))
import checkwire as cw


def stage(role,params,deny):
    m=meta(role)
    a=data(role)
    check(m['packet']==sha(packet(**params)) and
          m['extras']==[sha(p.read_bytes()) for p in modules()[1:]]+deny,'operands')
    check(m['firmware']==cw.p.ELF and m['wire']==sha((H/'compact179/compact.py').read_bytes())
          and m['rig']==sha((H/'certified/rig166.py').read_bytes()),'firmware')
    blind=role=='blind'
    start=dict(pilot=182301,dry=182302,blind=182101,relay=182201)[role]
    count=len(params['pads'])//8192
    n=count*(8 if blind else 1)
    check(len(m['events'])==len({e['owner'] for e in m['events']})==count and
          len(m['seals'])==n and m['seed']==start,'events')
    err=0.
    traffic=[]
    def compare(a,b):
        nonlocal err
        err=max(err,float(np.max(abs(a-b))))
        check(a.shape==b.shape and err<1.e-10,'numeric')
    for i in range(n):
        r={k:v[i] for k,v in a.items()}
        check(loans.seal(r)==m['seals'][i],'sealed')
        if blind:
            for arm in 'NT':
                for k in TAGS:
                    tag=arm+k
                    v=r[k].astype(float)-params[tag+'mu']
                    proj=np.einsum('ij,jk->ik',v,params[tag+'P'])
                    compare(proj,r[tag])
                    for width in WIDTHS:
                        name=tag+str(width)
                        z=proj[:,:width]/params[name+'scale']
                        if name=='NA32':
                            compare(z,r['message'])
                        compare(apply(z,params[name+'own']),r[name][0])
                        for j,rot in enumerate(params[name+'R']):
                            compare(apply(z@rot,params[arm+str(width)+'decoder']),r[name][j+1])
            continue
        check(r['in'].tobytes()==params['j'][i].tobytes(),'message')
        compare(apply(r['in'],params['decoder']),r['z'])
        for p,k in ('DB','BD'):
            one,two,wrong=(r[p+t] for t in ('one','two','wrong'))
            w=params[p+'w']
            h=params[k+'w']
            live=qualify.predict(one,w)
            cut=qualify.predict(one,w,True)
            compare(np.column_stack([live,cut]),r[p+'bridge'])
            compare(np.column_stack([live[np.arange(8)^1],cut]),r[p+'altered'])
            compare(qualify.predict(wrong,h),r[p+'mutation'])
            compare(np.stack([qualify.predict(two[:8],h),qualify.predict(two[8:],h),
                              qualify.predict(two[:8],h,True)]),r[p+'answer'])
            check(role=='pilot' or np.array_equal(one[::2,1],one[1::2,1]) and
                  np.array_equal(two[::2,1],two[1::2,1]) and
                  np.array_equal(wrong[:,1],two[:8,1]),'private cut')
            if role!='pilot':
                check(np.array_equal(r[p+'answer'][1:,::2],r[p+'answer'][1:,1::2]),'cut tie')
    for b,event in enumerate(m['events']):
        seen=[]
        if blind:
            parts=params['x'][b*64:(b+1)*64].reshape(8,8,16)
            jobs=[loans.job(v,seen.append) for v in parts]
        else:
            parts=[a[k][b] for k in ('in','Dbridge','Daltered','Bbridge','Baltered')]
            jobs=[wire.lease(y,seen.append) for x in parts for y in wire.split(x)]
        trace,cost=cw.boot(event,params['pads'][b*8192:b*8192+8192].tobytes(),
                           start+b,len(jobs),0,jobs,None)
        obs=seen if blind else [wire.join(seen[i:i+2]) for i in range(0,len(seen),2)]
        check(len(obs)==len(parts) and all(o.tobytes()==p.tobytes()
              for o,p in zip(obs,parts,strict=True)),'bytes')
        check(len(trace)==(24 if blind else 150) and
              all(mask==255 and not status.any() for mask,_,status,_,_ in trace)
              and not any(x[3].any() for x in trace[2::3]),'trace')
        traffic.append(cost)
    if role!='pilot':
        check(m['models']==meta('cal')['models'],'encoder')
    if blind:
        check(m['archive']['archive']==meta('cal')['archive']['archive'] and
              m['io'][0]['steps']==520 and m['worker']==meta('cal')['worker'],'anchors')
    return dict(owners=count,loans=count*(8 if blind else 10),epochs=count*(8 if blind else 50),
                traffic=np.sum(traffic,axis=0).tolist(),max_error=err)
