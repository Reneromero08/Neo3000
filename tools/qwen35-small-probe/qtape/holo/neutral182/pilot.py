"""Public transport smoke test. No fit or blind input."""
import numpy as np
import station_launch as l


def modules():
    return [l.HERE/'station.py',l.HERE/'experiment.py',l.H/'decision/engine.py',
            l.H/'decision/loans.py',l.HERE/'native.py']


def smoke():
    g=np.random.default_rng(182312)
    body=dict(private=g.normal(0,.2,(1,2,8,16)),j=g.normal(0,.15,(1,8,32)),
              decoder=g.normal(0,.2,(33,16)),pads=np.frombuffer(g.bytes(8192),'u1'))
    for k,n in [('D',768),('B',384)]:
        body[k+'layer']=np.array(1)
        body[k+'w']=g.normal(0,.008,(2*n+1,16))
    return body


if __name__=='__main__':
    prior=l.ROOT/'lab/neo-infinity-qual-181-design.json'
    import json
    l.run('pilot',l.packet(**smoke()),modules(),[json.loads(prior.read_bytes())['packet']])
