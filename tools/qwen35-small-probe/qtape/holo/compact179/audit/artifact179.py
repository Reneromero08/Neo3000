"""Check an exported file against every sealed forecast, and re-evaluate quality gates."""
from pathlib import Path
import sys
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import standalone
import verify179 as v


def test(name,raw):
    a = v.arrays('read')
    j = v.arrays('encode')['J']
    idx = v.names.index(name)
    teacher = np.load(v.root/'neo-infinity-jonly-178-fit.npz',allow_pickle=False)['kernel'].tobytes()
    delta = 0.
    for i,(x,z) in enumerate(zip(j,a['z'],strict=True)):
        d,p = standalone.predict(name,raw,x,z)
        # Bit identity is between implementations on the same numerical stack.
        if name=='exact':
            ref,prob = standalone.predict('teacher',teacher,x,z)
            assert d.tobytes()==ref.tobytes() and p.tobytes()==prob.tobytes()
            for field in ('directions','prob'):
                assert a[field][i,idx].tobytes()==a[field][i,0].tobytes()
        delta = max(delta,float(abs(d-a['directions'][i,idx]).max()))
        assert delta<1e-10 and p.tobytes()==a['prob'][i,idx].tobytes()
    for bad in (raw[1:],raw[:-1]+bytes([raw[-1]^1])):
        try:
            standalone.predict(name,bad,x,z)
        except ValueError:
            continue
        raise AssertionError('accepted a corrupt reader')
    print(name,'128 packets, two mutations rejected, max cross-machine difference',delta)


def check_gates():
    stats = v.read('results')
    a = v.arrays('read')
    picks = np.random.default_rng(179).integers(64,size=(30000,64))
    weights = np.array([np.bincount(batch,minlength=64) for batch in picks])/64
    v.key = v.read('opening')
    for k in ['half','refined']:
        passed = True
        for name,n,part in [('two',2,slice(64)),('three',3,slice(64,None))]:
            y,_ = v.signs(v.answer(n))
            def per_scene(index):
                p = a['prob'][part,index]
                h,_ = v.signs(a['directions'][part,index])
                return np.stack([np.square(p-y).mean((1,2)),(h!=y).mean((1,2))],1)
            gaps = per_scene(v.names.index(k))-per_scene(0)
            lower,upper = np.percentile(weights@gaps,[2.5,97.5],axis=0)
            passed &= bool((upper<=0).all())
            for i,m in enumerate(['loss_change','error_change']):
                r = stats[name][k][m]
                np.testing.assert_allclose([*r['ci'],r['upper'],r['mean']],
                        [lower[i],upper[i],upper[i],gaps[:,i].mean()],atol=1e-14,rtol=0)
        assert passed==stats['quality_pass'][k]
        print(k,'verified quality gate',passed)


if __name__=='__main__':
    test('exact',Path(sys.argv[1]).read_bytes())
    test('refined',Path(sys.argv[2]).read_bytes())
    check_gates()
