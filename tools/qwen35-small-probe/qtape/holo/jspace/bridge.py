"""Shared frame and retrieval diagnostics. Rows may carry only unlabeled states."""
import numpy as np


def next_subject(f,z):
    return f.unit(np.roll(z,-1,axis=0))*np.linalg.norm(z,axis=1,keepdims=True)


def ridge(x,y,test):
    """Standardized calibration-only ridge without an unregularized inverse."""
    mean,base = x.mean(0),y.mean(0)
    std = np.maximum(x.std(0),1.e-6)
    z = (x-mean)/std
    cov = z.T @ z
    cov.flat[::len(cov)+1] += 0.002*np.sum(z*z)/len(z)
    return base+((test-mean)/std) @ np.linalg.solve(cov,z.T @ (y-base))


def blind_map(f,x,y):
    r,report = f.wasserstein(x,y)
    check,_ = f.wasserstein(np.roll(x,47,0),y[::-1])
    report["order_error"] = float(np.max(abs(check-r)))
    report["accepted"] = report["order_error"]<=1e-7 and report["max_residual"]<=.01
    return r,report


class Space:
    def __init__(self,f,views,raw,scale):
        a,b,c = views
        self.ab = f.rotation(a,b)
        self.ac = f.rotation(a,c)
        self.bc = f.rotation(b,c)
        half = len(a)//2
        self.bridge = f.rotation(a[:half],b[:half]) @ f.rotation(b[half:],c[half:])
        self.maps,self.centroid = f.joint(views)
        self.z = raw[:,:32]/scale
        self.common = self.z @ self.maps[0]
        self.common.setflags(write=False)
        gauge = f.orthogonal_random(32)
        self.j = {}
        self.gauge_error = 0.
        for name,m in zip("BC",self.maps[1:],strict=True):
            self.j[name] = self.common @ m.T
            alt = (self.common @ gauge) @ (m @ gauge).T
            err = float(abs(alt-self.j[name]).max())
            f.check(err<1e-10,"gauge")
            self.gauge_error = max(self.gauge_error,err)

    def codes(self,f,views):
        a,b,_ = views
        shift = next_subject(f,self.z)
        j_shift = next_subject(f,self.common)
        bad = f.rotation(a,np.roll(b,-1,0))
        both,meta = blind_map(f,a,b)
        h = len(a)//2
        separate,disjoint = blind_map(f,a[:h],b[h:])
        arms = dict(B={
            "paired32": self.z @ self.ab, "shift": shift @ self.ab, "wrong": self.z @ bad,
            "identity": self.z, "random": self.z @ f.orthogonal_random(32),
            "J": self.j["B"], "Jshift": j_shift @ self.maps[1].T,
            "unordered": self.z @ both, "unpaired": self.z @ separate,
        }, C={
            "paired32": self.z @ self.ac, "chain": self.z @ self.ab @ self.bc,
            "bridge": self.z @ self.bridge, "bridge_shift": shift @ self.bridge,
            "J": self.j["C"], "Jshift": j_shift @ self.maps[2].T,
        })
        return arms,dict(unordered=meta,unpaired=disjoint)


def retrieval(s):
    n = len(s)
    true = s.diagonal()
    ranks = 1+(s>true[:,None]).sum(1)
    ties = (s==true[:,None]).sum(1)-1
    worst = ranks+ties
    return dict(top1=int((worst==1).sum()),top5=int((worst<=5).sum()),n=n,
                median_rank=float(np.median(worst)),mrr=float((1/worst).mean()),
                true_score=float(true.mean()),shift_score=float(np.roll(s,1,axis=1).diagonal().mean()),
                tie_rows=int((ties>0).sum()),ranks=worst.tolist())


def similarity(f,x,y):
    return retrieval(f.unit(x) @ f.unit(y).T)


def diagnose(f,views,space,j,target):
    dest = target @ space.maps[j]
    src = space.common
    # Paired anchors retain identity. The historical scalar throws order away.
    a = f.unit(space.z) @ f.unit(views[0]).T
    b = f.unit(target) @ f.unit(views[j]).T
    sa,sb = (np.sort(u,axis=1)[:,-5:].mean(1) for u in (a,b))
    r = space.ab if j==1 else space.ac
    out = dict(J=similarity(f,src,dest),direct=similarity(f,space.z @ r,target),
               profile=similarity(f,a,b),scalar=retrieval(-abs(sa[:,None]-sb)),
               scalar_means=[float(sa.mean()),float(sb.mean())],
               effective_rank=[f.rank(src),f.rank(dest)])
    if j==2:
        out.update(bridge=similarity(f,space.z @ space.bridge,target),
                   chain=similarity(f,space.z @ space.ab @ space.bc,target))
    return out
