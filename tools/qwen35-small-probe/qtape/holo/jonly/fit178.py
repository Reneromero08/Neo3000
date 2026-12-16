"""Offline numerical assets. This program is never given the fresh draw."""
import json
import sys
from hashlib import sha256
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[4]
sys.path.insert(0,str(HERE.parent/'decision'))
import engine as e
import study
import channel as c
from engine import check

PINS = {
    'feral-177-design.json':'66b6d1a3696e873adf3d5aae9db959461caee4a581e141300e82601dccfa8084',
    'decide-176-first.npz':'b41fd4f8d2631d19ca45fa6394541e63936111d461cfc1ca9f707e66bb13cb2e',
    'decide-176-opening.json':'c8c87dc6c9ab1498373b01029be51c3bbb620f4bf21a36180c22d7649bdf927e',
    'feral-177-first.npz':'3b3ccb4e58b8f44953fae6928077e4c87d557ad7a8c98590f7290d1598e42494',
    'feral-177-opening.json':'986e566f2a655e7d1d8b63521693ba6922724111bfbf63dd99469bb8c9e4e01c'}
WEIGHTS = (.25,.5,.75,1.)
PENALTIES = (.0001,.001,.01,.1,1.,10.)


def pinned(k):
    p = ROOT/'lab'/('neo-infinity-'+k)
    check(sha256(p.read_bytes()).hexdigest()==PINS[k],'historical source')
    return p


def history():
    q = json.loads(pinned('feral-177-design.json').read_bytes())['calibration']
    def panel(prefix):
        key = json.loads(pinned(prefix+'-opening.json').read_bytes())['image']
        x = study.image(key)
        with np.load(pinned(prefix+'-first.npz'),allow_pickle=False) as data:
            check(np.array_equal(data['raw'][:64],e.raw(x)),'historical target')
            j = data['message'][:64].reshape(-1,32)
            z = data['z'][:64].reshape(-1,16)
        return c.unit(j),z,x.reshape(-1,16)
    return (c.unit(np.asarray(q['keys'])),np.asarray(q['values'])),panel('decide-176'),panel('feral-177')


def candidates(name,k,y):
    if name in ('feral','permuted'):
        if name=='permuted':
            y = y[np.random.default_rng(178).permutation(len(y))]
        yield 3.,0.,np.column_stack([k,y])
        return
    for a in dict(ridge=(.1,1.),kernel=(.125,.5,1.,2.,4.,8.,16.),expanded=(.5,1.,2.,4.))[name]:
        if name=='expanded':
            features = c.features(k,a)
            gram = features@features.T
        else:
            gram = c.gram(name,k,k,a)
        for reg in PENALTIES:
            dual = np.linalg.solve(gram+reg*np.eye(len(k)),y)
            table = (features.T@dual).reshape(248,48) if name=='expanded' else np.column_stack([k,dual])
            yield a,reg,table


def fit():
    (k,x),dev,cal = history()
    check(k.shape==(248,32) and x.shape==(248,16),'fit bank')
    models,selection = {},{}
    for name in (*c.ARMS,'permuted','frozen'):
        if name=='frozen':
            p = cal[1]
            payload = np.empty(0)
        else:
            best = float('inf')
            for a,reg,table in candidates(name,k,x/524288):
                d = c.direction(name,dev[0],table,a)
                for weight in ((.5,) if name in ('permuted',) else WEIGHTS):
                    v = c.blend(dev[1],d,weight)
                    loss = float(1.-(c.unit(v)*c.unit(dev[2].astype(float))).sum()/len(d))
                    if loss<best:
                        best = loss
                        selected = (a,reg,weight,table)
            a,reg,weight,table = selected
            selection[name] = dict(parameter=a,ridge=reg,blend=weight,dev_loss=best)
            p = c.blend(cal[1],c.direction(name,cal[0],table,a),weight)
            payload = np.r_[table.ravel(),a,weight]
        # Estimate reliability only on unreflected decisions in a separate spent bank.
        signs,bins = e.bins(p.reshape(64,8,16))
        bins = bins[:,:,0]
        hit = signs[:,:,0]==e.raw(cal[2].reshape(64,8,16))[:,:,0]
        n = np.bincount(bins.ravel(),minlength=10)
        wins = np.bincount(bins[hit],minlength=10)
        model = np.r_[payload,np.maximum(.5,(wins+1)/(n+2))].astype('<f8')
        check(model.nbytes==(80 if name=='frozen' else c.BYTES) and np.isfinite(model).all(),'size')
        model.setflags(write=False)
        models[name] = model
    return models,selection


if __name__=='__main__':
    m,s = fit()
    print(s,{k:v.nbytes for k,v in m.items()})
