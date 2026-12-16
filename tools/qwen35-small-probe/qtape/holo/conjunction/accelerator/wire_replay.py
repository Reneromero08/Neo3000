"""Additional offline OP166 C replay, after 174 was scored. No model or guest."""
import copy
import sys
import numpy as np

import panel as p
from panel import r,check,c,sha


def run(exe):
    raw,_=r.verify_draw()
    z=r.record('live')
    pads=c.data(r.path('owners.bin'))
    trace=r.bank('trace',z['trace'])
    taps=r.bank('taps',z['taps'])
    before,traffic=c.replay(raw,pads,z['events'],trace,taps)
    after,cost=c.replay(raw,pads,z['events'],trace,taps,exe)
    check(traffic==cost and all(np.array_equal(after[k],v) for k,v in before.items()),'serial')
    # Protect against accepting a bad step merely because the end digest agrees.
    cases=[]
    for name in ('owner','rx','reply','terminal'):
        events=copy.deepcopy(z['events'])
        copy_taps=taps.copy()
        if name=='owner':
            events[1]['owner']='0'*64
        elif name=='rx':
            events[3]['history'][2]['rx']='0'*64
        elif name=='reply':
            copy_taps[name]=taps[name].copy()
            copy_taps[name][28,0,0]^=1
        else:
            copy_taps[name]=taps[name].copy()
            copy_taps[name][19,2,3]+=1.
        try:
            c.replay(raw,pads,events,trace,copy_taps)
        except ValueError as err:
            cases.append([name,str(err)])
        else:
            raise ValueError('accepted corruption '+name)
    check(sha(c.data(r.path('results.json')))==p.SOURCE,'source')
    result=dict(id=r.NAME+'-host',source=p.SOURCE,implementation=sha(c.data(p.Path(__file__))),
                controller=sha(c.data(c.G/'check.c')),firmware=c.p.ELF,loans=64,owners=len(z['events']),
                serial=cost,words=before['reply'].size,refused=cases)
    if r.path('host.json').exists():
        check(result==r.record('host'),'host receipt')
    else:
        r.save('host',result)
    print(result)


if __name__=='__main__':
    run(*sys.argv[1:])
