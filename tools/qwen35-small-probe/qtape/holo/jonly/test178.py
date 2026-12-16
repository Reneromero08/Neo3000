"""Runs only on explicit numerical fixtures and opened bank data."""
import numpy as np
import score178 as score
from score178 import c,s,fit


def rejects(fn,*args):
    try:
        fn(*args)
    except ValueError:
        return
    raise AssertionError('accepted invalid input')


def exercise():
    rng = np.random.default_rng(3178)
    j = rng.normal(size=(8,32))
    j[0,:4] = [0.,-0.,np.nextafter(0.,1.),np.finfo(float).max]
    t = c.split(j)
    assert c.join(t).tobytes()==j.tobytes()
    for i in range(10):
        bad = t.copy()
        bad[i//5,i%5,0,0] ^= 1
        rejects(c.join,bad)
    for val in (-1,65536):
        bad = t.copy()
        bad[0,:2,0,0] = val
        rejects(c.join,bad)
    rejects(c.join,t[:,:4])
    rejects(c.join,t.astype(float))
    for val in [np.nan,np.inf,-np.inf]:
        rejects(c.split,np.full((8,32),val))
    # XOR alone cannot authenticate coordinated flips.
    corrupt = t.copy()
    corrupt[0,:2,1,0] ^= 1
    assert c.join(corrupt).tobytes()!=j.tobytes()
    seen = []
    for chunk in t:
        _,keys,_,first,table,callback = c.lease(chunk,seen.append)
        for row in table:
            assert np.array_equal(callback(first),keys[1:9])
            callback(row[1:9,:16])
            callback(np.zeros_like(first))
    assert c.join(seen).tobytes()==j.tobytes()
    j = rng.normal(size=(8,32))
    z = rng.normal(size=(8,16))
    models,choice = fit.fit()
    assert all(models[k].nbytes==95328 for k in c.ARMS)
    assert choice['feral']['blend']==.5
    d,p = c.read(j,z,models)
    # Raw test views and other lanes may not influence reconstructions.
    j2,z2 = j.copy(),z.copy()
    j2[3:] *= -1
    z2[3:] *= -1
    d2,p2 = c.read(j2,z2,models)
    assert np.array_equal(d[:,:3],d2[:,:3]) and np.array_equal(p[:,:3],p2[:,:3])
    for i,k in enumerate(c.ARMS):
        m = models[k].copy()
        m[:11904] *= -1.
        m.setflags(write=False)
        b,_ = c.read(j,z,{**models,k:m})
        assert not np.allclose(d[i],b[i])
        assert np.array_equal(np.delete(d,i,axis=0),np.delete(b,i,axis=0))
    a = models['ridge'][:-12].reshape(248,48)
    w = np.vstack((a[:,:32].T@a[:,32:],models['ridge'][-12]*a[:,32:].sum(0)))
    primal = np.column_stack([c.unit(j),np.ones(8)])@w
    assert np.allclose(primal,c.direction('ridge',c.unit(j),a,models['ridge'][-12]),atol=1.e-12,rtol=0)
    x = s.images(dict(two='12',three='23'))
    panel = score.panel(x[:64],np.stack([d]*64),np.stack([p]*64))
    assert len(panel['pairs'])==7 and panel['questions']==32768
    for k in (-1,0,1):
        out = score.compare(np.full((64,8),k),np.zeros((200,64),int))
        assert out['passes']==bool(k) and out['p']==(2.**-63 if k else 1.)
    print('PASS binary64 edge cases, parity cuts, two leases, arm mutation, lane isolation, primal and paired scores')


if __name__=='__main__':
    exercise()
