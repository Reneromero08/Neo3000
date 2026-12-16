"""CatCAS only. No scoring or private keys. The same sealed cameras serve both arms."""
from pathlib import Path
from types import SimpleNamespace
from hashlib import sha256
import sys
import runpy
import numpy as np

ID='neo-infinity-neutral-182'
CAP='d8254e6684c361e6cf77cb7245b51c40cb5bd0b4df88437fc52de106cf77bf79'


def context():
    path=Path('bin/g-q181-'+CAP[:14])
    if path.is_symlink() or sha256(path.read_bytes()).hexdigest()!=CAP:
        raise ValueError('capture')
    c=SimpleNamespace(**runpy.run_path(str(path)))
    s,rig,pre=c.context()
    study=s.api.load('g-study',s.e.STUDY)
    return c,s,rig,pre,study


def cameras(s,study):
    return [study.Camera(s.api,s.rig,k) for k in 'DB']


def sample(cam,x):
    obj=cam.sensor(x)
    h=cam.net.embed(cam.w,obj[:,None,:])
    return cam.net.blocks(cam.w,h,0,4)[:,0].copy()


def collect(s,study,x):
    rig=s.rig
    sensor=rig.session.c.sensor
    rig.open_archive()
    log=[]
    out={}
    with s.c.worker(s.api,rig,False,log) as step:
        anchors,ref=rig.session.pr.public()
        def check():
            for i,row in enumerate(sensor(anchors[:4],'A')):
                s.api.need(step(row[None])[1].tobytes()==ref[i,1].tobytes(),'reference')
        check()
        rows=[]
        for i,v in enumerate(x):
            rows.append(step(sensor(v[None],'A'))[1][0].copy())
            if i%128==127:
                print('Qwen',i+1,flush=True)
        check()
        out['A']=np.stack(rows)
    archive=rig.close_archive()
    models={}
    for tag,cam in zip('DB',cameras(s,study),strict=True):
        models[tag]=cam.sha
        out[tag]=np.vstack([sample(cam,x[i:i+64]) for i in range(0,len(x),64)])
        rig.room()
        print(tag,len(x),flush=True)
    s.api.need(log[0]['steps']==len(x)+8 and all(len(np.unique(v,axis=0))==len(x)
               for v in out.values()),'samples')
    return out,dict(models=models,archive=archive,io=log,worker=s.c.WORKER)


def main(role,revision,packet,controller,*args):
    c,s,rig,pre,study=context()
    api=s.api
    api.need(role in ('cal','pairs','blind','relay','pilot','dry') and
             api.pin('g-n182',controller).resolve()==Path(__file__).resolve(),'controller')
    info=dict(packet=packet,revision=revision,rig=c.RIG,firmware=s.p.ELF,study=s.e.STUDY,extras=args)
    with np.load(api.pin('g-batch',packet),allow_pickle=False) as data:
        req={k:data[k] for k in data.files}
    if role=='cal':
        api.need(set(req)=={'x'} and req['x'].shape==(2048,16) and req['x'].dtype=='<i4','cal')
        att=api.Attempt(s.rig,ID+'-'+role,controller)
        out,extra=collect(s,study,np.ldexp(req['x'].astype(float),-19))
    else:
        module=api.load('g-n182',args[0])
        att=api.Attempt(s.rig,ID+'-'+role,controller)
        out,extra=module.run(sys.modules.get('__main__'),s,rig,pre,study,req,role,*args[1:])
    c.publish(s,att,out,**info,**extra)


if __name__=='__main__':
    main(*sys.argv[1:])
