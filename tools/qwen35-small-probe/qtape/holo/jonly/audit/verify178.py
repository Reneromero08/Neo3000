"""Supplemental offline audit. Runs after opening. No refitting or model access."""
from pathlib import Path
from hashlib import sha256
import json
import numpy as np

root = Path(__file__).resolve().parents[6]/'lab'
prefix = 'neo-infinity-jonly-178-'
names = ['feral','ridge','kernel','expanded','frozen','permuted']


def read(name):
    return json.loads((root/(prefix+name+'.json')).read_bytes())


def arrays(name):
    return dict(np.load(root/(prefix+name+'.npz'),allow_pickle=False))


def unit(x):
    return x/np.linalg.norm(x,axis=-1,keepdims=True)


def answer(x):
    # New implementation of the two ray/segment cameras.
    rng = np.random.default_rng(int(key['two' if x==2 else 'three'],16))
    points = rng.uniform(-.3,3.3,(512,x,2,2))
    u,v = points[:,:,0],points[:,:,1]
    d = v-u
    images = []
    for i in range(16):
        xy = np.array(divmod(i,4))
        a = np.clip(((xy-u)*d).sum(2)/(d*d).sum(2),0.,1.)
        dist = xy-(u+a[:,:,None]*d)
        images.append(np.exp(-(dist*dist).sum(2)/.38).sum(1))
    y = np.stack(images,axis=1)
    return np.rint(524288*unit(y-y.mean(1,keepdims=True))).astype('i8').reshape(64,8,16)


def questions():
    q = np.random.default_rng(176).integers(-16,17,size=(8,80,4,4))
    for i in range(4):
        a,b = 1-2*(i%2),1-2*(i//2)
        v = q[i]
        q[i] = v+a*v[:,:,::-1]+b*v[:,::-1,:]+a*b*v[:,::-1,::-1]
    return q.reshape(8,80,16)


def signs(x):
    dots = (x[...,None,:]*questions()).sum(-1)
    v,w = dots[...,48:64],dots[...,64:80]
    hit = np.concatenate([dots[...,:48]>=0,(v>=0)==(w>=0)],axis=-1)
    m = np.concatenate([np.abs(dots[...,:48]),np.minimum(abs(v),abs(w))],axis=-1)
    b = np.digitize(m,[2.,5.,10.,20.],right=True)
    b[...,48:] += 5
    return hit,b


def reconstruct(k,bank,u):
    m = bank[k]
    assert m.dtype=='<f8' and m.nbytes==95328
    tbl = m[:-12].reshape(248,48)
    param = m[-12]
    a,v = tbl[:,:32],tbl[:,32:]
    if k=='ridge':
        # Collapse to 528 doubles and apply as one affine map.
        return u@(a.T@v)+param*v.sum(0)
    if k=='expanded':
        col = [np.ones(len(u)),*u.T]
        for i in range(32):
            for j in range(i,32):
                if i<31:
                    col.append(u[:,i]*u[:,j]*param)
        for i in range(184):
            j = i//32
            col.append(u[:,i%32]*u[:,(i+j+1)%32]*u[:,(i+j+10)%32]*param**2)
        return np.stack(col,axis=1)@tbl.reshape(744,16)
    # Avoid the unit-dot shortcut in both nearest and kernel lookups.
    out = []
    for rows in np.split(u,16):
        d = np.square(rows[:,None]-a).sum(-1)
        if k=='kernel':
            out.append(np.exp(-param*d)@v)
        else:
            out.append(v[np.argsort(d,axis=1,kind='stable')[:,:3]].sum(1)/3.)
    return np.vstack(out)


def verify():
    stats = read('results')
    assert {k:sha256(bytes.fromhex(v)).hexdigest() for k,v in key.items()}==read('design')['pins']
    for path,h in stats['files'].items():
        assert sha256((root/(prefix+path)).read_bytes()).hexdigest()==h
    j = arrays('encode')['J']
    a = arrays('read')
    bank = arrays('fit')
    assert len({v['owner'] for v in read('read')['events']})==16
    for i,scene in enumerate(j):
        assert sha256(scene.tobytes()).digest()==a['wire'][i].tobytes()
    z = a['z'].reshape(-1,16)
    u = unit(j.reshape(-1,32))
    truth,_ = signs(np.vstack([answer(2),answer(3)]))
    for i,k in enumerate(names):
        m = bank[k]
        assert sha256(m.tobytes()).hexdigest()==read('read')['bank'][k]
        if k=='frozen':
            direction = z
        else:
            direct = reconstruct(k,bank,u)
            w = m[-11]
            direction = np.linalg.norm(z,axis=1,keepdims=True)*unit(w*unit(direct)+(1-w)*unit(z))
        direction = direction.reshape(128,8,16)
        delta = abs(direction-a['directions'][:,i]).max()
        assert delta<1.e-10,(k,delta)
        decision,bins = signs(direction)
        p = m[-10:][bins]
        p = np.where(decision,p,1.-p)
        assert np.array_equal(p,a['prob'][:,i]),k
        for panel,part in [('two',slice(64)),('three',slice(64,None))]:
            row = stats[panel]['metrics'][k]
            assert np.abs(((p[part]-truth[part])**2).mean()-row['brier'])<1.e-14
            assert (decision[part]==truth[part]).sum()==row['hits']
        print(k,'max coordinate gap',delta)
    print('Verified 393216 probabilities and 12 panel losses via separate reconstruction.')


if __name__=='__main__':
    key = read('opening')
    verify()
