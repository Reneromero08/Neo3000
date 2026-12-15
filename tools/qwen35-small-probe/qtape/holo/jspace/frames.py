"""Independent cameras, train-only PCA and coordinate changes. Observation rows."""
import numpy as np


def check(value, message):
    if not value:
        raise ValueError(message)


def unit(x):
    size = np.linalg.norm(x,axis=-1,keepdims=True)
    check(np.isfinite(size).all() and size.min()>1e-10,"norm")
    return x/size


def polar(cross):
    u,s,vh = np.linalg.svd(cross,full_matrices=False)
    check(s[-1] > 1e-10*s[0] and s[0]>0, "degenerate Procrustes")
    return u @ vh


def rotation(a,b):
    check(a.shape==b.shape and len(a)>a.shape[1],"alignment dimensions")
    return polar(a.T @ b)


def bf16(x):
    bits = np.ascontiguousarray(x,dtype="<f4").view("<u4")
    return ((bits+0x7fff+((bits>>16)&1))>>16).astype("<u2")


class Frame:
    """A single global scale per width. Donor projection bank matches the guest."""
    def __init__(self, train, donor=False):
        y = np.asarray(train,float)
        self.center = y.mean(0)
        _,s,vt = np.linalg.svd(y-self.center,full_matrices=False)
        check(len(s)>=256 and s[255]>1e-10*s[0],"principal rank")
        v = vt[:256]
        self.basis = v*np.sign(v[np.arange(256),abs(v).argmax(1)])[:,None]
        self.donor = donor
        if donor:
            self.words = bf16(self.basis)
            self.basis = (self.words.astype("<u4")<<16).view("<f4").astype(float)
        self.raw = self.project(y)
        self.col_energy = (self.raw**2).mean(0)

    def project(self,x):
        z = np.asarray(x,float)-self.center
        if self.donor:
            z = z.astype("<f4").astype(float)
        return z @ self.basis.T

    def radius(self,d):
        return np.sqrt(self.col_energy[:d].sum())

    def coords(self,d):
        return self.raw[:,:d]/self.radius(d)

    def restore(self,z):
        d = z.shape[1]
        return self.center + (z @ self.basis[:d])*self.radius(d)


def orthogonal_random(d):
    q,r = np.linalg.qr(np.random.default_rng(58116).normal(size=(d,d)))
    return q*np.sign(r.diagonal())


def joint(views,iterations=12):
    """Generalized orthogonal Procrustes. The orientation of J is arbitrary."""
    ref = views[0]
    for _ in range(iterations):
        maps = [rotation(x,ref) for x in views]
        ref = sum(x @ r for x,r in zip(views,maps,strict=True))/len(views)
    return maps,ref


def transport(cost,eps):
    k = np.exp(-np.minimum(60.,(cost-cost.min())/eps))
    v = np.ones(len(cost))
    for _ in range(160):
        u = 1/(k @ v)
        v = 1/(k.T @ u)
    mass = u[:,None]*k*v
    residue = float(np.max(np.abs(mass.sum(1)-1)))
    check(np.isfinite(residue) and np.allclose(mass.sum(0),1.),"transport")
    return mass,residue


def distance(x,y):
    return np.maximum(0,(x*x).sum(1)[:,None]+(y*y).sum(1)-2*(x @ y.T))


def wasserstein(a,b):
    """Unsupervised, regularized Wasserstein-Procrustes approximation.
    Canonicalize independently, initialize by distance profiles, then alternate.
    """
    def prepare(x):
        z = unit(np.asarray(x,float))
        z = z[np.lexsort(z.T[::-1])]
        return z,np.sort(distance(z,z),axis=1)[:,1:]
    check(a.shape==b.shape and len(a)>a.shape[1],"clouds")
    x,u = prepare(a)
    y,v = prepare(b)
    cost = distance(u,v)/u.shape[1]
    mass,err = transport(cost,max(float(np.median(cost))*.12,1e-7))
    errors = [err]
    for eps in [.24,.18,.14,.12,.10,.10,.10,.10]:
        r = polar(x.T @ (mass @ y))
        mass,err = transport(distance(x @ r,y),eps)
        errors.append(err)
    r = polar(x.T @ (mass @ y))
    return r,dict(max_residual=max(errors),last_residual=errors[-1],
                  mean_cost=float((mass*distance(x @ r,y)).sum()/len(x)))


def rank(z):
    s = np.linalg.svd(z-z.mean(0),compute_uv=False)
    p = s**2 / (s@s)
    return float(1/(p@p))
