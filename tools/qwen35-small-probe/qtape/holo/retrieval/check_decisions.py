"""Post-opening audit. Compare individual readout decisions, including the immediate controls."""
import sys
from pathlib import Path
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parent))
import review
import score
import exact


def main(dataset):
    x,t=review.truth(bytes.fromhex(review.read(review.path("opening.json"))["key"]),
                     Path(dataset).read_bytes())
    n,pred,order,_=review.evidence()
    pairs=x[:,:14].reshape(256,2,7,16)
    values=pairs[:,:,[1,3]]
    directions=values-values[:,:,::-1]
    bank={}
    for k,v in pred.items():
        anchors,writes,z=score.arrange(t,v,order)
        expected=np.empty((256,18))
        expected[:,:2]=score.decision((anchors*directions[:,0]).sum(-1))
        expected[:,2:6]=score.decision((writes*directions).sum(-1)).reshape(256,4)
        for arm in range(2):
            observed=score.pair_scores(z[:,:,:,arm],values)["match"]
            for i,row in enumerate(t):
                for h in range(2):
                    expected[i,6+6*h+2*row[5:]+arm]=observed[i,h]
        for em,record in enumerate(order):
            i,slot=divmod(int(record),18)
            if slot<2:
                a,b=x[i,1],x[i,3]
                select=slot
            elif slot<6:
                h,select=divmod(slot-2,2)
                a,b=x[i,1+h*7],x[i,3+h*7]
            else:
                h,offset=divmod(slot-6,6)
                select=int(offset//2!=t[i,5])
                a,b=x[i,1+h*7],x[i,3+h*7]
            if select:
                a,b=b,a
            score.need(exact.outcome(v[em],a,b)==expected[i,slot],"scalar decision")
        bank[k]=expected
    print("exact decisions",sum(v.size for v in bank.values()))
    print("integer vs dense changes",{k:int((bank["j_"+k]!=bank["dense_"+k]).sum())
                                     for k in ("linear","residual")})


if __name__=="__main__":
    main(sys.argv[1])
