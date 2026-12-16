"""Independent open-data replay. Closed form impulses, raw baselines and votes."""
import math
import numpy as np
from seal import need


def influence(keys,cue,position,clocks):
    """Each innovation travels through the later right-hand rank-one contractions."""
    row=[]
    for i,k in enumerate(keys):
        b=k.copy()
        for later in keys[i+1:]:
            b=b-.5*np.dot(later,b)*later
        row.append(.5*np.dot(b,cue)*clocks**(len(keys)+1+position-i))
    return np.column_stack(row)


def independent(x,t,banks):
    reads=banks["reads"]
    taps=reads["taps"]
    w=banks["writes"]
    base=banks["control"]["base"]
    need(np.all(reads["gates"][1]==.5),"neutral gain")
    slow=np.exp(reads["gates"][0].astype(float))
    need(np.argmax(slow)==8 and np.all((slow>0)&(slow<=1)),"decays")
    need(np.array_equal(x[:,:2],w["keys"]) and np.array_equal(t[:,5],w["first"]),"input addresses")
    need(np.array_equal(taps[:,:,0,:,:,32:],taps[:,:,1,:,:,32:]),"content leak")
    errors=np.zeros(6)
    rank=np.zeros((4,4),int)
    for i,row in enumerate(x):
        a,b=row[:2]
        for c in range(4):
            second=.75*a+math.sqrt(7)/4*b if c%2 else b
            ks=[a,second,a] if c>=2 else [a,second]
            for flip in range(2):
                order=[2,1-flip,flip] if c>=2 else [flip,1-flip]
                real=row[2:5][order]
                codes=w["values"][i,order]
                for slot in range(2):
                    item=(i,c,flip,slot)
                    request=int(t[i,5])^slot
                    q=ks[request]
                    # Signed comparator has no decay on HOLD or READ.
                    signed=sum(.5*.8**(len(ks)-1-j)*(v@q)*v0
                               for j,(v,v0) in enumerate(zip(directions(ks),real,strict=True)))
                    tag=influence(ks,q,slot,slow)/math.sqrt(128)
                    measured=taps[item].astype(float)
                    y=measured[:,:32]
                    tag0=measured[:,32:32+len(ks)]
                    need(not measured[:,32+len(ks):].any(),"padding")
                    # Transposed least squares by LAPACK instead of the forward pseudoinverse.
                    index=2 if request==0 and c>=2 else request
                    u,_,r,_=np.linalg.lstsq(tag0.T,np.eye(len(ks))[index],rcond=1.e-5)
                    rank[c,r]+=1
                    r0=banks["routed"]["routed"][item]
                    raw=base[i,c,flip,:,slot]
                    delta=[abs(tag-tag0).max(),abs(y-tag@codes).max(),
                           abs(raw[0]-signed).max(),abs(raw[1]-row[2+(request^flip)]).max(),
                           abs(u@y-r0[1]).max(),abs(y.sum(0)/tag0.sum()-r0[0]).max()]
                    errors=np.maximum(errors,delta)
    need(np.all(errors<np.array([2e-5,2e-5,2e-13,2e-13,2e-7,1e-12])),"analytic checks")
    names=("tags","payload","signed","dual","inverse","direct")
    return dict(maximum=dict(zip(names,errors.tolist())),ranks=rank.tolist(),
                decays=slow.tolist(),physical_reads=int(rank.sum()))


def directions(keys):
    # Column-form recurrence unrolled in time, using matrix products.
    for j,k in enumerate(keys):
        v=k
        for z in keys[j+1:]:
            v=(np.eye(16)-.5*np.outer(z,z))@v
        yield v


def votes(predictions,reference,tags,candidate,dead=1.e-10):
    """Index labels from the original source order and use scalar compensated summation."""
    checks=0
    for i,(frame,img,other,stale,flip,first) in enumerate(tags):
        for arm in range(2):
            for read in range(2):
                want=flip^first^arm^read
                truth=reference[i,want]
                foil=reference[i,1-want]
                v=predictions[i,arm,read]
                margin=math.fsum(float(z)*(float(x)-float(y)) for z,x,y in zip(v,truth,foil,strict=True))
                decision=1 if margin>dead else (0 if margin< -dead else .5)
                need(decision==candidate[i,arm,read],"scalar vote")
                checks+=1
    return checks
