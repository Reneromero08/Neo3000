"""Validate stored counts. With --raw, independently reconstruct all distances and decisions."""
import json
import os
from pathlib import Path
import sys
import numpy as np

import contact
import evaluate
from contact import check,sha


def audit(d):
    frozen=json.loads((contact.HERE/'manifest.json').read_bytes())
    check(sha(contact.package())==frozen['worker'] and sha((contact.HERE/'PLAN.md').read_bytes())==frozen['plan'],'source')
    for k in ('panel','worker','weights'):
        check(d[k]==frozen[k],k)
    s=d['service']
    check(0<s['peak']<=3*2**30 and s['swap']==0 and not any(
        s['events'][k] for k in ('oom','oom_kill','oom_group_kill')),'cgroup')
    check(0<=d['mini']['reference_max']<3e-4 and d['mini']['kv_bytes']==18432 and
          d['mini']['upper_bytes']==1536 and d['mini']['retained_pixels']==16,'neural')
    check(d['native']['counts']=={'direct':150000,'borrow':300000,'global':150000},'account')
    for k in ('disabled','corruption_detected','restored','reversed'):
        check(d['native'][k]==300,k)
    score=d['score']
    y=np.array(score['labels'])
    check(np.array_equal(np.bincount(y),np.full(10,30)),'classes')
    check(score['pixel_correct']==(y==score['pixels']).sum(),'direct')
    paths=score['routes']
    check(set(paths)=={'direct','borrow','global','dense','solo'},'arms')
    for r in paths.values():
        old,inc,new=[np.array(r[k]) for k in ('old','updated','full')]
        check(all(z.shape==y.shape and z.min()>=0 and z.max()<10 for z in (old,inc,new)),'predictions')
        for k,t in [('old_correct',old==y),('full_correct',new==y),('updated_correct',inc==y),
                    ('corrected',(old!=y)&(inc==y)),('broken',(old==y)&(inc!=y)),('flips_vs_full',new!=inc)]:
            check(r[k]==int(t.sum()),k)
        check(0<=r['exact']<=300-r['flips_vs_full'] and
              (r['exact']==300)==(r['new_hash']==r['reference_hash'])==(r['relative_max']==0),'exact')
        check(r['qualified']==(r['exact']==300 and r['corrected']>0 and r['full_correct']>=score['pixel_correct']),'qualification')
    check(paths['direct']==paths['borrow'],'loan vs conventional')


def exp_table():
    # Independent, post-capture read of all 16,385 possible CatCAS exp values.
    # Store only the differing entries plus a seal on the entire origin table.
    spec=json.loads((contact.HERE/'catcas-exp.json').read_bytes())
    local=np.exp(-np.arange(16385,dtype='<f8')/4096.)
    remote=local.copy()
    for i,h in spec['remote_values'].items():
        remote[int(i)]=float.fromhex(h)
    check(sha(remote.tobytes())==spec['sha256']=='87c06590b98a291272e05c86f8027d4ef14057ec5dcf0ea7740c389def9b9eb1','exp table')
    check(np.max(np.abs(local-remote)/np.spacing(remote))<=1,'unsupported local exp')
    return remote


def raw(d,t):
    stream=contact.panel()
    check(sha(stream)==d['panel'],'panel')
    x=np.frombuffer(stream,'u1',count=800*64).reshape(800,64).copy()
    y=np.frombuffer(stream,'u1',offset=800*64)
    path=t/'increment.npz'
    check(sha(path.read_bytes())==d['trace'],'capture')
    with np.load(path,allow_pickle=False) as trace:
        p={k[7:]:trace[k] for k in trace.files if k.startswith('native_')}
        m={k[5:]:trace[k] for k in trace.files if k.startswith('mini_')}
    check(all(np.isfinite(a).all() for a in [*p.values(),*m.values()]),'finite traces')
    # Use explicit coordinate differences instead of the worker's Gram matrix.
    blank=x[500:].copy().reshape(300,8,8)
    blank[:,4:,4:]=0
    stack=np.vstack((x,blank.reshape(300,64))).astype('i4').reshape(-1,8,8)
    local=np.zeros((1100,500),dtype='i4')
    global_distance=np.zeros_like(local)
    for i,j in [(0,0),(4,0),(0,4),(4,4)]:
        z=stack[:,i:i+4,j:j+4].reshape(-1,16)
        dist=np.zeros_like(local)
        for k in range(16):
            dist+=(z[:,k,None]-z[:500,k])**2
        local+=np.rint(16383*np.exp(-dist/1024.)).astype('i4')
        global_distance+=dist
    for k,expected in [('local',local[:800]),('old',local[800:]),('direct',local[500:800]),
                       ('borrow',local[500:800]),('global_distance',global_distance[:800]),
                       ('old_global',global_distance[800:]),('global_update',global_distance[500:800])]:
        check(np.array_equal(expected,p[k]),k)
    lut=exp_table()
    check(sha(lut[global_distance[800:]].tobytes())==d['score']['routes']['global']['old_hash'],'original global')
    for k in ('global_embedding','global_reference'):
        check(np.array_equal(p[k],lut[global_distance[500:800]]),k)
    replay=evaluate.score(x,y,p,m)
    # Require the unmodified local scorer to reproduce the decisions AND
    # verify the old vector hash for each math library independently.
    local_old=np.exp(-global_distance[800:].astype(float)/4096.)
    check(sha(local_old.tobytes())==replay['routes']['global']['old_hash'],'local global')
    check(np.max(np.abs(local_old-lut[global_distance[800:]])/
                 np.spacing(local_old))<=1,'old exp variation')
    # Separately score at the measured origin using only the recovered
    # exponential table and independently constructed full distances.
    origin_head=evaluate.kernel(lut[global_distance[:500]],y)
    origin=evaluate.effects(lut[global_distance[800:]],lut[p['global_update']],
                            lut[global_distance[500:800]],origin_head,y[500:])
    check(all(d['score']['routes']['global'][k]==v for k,v in origin.items()),'origin scores')
    for k in ('labels','pixels','pixel_correct'):
        check(replay[k]==d['score'][k],k)
    for k,r in replay['routes'].items():
        saved=d['score']['routes'][k]
        check(set(r)==set(saved),'fields')
        for metric,value in r.items():
            if metric in ('relative_mean','relative_max'):
                check(np.isclose(value,saved[metric],rtol=1e-12,atol=0),metric)
            elif k=='global' and metric=='old_hash':
                check(value==sha(local_old.tobytes()) and saved[metric]==origin[metric],'old hashes')
            else:
                check(value==saved[metric],k+' '+metric)


if __name__=='__main__':
    if sys.argv[1:]==['--raw']:
        from run import save
        t=Path(os.environ['AGS_LAB_SCRATCH'])
        b=(t/'increment.json').read_bytes()
        result=json.loads(b)
        audit(result)
        raw(result,t)
        if not contact.PUBLIC.exists():
            save(contact.PUBLIC,b)
        check(contact.PUBLIC.read_bytes()==b,'changed evidence')
    else:
        check(len(sys.argv)==1,'mode')
    b=contact.PUBLIC.read_bytes()
    audit(json.loads(b))
    check(sha(b)=='ce783eb20148b23790616b77cb8aa55f8906fa11f682514f4c4754f27206c54a','record seal')
    print('Checked',sha(b))
