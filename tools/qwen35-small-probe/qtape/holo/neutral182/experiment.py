"""CatCAS live V16 callbacks. This module has no targets, panel labels or scoring code."""
import sys
from hashlib import sha256
import numpy as np


def hash_row(record):
    h=sha256()
    for k,v in sorted(record.items()):
        h.update(repr((k,v.shape,v.dtype.str)).encode())
        h.update(v.tobytes())
    return h.hexdigest()


def project(views,params):
    # Every output derives from a tape reply. Keep widths and maps separate.
    out={}
    for arm in 'NT':
        for k in 'ADB':
            name=arm+k
            hidden=views[k].astype(float)
            full=(hidden-params[name+'mu'])@params[name+'P']
            out[name]=full
            for n in (16,32,64,128,256):
                p=name+str(n)
                z=full[:,:n]/params[p+'scale']
                if p=='NA32':
                    out['message']=z.copy()
                own=params[p+'own']
                decoder=params[arm+str(n)+'decoder']
                r=params[p+'R']
                mapped=(z@r)@decoder[:-1]+decoder[-1]
                out[p]=np.concatenate([(z@own[:-1]+own[-1])[None],mapped])
    return out


def sweep(station,s,rig,study,loans,req,run,info):
    x=req.pop('x')
    s.api.need(x.shape==(512,16) and x.dtype=='<i4','blind shapes')
    cams=station.cameras(s,study)
    info['models']={k:c.sha for k,c in zip('DB',cams)}
    log=[]
    s.rig.open_archive()
    sensor=s.rig.session.c.sensor
    with s.c.worker(s.api,s.rig,False,log) as step:
        anchors,ref=s.rig.session.pr.public()
        def anchor():
            for i,row in enumerate(sensor(anchors[:4],'A')):
                s.api.need(step(row[None])[1].tobytes()==ref[i,1].tobytes(),'reference')
        anchor()
        def batch(i,seal):
            def accept(payload):
                raw=payload.astype(float)/524288.
                a=np.stack([step(sensor(v[None],'A'))[1][0].copy() for v in raw])
                views={'A':a,'D':station.sample(cams[0],raw),'B':station.sample(cams[1],raw)}
                seal(dict(**views,**project(views,req)))
            yield loans.job(x[i*8:i*8+8],accept)
        run(8,8,1,batch)
        anchor()
    info.update(archive=s.rig.close_archive(),io=log,worker=s.c.WORKER)


def read(head,t,cut=False):
    v,q=t[:,0].astype(float),t[:,1].astype(float)
    delta=np.zeros_like(q) if cut else v-q
    return np.column_stack([delta,q])@head[:-1]+head[-1]


def transmit(wire,payload,consume):
    got=[]
    def take(x):
        got.append(x)
        if len(got)==2:
            value=wire.join(got)
            consume(value)
            if value.tobytes()!=payload.tobytes():
                raise ValueError('wire')
    for part in wire.split(payload):
        yield wire.lease(part,take)


def relay(station,s,study,wire,native,req,run,pilot):
    cameras=dict(zip('DB',station.cameras(s,study)))
    n=1 if pilot else 32
    s.api.need(req['j'].shape==(n,8,32) and req['private'].shape==(n,2,8,16),'relay')
    def infer(k,x,u):
        depth=int(req[k+'layer'])
        return list(native.features(cameras[k],x,u,depth))[-1]
    def batch(i,seal):
        # All observed outputs are retained as classical evidence.
        record={}
        u=dict(zip('DB',req['private'][i]))
        def receive(z):
            w=req['decoder']
            record['in']=z
            record['z']=z@w[:-1]+w[-1]
        yield from transmit(wire,req['j'][i],receive)
        for p,k in ('DB','BD'):
            a=infer(p,record['z'],u[p])
            record[p+'one']=a
            first=read(req[p+'w'],a)
            cut=read(req[p+'w'],a,True)
            def second(t):
                # Both counterfactual and live outputs must traverse the wire.
                record[p+'bridge']=t
                x,c=np.hsplit(t,2)
                pair=infer(k,np.vstack([x,c]),np.tile(u[k],(2,1)))
                record[p+'two']=pair
                record[p+'answer']=np.stack([read(req[k+'w'],pair[:8]),
                    read(req[k+'w'],pair[8:]),read(req[k+'w'],pair[:8],True)])
            yield from transmit(wire,np.column_stack([first,cut]),second)
            # A second physical write with the wrong partner, retaining the private input.
            def altered(t):
                record[p+'altered']=t
                h=infer(k,t[:,:16],u[k])
                record[p+'wrong']=h
                record[p+'mutation']=read(req[k+'w'],h)
            yield from transmit(wire,np.column_stack([first[np.arange(8)^1],cut]),altered)
        seal(record)
    run(n,1,10,batch)
    return {k:c.sha for k,c in cameras.items()}


def run(station,s,rig,pre,study,req,role,alg,transport,native_hash,*deny):
    api=s.api
    check=api.need
    check(role in ('blind','relay','pilot','dry'),'role')
    if role=='blind':
        check(not deny,'sender')
        s.a.masked(s.a.MASK)
    else:
        check(len(deny)==1,'reader')
        s.a.masked(['bin/g-batch-'+deny[0][:14]])
    sys.modules['engine']=api.load('g-n182',alg)
    loans=api.load('g-n182',transport)
    sys.modules['loans']=loans
    native=api.load('g-n182',native_hash)
    wire=api.load('g-feral',pre.WIRE)
    base=api.load('g-decide',pre.BASE)
    prior=s.load('commission',base.COMMISSION)
    check(prior['controller']==pre.RIG and prior['attached']==rig.attach(s),'attach')
    events,rows,marks=[],[],[]
    pads=req.pop('pads')
    start={'blind':182101,'relay':182201,'pilot':182301,'dry':182302}[role]
    info=dict(events=events,seals=marks,wire=pre.WIRE,seed=start)
    def execute(count,group,jobs_per,batch):
        check(pads.size==8192*count and pads.dtype=='u1','pads')
        for b in range(count):
            def jobs():
                for i in range(b*group,(b+1)*group):
                    def seal(row):
                        check(len(rows)==i,'order')
                        marks.append(hash_row(row))
                        rows.append(row)
                    yield from batch(i,seal)
            record,taps=rig.launch(s,start+b,pads[b*8192:b*8192+8192].tobytes(),
                                     jobs_per*group,jobs())
            check(len(taps)==(24 if role=='blind' else 150) and
                  all(t[0]==255 and not t[2].any() for t in taps) and
                  all(not t[3].any() for t in taps[2::3]),'terminal')
            events.append(record)
            print('restored',b+1,flush=True)
        check(len(rows)==count*group and marks==[hash_row(row) for row in rows],'seal')
    if role=='blind':
        sweep(station,s,rig,study,loans,req,execute,info)
    else:
        info['models']=relay(station,s,study,wire,native,req,execute,role!='relay')
    return {k:np.stack([row[k] for row in rows]) for k in rows[0]},info
