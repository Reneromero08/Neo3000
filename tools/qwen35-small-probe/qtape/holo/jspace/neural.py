"""Continuous two-position interventions. Only position one is read out."""
import math
import numpy as np


def check(x, why):
    if not x:
        raise ValueError(why)


def embed(w,x):
    n,t,d = x.shape
    check(d==384 and t in (1,2) and np.isfinite(x).all(), "inputs")
    return ln(w,"embeddings.LayerNorm", x.astype("f")+w["embeddings.token_type_embeddings.weight"][0]
              + w["embeddings.position_embeddings.weight"][:t])


def dense(w,p,x):
    return ((x.reshape(-1,384) @ w[p+".weight"].T)+w[p+".bias"]).reshape(*x.shape[:-1],-1)


def ln(w,p,x):
    y = x-x.mean(axis=-1,keepdims=True)
    y /= np.sqrt((y*y).mean(axis=-1,keepdims=True)+1e-12)
    return y*w[p+".weight"]+w[p+".bias"]


def blocks(w,x,start=0,stop=6,cut_edge=False):
    n,t,d = x.shape
    check(0<=start<=stop<=6 and d==384,"cut")
    for i in range(start,stop):
        p = f"encoder.layer.{i}."
        q,k,v = (dense(w,p+"attention.self."+name,x).reshape(n,t,12,32).transpose(0,2,1,3)
                 for name in ("query","key","value"))
        logits = (q @ k.swapaxes(2,3))/np.float32(math.sqrt(32))
        if cut_edge:
            logits[:,:,1,0] = -np.inf
        a = np.exp(logits-logits.max(axis=-1,keepdims=True))
        mix = ((a/a.sum(axis=-1,keepdims=True)) @ v).transpose(0,2,1,3).reshape(n,t,d)
        x = ln(w,p+"attention.output.LayerNorm",x+dense(w,p+"attention.output.dense",mix))
        h = dense(w,p+"intermediate.dense",x)
        erf = np.fromiter(map(math.erf,(h/np.float32(math.sqrt(2))).flat),
                          dtype=np.float32,count=h.size)
        mid = .5*h*(1+erf.reshape(h.shape))
        ff = (mid.reshape(n*t,-1) @ w[p+"output.dense.weight"].T)+w[p+"output.dense.bias"]
        x = ln(w,p+"output.LayerNorm",x+ff.reshape(n,t,d))
    check(np.isfinite(x).all(),"hidden")
    return x


def reference(w,rows):
    """Separate FP64 scalar/head implementation, including distinct softmax for each query."""
    def norm(p,x):
        c = x-sum(x)/384
        return w[p+".bias"]+w[p+".weight"]*c/math.sqrt(sum(c*c)/384+1e-12)

    def linear(p,x):
        return np.asarray(w[p+".weight"],float).dot(x)+w[p+".bias"]

    states = [norm("embeddings.LayerNorm",z.astype(float)+w["embeddings.position_embeddings.weight"][i]
                   +w["embeddings.token_type_embeddings.weight"][0]) for i,z in enumerate(rows)]
    for i in range(6):
        p = f"encoder.layer.{i}."
        q,k,v = [np.stack([linear(p+"attention.self."+fn,x).reshape(12,32) for x in states])
                 for fn in ("query","key","value")]
        out = []
        for j,x in enumerate(states):
            prob0 = np.array([1/(1+math.exp(float(q[j,h] @ (k[1,h]-k[0,h]))/math.sqrt(32)))
                              for h in range(12)])[:,None]
            mix = (v[0]*prob0+v[1]*(1-prob0)).flatten()
            x = norm(p+"attention.output.LayerNorm",x+linear(p+"attention.output.dense",mix))
            h = linear(p+"intermediate.dense",x)
            act = np.array([z*.5*math.erfc(-z/math.sqrt(2)) for z in h])
            out.append(norm(p+"output.LayerNorm",x+linear(p+"output.dense",act)))
        states = out
    return np.stack(states)


def conformance(m,w):
    rows = np.random.default_rng(29348).normal(0,.04,(4,2,384)).astype("f")
    single = blocks(w,embed(w,rows[:,:1]))[:,0]
    delta = abs(single-m.encode(w,rows[:,0])).max()
    paired = blocks(w,embed(w,rows))
    gold = np.stack([reference(w,z) for z in rows])
    e = abs(paired-gold).max()
    check(max(delta,e)<3e-4,"reference")
    return dict(single_max=float(delta),two_position_fp64_max=float(e),rows=4)


class Camera:
    def __init__(self,cap,p,name):
        self.sensor = lambda x: cap.sensor(x,name)
        m = p.load("minilm")
        if name=="C":
            m.CHECKPOINT = cap.MULTI
        self.sha = m.CHECKPOINT
        self.w = m.weights(cap.pin("j-multi" if name=="C" else "mini-six",self.sha))
        self.m = m

    def solo(self,x,levels):
        state = embed(self.w,self.sensor(x)[:,None,:])
        prev = 0
        for cut in levels:
            state = blocks(self.w,state,prev,cut)
            yield state[:,0].astype(float)
            prev = cut

    def pair(self,x,q,cut=6,gain=1.5):
        question = self.sensor(gain*np.eye(16)[q])
        both = np.stack((self.sensor(x),question),axis=1)
        return blocks(self.w,embed(self.w,both),0,cut)

    def prototypes(self,gain=1.5):
        axes = np.arange(8)
        plus,minus = (self.pair(s*np.eye(16)[:8],axes,gain=gain)[:,1].astype(float) for s in [1,-1])
        delta = plus-minus
        norm = np.linalg.norm(delta,axis=1)
        check(norm.min()>1e-6,"prototype")
        return delta/norm[:,None],(plus+minus)/2


class Patch:
    """Full unmasked lower pass on [decoy, query]. Only object slot may change."""
    def __init__(self,cam,decoy,q,cut,center,proto):
        self.q,self.cam,self.cut = q.flatten(),cam,cut
        self.direction,self.mid = (x[self.q] for x in proto)
        self.pre = cam.pair(np.repeat(decoy,2,0),self.q,cut)
        self.null = self.finish(center)
        self.blocked = self.finish(center,True)

    def finish(self,state,blocked=False):
        x = self.pre.copy()
        x[:,0] = np.repeat(state,2,0) if state.ndim==2 else state
        check(np.array_equal(x[:,1],self.pre[:,1]),"changed query")
        return blocks(self.cam.w,x,self.cut,6,blocked)[:,1].astype(float)

    def margins(self,effects):
        return np.sum(effects*self.direction,axis=1).reshape(-1,2)

    def score(self,state):
        effect = self.finish(state)-self.null
        return self.margins(effect),self.margins(effect.reshape(-1,2,384)[:,::-1].reshape(-1,384))

    def controls(self,decoy,live):
        orig = self.pre.copy()
        orig[:,0] = self.pre[:,0]
        same = blocks(self.cam.w,orig,self.cut)[:,1]
        full = self.cam.pair(np.repeat(decoy,2,0),self.q)[:,1]
        check(np.array_equal(same,full),"self reinsert")
        masked = self.finish(live,True)
        check(np.array_equal(masked,self.blocked),"attention bypass")
        return dict(own_swap_equal=True,cut_edge_equal=True),self.margins(full-self.mid)
