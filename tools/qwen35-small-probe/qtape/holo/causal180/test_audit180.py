"""Independent softmax checks on artificial weights plus protocol sensitivity tests."""
import sys
import unittest
from unittest import mock

import numpy as np
from scipy.special import ndtr, softmax

import score180
import controls180
import trial

sys.path.insert(0,str(trial.H/'receiver'))
import continuation as core
import test_continuation as fixture


def witness(w,query,packets,mode):
    """Replay one arm from actual donor states, never using production KV/odds."""
    bias = w['encoder.relative_attention_bias.weight'].astype(float)
    y = query.copy()
    def select(a,swap):
        if swap:
            return a[np.arange(len(a))^4]
        if mode=='scramble':
            return a[np.arange(len(a))^3]
        return a
    def scores(y,k):
        logits = np.einsum('nhd,nbhd->nhb',y,k)/8.
        logits += np.stack([bias[1],bias[0]],axis=1)
        return softmax(logits,axis=2)[:,:,0]
    for i,packet in enumerate(packets,4):
        base = 'encoder.layer.%s.'%i
        def project(x,op):
            return core.dense(x,w,base+'attention.attn.'+op).reshape(-1,12,64)
        key = project(select(packet[:,0],mode in ('replace_K','replace_both')),'k')
        value = project(select(packet[:,0],mode in ('replace_V','replace_both')),'v')
        keys = np.stack([key,project(y,'k')],axis=1)
        weight = scores(project(y,'q'),keys)
        if mode=='cut':
            weight.fill(0)
        if mode=='static':
            clean = packet[:,1]
            p = scores(project(clean,'q'),np.stack([key,project(clean,'k')],axis=1))
            weight = np.repeat(p.reshape(-1,4,12).mean(1),4,axis=0)
            value = np.repeat(value.reshape(-1,4,768).mean(1),4,axis=0).reshape(-1,12,64)
        own = project(y,'v')
        blend = own+(value-own)*weight[...,None]
        update = core.dense(blend.reshape(-1,768),w,base+'attention.attn.o')
        mid = core.norm(y+update,w,base+'attention.LayerNorm')
        z = core.dense(mid,w,base+'intermediate.dense')
        y = core.norm(mid+core.dense(z*ndtr(z),w,base+'output.dense'),w,base+'output.LayerNorm')
    return y


class TestAudit(unittest.TestCase):
    def test_edges(self):
        w,_ = fixture.example()
        rng = np.random.default_rng(114)
        n = 8
        query = np.tile(rng.normal(size=(4,768)),(2,1))
        x = np.stack([np.repeat(rng.normal(size=(2,768)),4,axis=0),query],axis=1)
        packets,cache = [],[]
        for level in range(4,12):
            packets.append(x)
            p = 'encoder.layer.'+str(level)+'.attention.attn.'
            q,k,v = [core.dense(x,w,p+part).reshape(n,2,12,64) for part in 'qkv']
            b = w['encoder.relative_attention_bias.weight'].astype(float)
            odds = (q[:,1]*(k[:,0]-k[:,1])).sum(-1)/8+b[1]-b[0]
            cache.append((k[:,0],v[:,0],1/(1+np.exp(-odds))))
            x = core.block(w,x,level)
        out = trial.e.replay(core,w,query,cache)
        for mode,data in zip(trial.e.ARMS[1:],out,strict=True):
            np.testing.assert_allclose(data,witness(w,query,packets,mode),atol=1e-11,rtol=0)
        np.testing.assert_allclose(out[-1],x[:,1],atol=1e-11,rtol=0)
        np.testing.assert_allclose(out[2],x[np.arange(n)^4,1],atol=1e-11,rtol=0)
        self.assertGreater(abs(out[0]-out[1]).max(),.001)

    def test_one_channel(self):
        rng = np.random.default_rng(778)
        x = rng.normal(size=(256,2,16))
        a = rng.normal(size=(256,2,16))
        np.testing.assert_allclose(controls180.single_channel(x,a),
                                   score180.arithmetic(x,a),atol=1e-12,rtol=0)

    def test_forged_rows(self):
        rng = np.random.default_rng(150)
        x = rng.normal(size=(128,2,16))
        q = rng.normal(size=(128,2,16))
        raw = rng.normal(size=(32,8,4,2,4))
        with self.assertRaisesRegex(ValueError,'numerical identity'):
            score180.score(raw,x,q,x)

    def test_transport_integrity(self):
        sys.path.insert(0,str(trial.H/'certified'))
        import checkwire
        self.assertTrue(callable(checkwire.boot))
        # Use an opened historical batch to test hash sensitivity without
        # transmitting or scoring a single new observation.
        import json
        def historical(name):
            return trial.ROOT / 'lab' / ('neo-infinity-compact-179-'+name)
        old = json.loads(historical('read.json').read_bytes())
        owner_seed = json.loads(historical('opening.json').read_bytes())['pads']
        pad = np.random.default_rng(int(owner_seed,16)).bytes(17*8192)[8192:16384]
        with np.load(historical('encode.npz'),allow_pickle=False) as data:
            j = data['J'][:8]
        def replay():
            obs = []
            jobs = [trial.wire.lease(chunk,obs.append) for row in j
                    for chunk in trial.wire.split(row)]
            checkwire.boot(old['events'][0],pad,17901,16,0,jobs,None)
        replay()
        old['events'][0]['history'][0]['rx'] = '0'*64
        with self.assertRaises(ValueError):
            replay()

    def test_repeat_request(self):
        with mock.patch.object(trial,'path') as p, mock.patch.object(trial.submit,'run') as submit:
            p.return_value.exists.return_value = True
            with self.assertRaisesRegex(ValueError,'spent'):
                trial.run('encode')
            submit.assert_not_called()


if __name__=='__main__':
    unittest.main()
