"""Float64 J -> object regression. No query interface, lookup table or model loader."""
import numpy as np

ALPHA = (0., 1e-5, .0001, .001, .01, .1, 1.)
EPOCHS = (4, 8, 16, 24, 32, 48, 64)
SEEDS = (8314, 8308, 24735, 5112)
BATCH = 256
WIDTH = 80


def need(ok, why):
    if not ok:
        raise ValueError(why)


def mm(a,b):
    return np.einsum("ij,jk->ik",a,b,optimize=False)


def design(x):
    return np.column_stack((x,np.ones(len(x))))


def risk(x,y):
    need(x.shape==y.shape and np.isfinite([x,y]).all(),"nonfinite or shape")
    residual = (x-y)**2
    return dict(mse=float(residual.mean()),signal_mse=float(residual[:,:8].mean()),
                cosine=float(np.mean((x*y).sum(1)/np.maximum(1e-30,
                       np.linalg.norm(x,axis=1)*np.linalg.norm(y,axis=1)))),
                axes=float(np.mean(np.sign(x[:,:8])==np.sign(y[:,:8]))))


def linear(z,t,alpha):
    mu,base = z.mean(0),t.mean(0)
    std = np.maximum(z.std(0),1e-10)
    a = (z-mu)/std
    cov = a.T@a/len(z)
    w = np.linalg.solve(cov+alpha*np.eye(len(mu)),a.T@(t-base)/len(z))/std[:,None]
    return np.vstack((w,base-mu@w))


def basis(z):
    mu = z.mean(0)
    vals,v = np.linalg.eigh((z-mu).T@(z-mu)/len(z))
    need(vals.min()>1e-12*vals.max() and vals.min()>0,"rank")
    root = (v/np.sqrt(vals))@v.T
    return np.vstack((root,-mu@root))


def features(z,radial):
    if not radial:
        return z
    r = np.sqrt(np.mean(z*z,axis=1,keepdims=True))
    return np.column_stack((z/np.maximum(.25,r),np.log(np.maximum(.25,r))))


def init(rng,d,k,width=WIDTH):
    return [rng.normal(0,1./np.sqrt(d),(d,width)),rng.normal(0,.24,width),
            rng.normal(0,1./np.sqrt(width),(width,width)),rng.normal(0,.24,width),
            rng.normal(0,.08/np.sqrt(width),(width,k)),np.zeros(k)]


def forward(x,weights):
    a,b,c,d,e,f = weights
    u = mm(x,a)+b
    # Smooth SiLU. Preserve both even and odd terms of the residual.
    s = 1./(1.+np.exp(-u))
    h = u*s
    v = mm(h,c)+d
    t = 1./(1.+np.exp(-v))
    return mm(v*t,e)+f,(u,s,h,v,t)


def gradients(x,y,weights):
    output,(u,s,h,v,t) = forward(x,weights)
    dy = (output-y)/len(x)
    dv = mm(dy,weights[4].T)*(t+v*t*(1.-t))
    du = mm(dv,weights[2].T)*(s+u*s*(1.-s))
    return [mm(x.T,du),du.sum(0),mm(h.T,dv),dv.sum(0),mm((v*t).T,dy),dy.sum(0)]


def path(x,y,seed,epochs,room):
    rng = np.random.default_rng(seed)
    weights = init(rng,x.shape[1],y.shape[1])
    m,v = [[np.zeros_like(a) for a in weights] for _ in range(2)]
    step = 0
    for epoch in range(1,max(epochs)+1):
        room()
        rate = .003*(.15+.85*np.cos(.5*np.pi*(epoch-1)/max(epochs))**2)
        order = rng.permutation(len(x))
        for i in range(0,len(x),BATCH):
            idx = order[i:i+BATCH]
            step += 1
            for j,g in enumerate(gradients(x[idx],y[idx],weights)):
                m[j] = .9*m[j]+.1*g
                v[j] = .999*v[j]+.001*g*g
                weights[j] -= rate*(m[j]/(1-.9**step))/(np.sqrt(v[j]/(1-.999**step))+1e-8)
        if epoch in epochs:
            yield epoch,[a.copy() for a in weights]


def fit(j,x,train,original,room,epochs=EPOCHS,seeds=SEEDS):
    need(0<train<len(x)==len(j) and j.dtype==x.dtype==np.dtype("<f8") and
         j.shape[1]==32 and x.shape[1]==16 and np.isfinite(j).all() and np.isfinite(x).all(),"fit")
    z,t = j[:train],x[:train]
    val,truth = design(j[train:]),x[train:]
    candidates = [linear(z,t,a) for a in ALPHA]
    rl = [risk(truth,mm(val,c)) for c in candidates]
    best = min(range(len(rl)),key=lambda i:rl[i]["mse"])
    params = dict(original=original,linear=candidates[best],whiten=basis(z))
    w = mm(design(j),params["whiten"])
    linear_values = mm(design(j),params["linear"])
    residual = t-linear_values[:train]
    params["scale"] = np.maximum(.02,residual.std(0))
    report = dict(original=risk(truth,mm(val,original)),grid=rl,alpha=ALPHA[best],
                  linear=rl[best],path=[],members=[])
    cache = {k:[] for k in epochs}
    for i,seed in enumerate(seeds):
        q = features(w,i%2)
        for epoch,weights in path(q[:train],residual/params["scale"],seed,epochs,room):
            pred = forward(q[train:],weights)[0]*params["scale"]
            cache[epoch].append((pred,weights))
        print("member",i,"complete",flush=True)
    for epoch in epochs:
        delta = np.mean([v[0] for v in cache[epoch]],axis=0)
        report["path"].append(dict(epoch=epoch,**risk(truth,linear_values[train:]+delta)))
    chosen = min(report["path"],key=lambda row:row["mse"])["epoch"]
    report["epoch"] = chosen
    for i,(delta,weights) in enumerate(cache[chosen]):
        report["members"].append(risk(truth,linear_values[train:]+delta))
        for k,a in enumerate(weights):
            params[f"m{i}_{k}"] = a
    report["candidate"] = risk(truth,predict(j[train:],params,len(seeds))["residual"])
    return params,report


def predict(j,p,members=len(SEEDS)):
    need(j.ndim==2 and j.shape[1]==32 and j.dtype==np.dtype("<f8") and
         len(j)>0 and np.isfinite(j).all(),"message")
    rows = design(j)
    out = {k:mm(rows,p[k]) for k in ("original","linear")}
    z = mm(rows,p["whiten"])
    corrections = []
    for i in range(members):
        weights = [p[f"m{i}_{k}"] for k in range(6)]
        corrections.append(forward(features(z,i%2),weights)[0]*p["scale"])
    out["residual"] = out["linear"] + np.mean(corrections,axis=0)
    need(all(v.shape==(len(j),16) and np.isfinite(v).all() for v in out.values()),"reconstruction")
    return out
