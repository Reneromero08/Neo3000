"""Independent scalar decisions with dyadic products and exact accumulation."""
from fractions import Fraction
import numpy as np

TIE=Fraction.from_float(1e-10)


def outcome(y,x,w):
    # Convert each stored binary float to its exact rational. No pre-rounded delta.
    f=Fraction.from_float
    dot=sum(f(float(a))*(f(float(b))-f(float(c))) for a,b,c in zip(y,x,w,strict=True))
    return 1. if dot>TIE else 0. if dot< -TIE else .5


def verify(x,t,order,predictions,answer):
    """Visit serialized rows directly without reshape to the scorer's layout."""
    indices={int(dest):i for i,dest in enumerate(order)}
    counts={}
    for name,y in predictions.items():
        total=0
        keyed=np.zeros((128,2))
        neutral=np.zeros((128,2))
        direct=np.zeros((128,2))
        for i,(a,b,_,__,___,left,right,lure) in enumerate(t):
            for history in range(2):
                first=x[i,7*history+1]
                last=x[i,7*history+3]
                def at(j):
                    return y[indices[18*i+j]]
                direct[a,1]+=outcome(at(2+2*history),first,last)/8.
                direct[a,1]+=outcome(at(3+2*history),last,first)/8.
                total+=2
                if history==0:
                    direct[a,0]+=outcome(at(0),first,last)/4.
                    direct[a,0]+=outcome(at(1),last,first)/4.
                    total+=2
                for arm in (0,1):
                    for item,q in enumerate((left,right,lure)):
                        observed=at(6+6*history+2*q+arm)
                        yes,no=(first,last) if item==0 else (last,first)
                        value=outcome(observed,yes,no)
                        total+=1
                        if item==2:
                            neutral[a,arm]+=value/4
                        else:
                            keyed[a,arm]+=value/8
        for title,offset in (("polarity",0),("image",64)):
            p=answer["panels"][title]
            rows=slice(offset,offset+64)
            for arm in (0,1):
                stats=p["measures"][name+("_swap" if arm else "")]
                if (stats["frames"]!=keyed[rows,arm].tolist() or
                        stats["neutral_frames"]!=neutral[rows,arm].tolist()):
                    raise ValueError("exact exchange")
            if name=="j_residual" and [p["singleton"],p["write_time"]]!=direct[rows].mean(0).tolist():
                raise ValueError("exact controls")
        counts[name]=total
    return counts
