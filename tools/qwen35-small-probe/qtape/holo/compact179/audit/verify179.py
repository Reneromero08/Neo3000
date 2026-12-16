"""Supplemental offline audit. Runs after opening. Regenerates sealed blobs locally. No Qwen access."""
from pathlib import Path
from hashlib import sha256
import json
import numpy as np

root = Path(__file__).resolve().parents[6]/'lab'
prefix = 'neo-infinity-compact-179-'
names = "teacher exact all32 all16 medium double single half byte refined affine".split()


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


def reconstruct(k,b,u):
    header = np.frombuffer(b[-88:],'<f8')
    if k=='exact':
        raw = int.from_bytes(b[:26784],'little')
        vals = []
        for i in range(7936):
            vals.append(((raw & 134217727)^67108864)-67108864)
            raw >>= 27
        assert raw==0
        m = np.hstack((unit(np.reshape(vals,(248,32))),
                       np.frombuffer(b[26784:-96],'<f8').reshape(248,16)))
        assert m.tobytes()+b[-96:]==reference.tobytes()
    elif k=='affine':
        w = np.frombuffer(b[:-88],'<f8').reshape(33,16)
        return np.column_stack([u,np.ones(len(u))])@w,header
    elif k=='byte':
        def block(raw,n):
            q = np.frombuffer(raw,'i1',count=n*81).reshape(81,n)
            scale = np.frombuffer(raw,'<f2',offset=n*81).astype(float)
            return (q.T*scale).T
        m = np.column_stack([block(b[:2754],32),block(b[2754:-88],16)])
    else:
        dtype = dict(teacher='<f8',all32='<f4',double='<f8',single='<f4').get(k,'<f2')
        m = np.frombuffer(b[:-96 if k in names[:4] else -88],dtype).astype(float).reshape(-1,48)
    out = []
    for rows in np.split(u,16):
        dots = np.einsum('ik,jk->ij',rows,m[:,:32])
        if k in names[:4]:
            # Only the unrounded dictionary has mathematically unit keys.
            if k in names[:2]:
                exponent = -2*np.square(rows[:,None]-m[:,:32]).sum(-1)
            else:
                exponent = 4*(np.minimum(dots,1)-1)
        else:
            exponent = dots-4.
        out.append(np.einsum('ij,jk->ik',np.exp(exponent),m[:,32:]))
    return np.vstack(out),header


def verify():
    stats = read('results')
    assert {k:sha256(bytes.fromhex(v)).hexdigest() for k,v in key.items()}==read('design')['pins']
    for path,h in stats['files'].items():
        assert sha256((root/(prefix+path)).read_bytes()).hexdigest()==h
    j = arrays('encode')['J']
    a = arrays('read')
    import sys
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
    import reduce179
    bank,_ = reduce179.fitbank()
    assert reference.tobytes()==bank['teacher'].tobytes()
    receipt = read('read')
    assert len({v['owner'] for v in [receipt['install'],*receipt['events']]})==17
    for i,scene in enumerate(j):
        assert sha256(scene.tobytes()).digest()==a['wire'][i].tobytes()
    z = a['z'].reshape(-1,16)
    u = unit(j.reshape(-1,32))
    truth,_ = signs(np.vstack([answer(2),answer(3)]))
    for i,k in enumerate(names):
        raw = bank[k].tobytes()
        assert len(raw)==stats['sizes'][k] and sha256(raw).hexdigest()==receipt['bank'][k]
        direct,h = reconstruct(k,raw,u)
        direction = np.linalg.norm(z,axis=1,keepdims=True)*unit(h[0]*unit(direct)+(1-h[0])*unit(z))
        direction = direction.reshape(128,8,16)
        delta = abs(direction-a['directions'][:,i]).max()
        assert delta<1.e-10,(k,delta)
        decision,bins = signs(direction)
        p = np.where(decision,h[1:][bins],1.-h[1:][bins])
        assert np.array_equal(p,a['prob'][:,i]),k
        if not i:
            ref,refp = decision,p
        for panel,part in [('two',slice(64)),('three',slice(64,None))]:
            row = stats[panel][k]
            assert np.abs(((p[part]-truth[part])**2).mean()-row['brier'])<1.e-14
            assert (decision[part]==truth[part]).sum()==row['correct']
            assert (decision[part]!=ref[part]).sum()==row['flips']
            assert (p[part]!=refp[part]).sum()==row['changed']
        print(k,'max coordinate gap',delta)
    print('Verified 720896 probabilities and 22 panel losses via separate reconstruction.')


if __name__=='__main__':
    key = read('opening')
    reference = np.load(root/'neo-infinity-jonly-178-fit.npz',allow_pickle=False)['kernel']
    verify()
