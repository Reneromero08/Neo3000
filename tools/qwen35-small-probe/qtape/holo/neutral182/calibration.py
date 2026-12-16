import numpy as np
import station_launch as l
from study import image
import json


def quantize(v):
    y=v/np.linalg.norm(v,axis=-1,keepdims=True)
    return np.rint(y*524288).astype('<i4')


def frames():
    g=np.random.default_rng(182013)
    def frame():
        u,r=np.linalg.qr(g.normal(size=(16,16)))
        return u*np.sign(np.diag(r))
    clean=np.vstack([frame() for _ in range(24)])
    x=np.vstack([clean,np.roll(clean,8,axis=1)])
    skew=x.copy()
    skew[:,8:]*=.2
    v=quantize(g.normal(size=(128,16)))
    spent=json.loads((l.ROOT/'lab/neo-infinity-qual-181-image-key.json').read_bytes())['stroke']
    t=np.vstack([quantize(x),quantize(skew),v,image('182505')[:16].reshape(-1,16),
                 image(spent)[:32].reshape(-1,16)])
    l.check(t.shape==(2048,16) and len(np.unique(t,axis=0))==2048,'calibration')
    return t


if __name__=='__main__':
    l.run('cal',l.packet(x=frames()),[l.HERE/'station.py'])
