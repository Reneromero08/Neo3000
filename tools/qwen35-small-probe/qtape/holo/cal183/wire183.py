"""Replay every tape transaction and head separately from the live callback."""
from fit183 import (sha,check,encode,packet,l,g,base,meta,file,ID,H,HERE,np,
                    TAGS,forecast,fit)
from audit182 import wire,cw,loans,qualify
import pilot


def modules():
    return [HERE/'station183.py',*pilot.modules()]


def launch(role,params,deny):
    # Distinct immutable attempt names, original restricted service configuration.
    original=l.ID
    try:
        l.ID=ID+('-ideal' if role=='ideal-relay' else '')
        l.run('relay' if role=='ideal-relay' else role,packet(**params),modules(),deny)
    finally:
        l.ID=original


def data(role):
    m=meta(role)
    res=m['resources']
    check(m['id']==ID+'-'+role and m['controller']==sha(modules()[0].read_bytes())
          and m['models']==g.meta('cal')['models'],'identity')
    check(res['swap']==res['oom']==0 and all(int(res['memory_events'][k])==0
          for k in ('max','high','oom','oom_kill','oom_group_kill')),'memory')
    p=file(role+'.npz')
    check(sha(p.read_bytes())==m['arrays_sha'],'arrays')
    with np.load(p,allow_pickle=False) as d:
        out={k:d[k] for k in d.files}
    check(all(np.isfinite(a).all() for a in out.values()),'finite')
    return out


def stage(role,params,deny):
    m=meta(role)
    a=data(role)
    check(m['packet']==sha(packet(**params)) and
          m['extras']==[sha(p.read_bytes()) for p in modules()[1:]]+deny,'operands')
    check(m['firmware']==cw.p.ELF and m['wire']==sha((H/'compact179/compact.py').read_bytes())
          and m['rig']==sha((H/'certified/rig166.py').read_bytes()),'firmware')
    blind=role=='blind'
    start=182101 if blind else 182201
    count=8 if blind else 32
    n=count*(8 if blind else 1)
    check(len(m['events'])==len({e['owner'] for e in m['events']})==count and
          len(m['seals'])==n and m['seed']==start,'events')
    err=0.
    traffic=[]
    def compare(a,b):
        nonlocal err
        check(a.shape==b.shape and np.isfinite(a).all() and np.isfinite(b).all(),'shape')
        err=max(err,float(np.max(abs(a-b))))
        check(err<1.e-10,'numeric')
    if blind:
        check(m['archive']['archive']==g.meta('cal')['archive']['archive'] and
              m['io'][0]['steps']==520 and m['worker']==g.meta('cal')['worker'],'anchors')
        for k,v in forecast(a,params).items():
            compare(v,a[k].reshape(v.shape))
    for i in range(n):
        r={k:v[i] for k,v in a.items()}
        check(loans.seal(r)==m['seals'][i],'sealed')
        if blind:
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
            check(np.array_equal(one[::2,1],one[1::2,1]) and
                  np.array_equal(two[::2,1],two[1::2,1]) and
                  np.array_equal(wrong[:,1],two[:8,1]),'private cut')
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
    return dict(owners=count,loans=count*(8 if blind else 10),epochs=count*(8 if blind else 50),
                traffic=np.sum(traffic,axis=0).tolist(),max_error=err)
