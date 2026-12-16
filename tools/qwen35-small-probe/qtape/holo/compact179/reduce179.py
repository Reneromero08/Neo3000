"""Reduced exponential dictionary. Fits only the fixed teacher on spent Js."""
from pathlib import Path
from hashlib import sha256
import numpy as np
import scipy
from scipy.optimize import minimize

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[4]
PINS = {
'jonly-178-fit':'735c6f8f30d4d3f58c35e0cbfcf01c02084e920c8d559a03e76c9841c89e1aa8',
'jonly-178-encode':'2eee955608d29bcf7820eac80bf13fa2991eb6435581b4661caa6c75851daed8',
'decide-176-first':'b41fd4f8d2631d19ca45fa6394541e63936111d461cfc1ca9f707e66bb13cb2e',
'feral-177-first':'3b3ccb4e58b8f44953fae6928077e4c87d557ad7a8c98590f7290d1598e42494'}


def get(name,field):
    path = ROOT/'lab'/('neo-infinity-'+name+'.npz')
    if sha256(path.read_bytes()).hexdigest()!=PINS[name]:
        raise ValueError(name)
    with np.load(path,allow_pickle=False) as archive:
        return archive[field]


def unit(a):
    return a/np.linalg.norm(a,axis=1,keepdims=True)


def data():
    teacher = get('jonly-178-fit','kernel')
    m = teacher[:-12].reshape(248,48)
    assert tuple(teacher[-12:-10])==(2.,.75)
    h = get('jonly-178-encode','J')
    dev = unit(h[::2].reshape(-1,32))
    train = np.vstack([m[:,:32],unit(get('decide-176-first','message').reshape(-1,32)),
                       unit(get('feral-177-first','message').reshape(-1,32)),
                       unit(h[1::2].reshape(-1,32))])
    return train,dev,teacher


def target(x,teacher):
    m = teacher[:-12].reshape(248,48)
    return np.exp(4*(x@m[:,:32].T-1))@m[:,32:]


def start(x,n):
    # Seed farthest directions deterministically, then relax a reduced basis.
    score = np.ones(len(x))*2
    ids = [int(np.argmax(x@x.mean(0)))]
    for _ in range(n-1):
        score = np.minimum(score,1-x@x[ids[-1]])
        ids.append(int(score.argmax()))
    return 4*x[ids]


def solve(k,x,y,reg=1e-4):
    # Weighted variable projection. Envelope derivative holds at the inner solution.
    norm = np.linalg.norm(y,axis=1,keepdims=True)
    a = np.exp(x@k.T-4)/norm
    t = y/norm
    v = np.linalg.solve(a.T@a+reg*np.eye(len(k)),a.T@t)
    residual = a@v-t
    loss = (np.sum(residual**2)+reg*np.sum(v**2))/len(x)
    grad = (2/len(x))*((residual@v.T)*a).T@x
    return loss,grad,v


def fit(x,y,n,steps):
    def f(flat):
        loss,g,_ = solve(flat.reshape(n,32),x,y)
        return loss,g.ravel()
    init = start(x,n)
    # Component bounds on box, ample room for the fitted radius.
    r = minimize(f,init.ravel(),jac=True,method='L-BFGS-B',bounds=[(-6,6)]*init.size,
                 options=dict(maxiter=steps,maxcor=12,ftol=1.e-12,gtol=1.e-9))
    if r.status not in (0,1) or not np.isfinite(r.fun):
        raise ValueError(str(r.message))
    k = r.x.reshape(n,32)
    cost,g,v = solve(k,x,y)
    return np.column_stack([k,v]),dict(iterations=r.nit,loss=cost,status=r.status)


def infer(x,m):
    return unit(np.exp(x@m[:,:32].T-4)@m[:,32:])


def integers(keys):
    # Historical J rows have 26 magnitude bits and a shared dyadic exponent.
    _,exp = np.frexp(np.max(abs(keys),axis=1,keepdims=True))
    z = np.ldexp(keys,26-exp)
    if not np.array_equal(z,z.astype('<i4')) or (abs(z)>=2**26).any():
        raise ValueError('not 26-bit dyadic')
    return z.astype('<i4')


def pack_exact(t):
    import json
    src = ROOT/'lab/neo-infinity-feral-177-design.json'
    raw = src.read_bytes()
    if sha256(raw).hexdigest()!='66b6d1a3696e873adf3d5aae9db959461caee4a581e141300e82601dccfa8084':
        raise ValueError('J source')
    z = integers(np.array(json.loads(raw)['calibration']['keys']))
    table = t[:-12].reshape(248,48)
    assert np.array_equal(unit(z.astype(float)),table[:,:32])
    bits = np.unpackbits(z.view('u1').reshape(-1,4),axis=1,bitorder='little')[:,:27]
    return np.packbits(bits,axis=None,bitorder='little').tobytes()+table[:,32:].tobytes()+t[-12:].tobytes()


def quantize(w):
    scale = (abs(w).max(axis=1,keepdims=True)/127).astype('<f2')
    q = np.rint(w/scale).clip(-127,127).astype('i1')
    return q.astype(float)*scale, q.tobytes()+scale.tobytes()


def small(m,x,y):
    k,bk = quantize(m[:,:32])
    _,_,v = solve(k,x,y)
    coeff,bv = quantize(v)
    return np.column_stack([k,coeff]),bk+bv


def history():
    # Only the separately labelled refinement uses old cue targets.
    import json
    k,v = [],[]
    for name in ('decide-176-first','feral-177-first'):
        j = get(name,'message').reshape(-1,32)
        k.append(unit(j))
        pre = name.split('-first')[0]
        src = ROOT/'lab'/('neo-infinity-'+pre+'-opening.json')
        digest = {'decide-176':'c8c87dc6c9ab1498373b01029be51c3bbb620f4bf21a36180c22d7649bdf927e',
                  'feral-177':'986e566f2a655e7d1d8b63521693ba6922724111bfbf63dd99469bb8c9e4e01c'}[pre]
        if sha256(src.read_bytes()).hexdigest()!=digest:
            raise ValueError(pre)
        import sys
        sys.path.insert(0,str(HERE.parent/'decision'))
        from study import image
        val = image(json.loads(src.read_bytes())['image']).reshape(-1,16)
        v.append(val/524288)
    return np.vstack([a[:512] for a in k]),np.vstack(v)


def fitbank():
    x,d,t = data()
    hdr = t[-11:].tobytes()
    y = target(x,t)
    bank = {'teacher':t.tobytes(),'exact':pack_exact(t)}
    log = {}
    def save(name,m,raw,info):
        bank[name] = raw+hdr
        score = np.mean((unit(target(d,t))*infer(d,m)).sum(1))
        log[name] = dict(**info,dev_teacher_cos=float(score))
    for n,dtype,label in [(11,'<f8','double'),(22,'<f4','single'),(44,'<f2','half'),
                          (81,None,'byte'),(128,'<f2','medium')]:
        m,info = fit(x,y,n,300)
        if dtype:
            stored = m.astype(dtype)
            save(label,stored.astype(float),stored.tobytes(),info)
        else:
            quant,b = small(m,x,y)
            save(label,quant,b,info)
    # A distinct candidate changes the target on old examples. Never call it exact.
    k,truth = history()
    goal = .4*unit(target(k,t))+.6*truth
    student,info = fit(k,goal,44,200)
    stored = student.astype('<f2')
    save('refined',stored.astype(float),stored.tobytes(),info)
    table = t[:-12].reshape(248,48)
    for name,dtype in [('all32','<f4'),('all16','<f2')]:
        bank[name] = table.astype(dtype).tobytes()+t[-12:].tobytes()
    ridge = get('jonly-178-fit','ridge')
    a = ridge[:-12].reshape(248,48)
    w = np.vstack((a[:,:32].T@a[:,32:],ridge[-12]*a[:,32:].sum(0)))
    bank['affine'] = w.tobytes()+ridge[-11:].tobytes()
    return {k:np.frombuffer(v,'u1') for k,v in bank.items()},log


if __name__=='__main__':
    b,l = fitbank()
    print({k:v.nbytes for k,v in b.items()},l)
