"""Post-seal checks. Rebuild every V16 transfer and independently evaluate every scalar."""
import io
import json
import numpy as np
import prepare as p
from launch181 import file,H,ROOT,sha,check,sys,old,packet,rev,encode
import loans
import receiver181 as f

sys.path.insert(0,str(H/'compact179'))
import compact as wire
sys.path.insert(0,str(H/'certified'))
import checkwire as cw


def meta(role):
    return json.loads(file(role+'.json').read_bytes())


def arrays(role):
    m=meta(role)
    name=file(role+'.npz')
    check(m['arrays_sha']==sha(name.read_bytes()),'record')
    with np.load(name,allow_pickle=False) as data:
        a={k:data[k] for k in data.files}
    check(all(np.isfinite(x).all() for x in a.values()),'finite')
    r=m['resources']
    check(r['swap']==r['oom']==0 and not any(int(r['memory_events'][k]) for k in
          ('oom','high','max','oom_kill')),'memory')
    return a


def reference(z,q,blob):
    # Rebuild flat model and interventions without production inference code.
    b=np.frombuffer(blob,'<f8')
    gate=b[:4]
    w=b[4:516].reshape(2,32,8)
    bias=b[516:532].reshape(2,8)
    vec=b[532:548].reshape(2,8)
    offset=b[548:]
    axis=q[:4].reshape(4,2,16).repeat(2,axis=0)
    inp=(4*z[:,None]*axis).reshape(8,32)
    def experts(x):
        y=x@w+bias[:,None,:]
        return (np.sum(vec[:,None,:]*y*(1+y),axis=2)+offset[:,None]).T
    def route(x):
        return .5+.5*np.tanh(x@ gate/2)
    def blend(choices,r):
        return choices[:,1]+r*(choices[:,0]-choices[:,1])
    a=experts(inp)
    out=[]
    mix=[]
    for k in range(2):
        code=q[4:,4*k:4*k+4].repeat(2,axis=0)
        u=route(code)
        mix.append(u)
        mates=a.reshape(4,2,2)[:,::-1].reshape(8,2)
        y=blend(a,u)
        variants=[y,blend(np.c_[mates[:,0],a[:,1]],u),blend(np.c_[a[:,0],mates[:,1]],u),
                  y,a.mean(1),blend(experts(inp*0),u),
                  blend(experts(np.c_[inp[:,:16],inp[:,16:]*0]),u),
                  blend(experts(np.c_[inp[:,:16]*0,inp[:,16:]]),u),
                  blend(a,np.roll(u,2)),blend(a,1-u)]
        out.append(variants)
    return dict(margins=np.stack(out,axis=-1),states=a,mix=np.stack(mix,axis=1))


def check_stage(role,body,deny):
    r=meta(role)
    a=arrays(role)
    check(r['packet']==sha(body) and r['denied']==deny and r['id']=='neo-infinity-qual-181-'+role,'packet')
    for k,path in zip(('controller','cap','receiver','algebra','transport'),p.MODULES,strict=True):
        check(r[k]==sha(path.read_bytes()),k)
    check(r['wire']==sha((H/'compact179/compact.py').read_bytes()) and
          r['rig']==sha((H/'certified/rig166.py').read_bytes()) and
          r['firmware']=='d6a307fc37804c4cc62f1f1f15c9da1a932d8efe576a1124e397f46e6346a8d7','V16 pins')
    if role=='encode':
        check(set(a)=={'j'} and a['j'].shape==(96,2,8,32) and a['j'].dtype=='<f8'
              and r['q_error']<2e-5 and r['mp_error']<2e-5 and r['io'][0]['steps']==776
              and r['mp']['rows']==768 and r['mp']['model']==old().load('read.json')['model']
              and r['alignment']==old().load('read.json')['alignment']
              and r['archive']['archive']==old().load('encode.json')['archive']['archive'],'sources')
        return
    with np.load(io.BytesIO(body),allow_pickle=False) as data:
        js,late,pads,blob=(data[k] for k in ('j','late','pads','blob'))
    prev=old().load('read.json')
    check(r['weights']==sha(blob.tobytes())==meta('freeze')['sha'] and
          r['weight_hashes']==prev['arrays'] and r['frozen']==prev['receiver'] and
          r['decoder']==prev['decoder'] and r['error']<1.e-11 and tuple(r['arms'])==f.ARMS,'frozen')
    n=len(js)
    check(len(r['seals'])==n and len(r['events'])==len({ev['owner'] for ev in r['events']})==n//2,'count')
    costs=[]
    err=0.
    for b,event in enumerate(r['events']):
        obs=[]
        mats=[m for i in (2*b,2*b+1) for m in (*js[i],late[i])]
        jobs=[wire.lease(part,obs.append) for mat in mats for part in wire.split(mat)]
        seed=(18201 if role=='recheck' else 18121)+b
        trace,cost=cw.boot(event,pads[b*8192:(b+1)*8192].tobytes(),seed,12,0,jobs,None)
        check(len(trace)==180 and len(obs)==12 and all(m==255 and not st.any()
              for m,_,st,_,_ in trace),'trace')
        for i,m in enumerate(mats):
            check(wire.join(obs[2*i:2*i+2]).tobytes()==m.tobytes(),'wire bytes')
        costs.append(cost)
    for i in range(n):
        check(a['wire'][i].tobytes().hex()==sha(js[i].tobytes()+late[i].tobytes()) and
              loans.seal({k:v[i] for k,v in a.items()})==r['seals'][i],'live seal')
        for k in range(2):
            ref=reference(a['z'][i,k],late[i],blob)
            for field,values in ref.items():
                target=a[field][i,k]
                err=max(err,float(np.max(abs(values-target))))
                check(np.array_equal(np.sign(values),np.sign(target)),'precision')
    check(err<1e-10,'independent')
    if role=='recheck':
        check(all(np.array_equal(a[key][:,0],a[key][:,1]) for key in a if key!='wire') and
              np.array_equal(a['z'][:,0],p.spent('read','z')),'spent duplicate')
    return dict(max_error=err,loans=n*6,epochs=n*30,owners=n//2,traffic=np.sum(costs,axis=0).tolist())


def canonical(v,first):
    # (...,world,op) ordered within groups of eight.
    return np.where(first.repeat(2,axis=1)[(...,)+(None,)]==0,v,v[...,::-1])


def qualification():
    buf,deny,first=p.prepare(32)
    replay=check_stage('recheck',buf,deny)
    a=arrays('recheck')
    from study import image
    z=image(p.spent_meta('opening')['two'])[:32].reshape(-1,2,16)/524288.
    with np.load(io.BytesIO(buf),allow_pickle=False) as data:
        q=data['late'][:,:4].reshape(-1,2,16)
    y=z@q.swapaxes(-1,-2)
    y[:,:,1]*=y[:,:,0]
    v=canonical(a['margins'][:,0,0],first).reshape(-1,2,2)
    return dict(replay=replay,single=(v*y>0).sum((0,1)).tolist(),
                rank=(np.diff(v,axis=1)*np.diff(y,axis=1)>0).sum((0,1)).tolist())


if __name__=='__main__':
    print(qualification())
