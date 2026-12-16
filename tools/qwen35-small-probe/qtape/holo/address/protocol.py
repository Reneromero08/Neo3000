"""Address-only operations. No answer key or fit step."""
import numpy as np

N=192
# clean, key overlap, overwrite, both
CELLS=((0.,False),(.75,False),(0.,True),(.75,True))
RCOND=1e-5


def schedule(a,b,first,cell,swap):
    """Keys, stream offsets and probes. A physical address can be written twice."""
    rho,rewrite=CELLS[cell]
    near=rho*a+np.sqrt(1.-rho*rho)*b
    keys=np.stack((a,near))
    probes=keys[[first,1-first]]
    if rewrite:
        return keys[[0,1,0]],[2,1-swap,swap],probes
    return keys,[swap,1-swap],probes


def signed(keys,values,probes):
    """Original 16 x 16 signed baseline, plus an exact dual-key control."""
    state=np.zeros((16,16))
    repair=state.copy()
    for i,(k,v) in enumerate(zip(keys,values,strict=True)):
        state*=.8
        state+=.5*np.outer(v-state@k,k)
        # Constrain the first update along k. Later preserve the OTHER binding.
        other=keys[0] if i==1 else keys[1]
        direction=k if i==0 else k-other*(other@k)
        repair+=np.outer(v-repair@k,direction/(direction@k))
    return np.stack((probes@state.T,probes@repair.T))


def route(keys,q,tap):
    """Only this one read, the key log and the cue. No payload history."""
    if tap.shape!=(16,35) or not np.isfinite(tap).all():
        raise ValueError("port")
    y=tap[:,:32].astype(float)
    tags=tap[:,32:32+len(keys)].astype(float)
    # Aggregate by common positive gain, ignoring which key was requested.
    norm=tags.sum()
    if not norm>1e-8:
        raise ValueError("no read gain")
    direct=y.sum(0)/norm
    # Most recent matching address determines the desired coefficient, never its value.
    same=np.flatnonzero(np.linalg.norm(keys-q,axis=1)<1e-6)
    if not len(same):
        raise ValueError("unknown address")
    target=np.eye(len(keys))[same[-1]]
    weights=target@np.linalg.pinv(tags,rcond=RCOND)
    return np.stack((direct,weights@y)),np.array([
        np.linalg.norm(weights@tags-target),np.linalg.norm(weights),norm])
