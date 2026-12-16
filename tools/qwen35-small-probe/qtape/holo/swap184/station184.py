"""CatCAS entry point. Reuse 183 projection, 182 exchange and all safety checks."""
from hashlib import sha256
from pathlib import Path
from types import SimpleNamespace
import numpy as np
import runpy
import sys


def main(role,revision,packet,controller,projection,prior,experiment,alg,transport,native,*deny):
    path=Path('bin/g-n182-'+prior[:14])
    if path.is_symlink() or sha256(path.read_bytes()).hexdigest()!=prior:
        raise ValueError('station')
    station=SimpleNamespace(**runpy.run_path(str(path)))
    c,s,rig,pre,study=station.context()
    api=s.api
    api.need(role in ('blind','relay') and
             api.pin('g-n182',controller).resolve()==Path(__file__).resolve(),'station')
    with np.load(api.pin('g-batch',packet),allow_pickle=False) as data:
        req={k:data[k] for k in data.files}
    swap=bool(int(req.pop('swap'))) if role=='relay' else False
    prefix='neo-infinity-swap-184'+('-swap' if swap else '')
    att=api.Attempt(s.rig,prefix+'-'+role,controller)
    e=api.load('g-n182',experiment)
    e.project=api.load('g-n182',projection).project
    out,info=e.run(station,s,rig,pre,study,req,role,alg,transport,native,*deny)
    c.publish(s,att,out,**info,packet=packet,revision=revision,rig=c.RIG,
              firmware=s.p.ELF,study=s.e.STUDY,extras=[projection,prior,experiment,alg,transport,native,*deny])


if __name__=='__main__':
    main(*sys.argv[1:])
