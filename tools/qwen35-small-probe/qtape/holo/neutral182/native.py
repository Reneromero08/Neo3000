"""Read only the receiving slot, with and without the incoming attention edge."""
import numpy as np


def features(cam,x,u,depth):
    pair=np.stack([cam.sensor(x),cam.sensor(u)],axis=1)
    live=cam.net.embed(cam.w,pair)
    cut=live.copy()
    for i in range(depth):
        live=cam.net.blocks(cam.w,live,i,i+1)
        cut=cam.net.blocks(cam.w,cut,i,i+1,cut_edge=True)
        yield np.stack([live[:,1],cut[:,1]],axis=1)


def run(station,s,rig,pre,study,req,role):
    s.api.need(role=='pairs' and set(req)=={'x','u'} and
               req['x'].shape==req['u'].shape==(2048,16),'pairs')
    outputs={}
    models={}
    for k,cam in zip('DB',station.cameras(s,study),strict=True):
        models[k]=cam.sha
        rows=[]
        for i in range(0,2048,32):
            s.rig.room()
            v=list(features(cam,req['x'][i:i+32],req['u'][i:i+32],2))
            s.api.need(all(np.array_equal(t[::2,1],t[1::2,1]) for t in v),'cut leak')
            rows.append(np.stack(v,axis=1))
            if i%256==224:
                print(k,i+32,flush=True)
        outputs[k]=np.vstack(rows)
    return outputs,dict(models=models)
