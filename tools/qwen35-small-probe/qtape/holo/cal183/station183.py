"""Remote adapter. Only the sender projection differs from the 182 live callbacks."""
import sys
import runpy
from hashlib import sha256
from pathlib import Path
from types import SimpleNamespace
import numpy as np


def project(views,params):
    out={}
    for k in 'ADB':
        z=(views[k].astype(float)-params[k+'mu'])@params[k+'P']
        def affine(x,w):
            return x@w[:-1]+w[-1]
        code=affine(z,params[k+'map'])
        v=affine(code,params['decoder'])
        arms='frozen gain own32 joint32 direct256 own256 unsupervised omit'.split()
        values=[affine(z,params[k+t]) for t in arms]
        out[k+'pred']=np.stack(values+[v,affine(z,params[k+'wrong']),
                                        v/np.linalg.norm(v,axis=1,keepdims=True)],axis=1)
        out[k+'code']=code
    return out


def main(role,revision,packet,controller,prior,experiment,alg,transport,native,*deny):
    path=Path('bin/g-n182-'+prior[:14])
    if path.is_symlink() or sha256(path.read_bytes()).hexdigest()!=prior:
        raise ValueError('station')
    station=SimpleNamespace(**runpy.run_path(str(path)))
    c,s,rig,pre,study=station.context()
    api=s.api
    api.need(role in ('blind','relay','pilot') and
             api.pin('g-n182',controller).resolve()==Path(__file__).resolve(),'station')
    with np.load(api.pin('g-batch',packet),allow_pickle=False) as data:
        req={k:data[k] for k in data.files}
    ideal=bool(int(req.pop('ideal'))) if role=='relay' else False
    prefix='neo-infinity-cal-183'+('-ideal' if ideal else '')
    att=api.Attempt(s.rig,prefix+'-'+role,controller)
    e=api.load('g-n182',experiment)
    e.project=project
    out,info=e.run(station,s,rig,pre,study,req,role,alg,transport,native,*deny)
    c.publish(s,att,out,**info,packet=packet,revision=revision,rig=c.RIG,
              firmware=s.p.ELF,study=s.e.STUDY,extras=[prior,experiment,alg,transport,native,*deny])


if __name__=='__main__':
    main(*sys.argv[1:])
