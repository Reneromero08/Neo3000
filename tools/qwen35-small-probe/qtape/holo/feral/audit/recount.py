"""Supplemental post-freeze check. No imports from the predictor or primary scorer."""
from pathlib import Path
from hashlib import sha256
import itertools
import json
import numpy as np

base = Path(__file__).resolve().parents[6]/'lab'
def file(k):
    return base/('neo-infinity-feral-177-'+k)

def read(k):
    return json.loads(file(k+'.json').read_bytes())

def verify():
    stats = read('results')
    for name,sha in stats['files'].items():
        assert sha256(file(name).read_bytes()).hexdigest()==sha
    cfg = read('design')
    key = read('opening')
    assert {k:sha256(bytes.fromhex(v)).hexdigest() for k,v in key.items()}==cfg['commitments']
    a = dict(np.load(file('first.npz'),allow_pickle=False))
    b = dict(np.load(file('paid.npz'),allow_pickle=False))
    # Check that the chosen Q19 neighbors were indeed the closest signed directions.
    bank = cfg['calibration']
    def u(x):
        return x/np.linalg.norm(x,axis=-1,keepdims=True)
    A = u(np.array(bank['keys']))
    dist = np.linalg.norm(u(a['message'])[:,:,None]-A,axis=-1)
    ids = np.argsort(dist,axis=-1,kind='stable')[...,:3]
    assert np.array_equal(ids,a['index'])
    vals = np.asarray(bank['values'])[ids]
    mean = u(vals.sum(-2).astype(float))
    z = a['z']
    signed = u(u(z)+mean)
    assert np.allclose(signed,u(a['directions'][:,0]),rtol=0,atol=2e-12)
    keep = (1-np.take_along_axis(dist,ids,-1)[...,-1]**2/2>=bank['cut'])
    keep &= np.linalg.norm(u(vals).mean(-2),axis=-1)>=bank['coherence']
    assert np.array_equal(a['gate'],keep)
    h = u(a['message'])
    v = np.where(keep[...,None],signed,u(z))
    acc = v.copy()
    for i in range(8):
        total = sum(2.**-k for k in range(min(3,i)))
        for lag in range(1,min(3,i)+1):
            dp = (h[:,i]*h[:,i-lag]).sum(-1)
            coeff = np.clip((dp-bank['cut'])/(1-bank['cut']),0,1)
            acc[:,i] += (coeff*2.**(-lag)/total)[:,None]*v[:,i-lag]
    assert np.allclose(u(acc),u(a['directions'][:,1]),rtol=0,atol=2e-12)
    assert len({ev['owner'] for phase in ('first','paid') for ev in read(phase)['events']})==32
    for phase in ('first','paid'):
        for ev in read(phase)['events']:
            msg = ev['receipt']
            assert msg['sha_tape_before']==msg['sha_tape_after'] and msg['loans']==8
            assert msg['tape_restored_exact'] and msg['error']==0
            assert all(ev['owner'] not in l['states'] and len(l['states'])==(5 if phase=='first' else 1)
                       for l in ev['history'])
    # Integrate actual squared forecast error over every hidden state and
    # potential pair of erasures, bypassing the variance decomposition.
    worlds = np.array([[0,0],[1,1],[0,1],[1,0]])
    for k in ('j','signed','full','raw','best'):
        mask = a['masks'][...,int(k=='best')]
        p = a['raw' if k=='best' else k]
        expected = np.zeros((128,8))
        for w,A,B in itertools.product(range(4),range(2),range(2)):
            m = mask & (A+2*B)
            same = (worlds==worlds[w])
            select = (((m[...,None]&1)==0)|same[:,0])&(((m[...,None]&2)==0)|same[:,1])
            prob = (3.**(A+B))/64
            forecast = np.average(p,axis=2,weights=np.broadcast_to(select[...,None],p.shape))
            expected += prob*((forecast-a['raw'][:,:,w])**2).mean(-1)
        for block,sel in [('iid',slice(64)),('trajectory',slice(64,None))]:
            err = abs(stats[block]['expected'][k]-expected[sel].mean())
            assert err<1.e-12, (k,err)
    # Replay actual paid choices from opened keys without using reader code.
    world = np.random.default_rng(int(key['world'],16)).integers(4,size=(128,8))
    paid = np.random.default_rng(int(key['noise'],16)).integers(4,size=(128,8,2))!=0
    gold = a['raw'][*np.indices(world.shape),world]
    for k in stats['iid']['arms']:
        mask = a['masks'][...,int(k=='best')]
        p = a['raw' if k=='best' else k]
        observed = paid & ((mask[...,None] & [1,2])!=0)
        keep = ((worlds==worlds[world][...,None,:])|~observed[...,None,:]).all(-1)
        q = (p*keep[...,None]).sum(2)/keep.sum(2)[...,None]
        assert np.max(abs(q-b[k]))<1.e-12
        for block,sel in [('iid',slice(64)),('trajectory',slice(64,None))]:
            assert abs(stats[block]['arms'][k]['brier']-((q[sel]-gold[sel])**2).mean())<1.e-12
    print('Verified signed retrieval, gates, frame, owners, integrated risks and paid predictions.')

if __name__=='__main__':
    verify()
