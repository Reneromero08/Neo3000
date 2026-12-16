"""One public V16 sender boot through the same camera and projection callback."""
import sys
import numpy as np


def run(station,s,rig,pre,study,req,role,experiment,alg,transport):
    api=s.api
    api.need(role=='dry','role')
    sys.modules['engine']=api.load('g-n182',alg)
    loans=api.load('g-n182',transport)
    module=api.load('g-n182',experiment)
    base=api.load('g-decide',pre.BASE)
    api.need(s.load('commission',base.COMMISSION)['attached']==rig.attach(s),'attach')
    results=[]
    info={}
    def run_one(n,group,per,batch):
        def jobs():
            for i in range(group):
                yield from batch(i,results.append)
        event,taps=rig.launch(s,182302,bytes([71])*8192,group,jobs())
        api.need(len(taps)==24 and not any(t[2].any() for t in taps),'status')
        info['events']=[event]
        info['seals']=[module.hash_row(r) for r in results]
    module.sweep(station,s,rig,study,loans,req,run_one,info)
    return {k:np.stack([r[k] for r in results]) for k in results[0]},info


if __name__=='__main__':
    import station_launch as l
    import geometry182 as g
    params,_,r=g.fit()
    l.check(l.encode(r)==l.file('fit.json').read_bytes(),'fit')
    body=l.packet(x=g.calibration.frames()[:512],**params)
    import pilot
    files=pilot.modules()
    l.run('dry',body,[files[0],l.HERE/'rehearsal.py',*files[1:4]])
