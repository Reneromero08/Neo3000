"""Supplementary post-opening controls. These cannot change a registered gate."""
import numpy as np
from scipy.stats import beta
import score180 as s
from trial import e, wire, arrays, load, late, cues, check, sha, ROOT


def channel(margins, truth):
    stats = []
    for i in range(2):
        signal = margins[:,:,i]
        y = truth[:,:,i]
        dif = (signal[:,0]-signal[:,1])/2
        mean = signal.mean(1)
        power = (dif**2).sum()
        k = int(np.sum(s.signs(dif*2)==np.sign(y[:,0]-y[:,1])))
        sign = int(np.sum(s.signs(signal)==np.sign(y)))
        # Simultaneous one-sided 95% upper bounds across two live rank endpoints.
        high = float(beta.ppf(.975,k+1,len(y)-k)) if k<len(y) else 1.
        by_tape = (s.signs(dif*2)==np.sign(y[:,0]-y[:,1])).reshape(4,-1).sum(1)
        stats.append(dict(rank=k,sign=sign,upper=high,per_tape=by_tape.tolist(),
                          difference_fraction=float(power/(power+(mean**2).sum()))))
    return stats


def single_channel(z,axes):
    # One polynomial applied to a single dot product. No two neural paths.
    # Let d=(a*u+b*v).z/sqrt(2). Then sqrt(2)*d+d^2 has
    # Walsh coefficients u.z and (u.z)(v.z) for a and ab.
    q = (e.SIGNS@axes)/np.sqrt(2.)
    d = z@q.swapaxes(-1,-2)
    return s.contrast(np.sqrt(2.)*d+d*d)


def crossed(raw):
    # The two crossed arms exchange the same two hybrid cells. They are
    # not independent. The signed main contrasts sum to the intact difference.
    states = raw.transpose(1,0,2,3,4).reshape(8,128,2,4)
    check(np.array_equal(states[1],states[2,:,::-1]),'complementary hybrids')
    p = s.contrast(states)
    d = p[:,:,0]-p[:,:,1]
    key = (d[0]-d[1])/2
    val = (d[0]+d[1])/2
    return dict(rank_changes=[(s.signs(d[i])!=s.signs(d[0])).sum(0).tolist() for i in (1,2)],
                sign_changes=[(s.signs(p[i])!=s.signs(p[0])).sum((0,1)).tolist() for i in (1,2)],
                key_over_value_norm=(np.linalg.norm(key,axis=0)/np.linalg.norm(val,axis=0)).tolist(),
                value_larger=(abs(val)>abs(key)).sum(0).tolist(),
                min_hybrid_gap=np.min(abs(d[1]),axis=0).tolist())


def evaluate():
    r = load('results.json')
    a = arrays('read')
    axes = late()[0].reshape(-1,2,16)
    x = np.ldexp(cues().astype(float),-19).reshape(-1,2,16)
    z = a['z'].reshape(-1,2,16)
    y = s.arithmetic(x,axes)
    live = s.contrast(a['raw'][:,0].reshape(-1,2,4))
    poly = single_channel(z,axes)
    gap = float(abs(poly-s.arithmetic(z,axes)).max())
    check(gap<1.e-11 and np.array_equal(s.signs(poly),s.signs(s.arithmetic(z,axes))),'polynomial')
    out = {'crossed':crossed(a['raw']),'live':channel(live,y),'polynomial_z':channel(poly,y),'max_gap':gap}
    for i,op in enumerate(s.OPS):
        for key,model in [('live','live'),('polynomial_z','decoder')]:
            check(out[key][i]['rank']==r['accuracy'][model][op]['rank'],'independent count')
    # Fixed 178 kernel. No training or newly chosen hyperparameters.
    p = ROOT/'lab/neo-infinity-jonly-178-fit.npz'
    check(sha(p.read_bytes())=='735c6f8f30d4d3f58c35e0cbfcf01c02084e920c8d559a03e76c9841c89e1aa8','teacher')
    with np.load(p,allow_pickle=False) as data:
        bank = np.frombuffer(data['kernel'].tobytes(),'u1')
    j = arrays('encode')['J']
    pred = np.stack([wire.predict('teacher',bank,wire.unit(row),v)[0]
                     for row,v in zip(j,a['z'],strict=True)]).reshape(-1,2,16)
    out['external_kernel'] = channel(single_channel(pred,axes),y)
    return out


if __name__=='__main__':
    import json
    print(json.dumps(evaluate(),indent=2))
