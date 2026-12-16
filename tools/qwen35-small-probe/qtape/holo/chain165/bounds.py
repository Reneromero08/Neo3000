"""A finite-state upper bound for a fixed enrolled scene. Descriptive control only."""
from pathlib import Path
import sys
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
import evaluate
from evaluate import d,p,ev,check


def group():
    # Pullbacks, indexed by the output pixel, acting on a row-major image.
    grid=np.arange(16).reshape(4,4)
    maps=np.stack([np.rot90(z,i).ravel() for z in (grid,np.fliplr(grid)) for i in range(4)])
    ids={tuple(v):i for i,v in enumerate(maps)}
    check(len(ids)==8,"group size")
    product=np.array([[ids[tuple(a[b])] for b in maps] for a in maps])
    check(np.all(np.sort(product,axis=0)==np.arange(8)[:,None]) and
          np.all(np.sort(product,axis=1)==np.arange(8)),"group action")
    for i,j,k in np.ndindex(8,8,8):
        check(product[product[i,j],k]==product[i,product[j,k]],"associativity")
    return maps,ids,product


def count(v):
    return len(np.unique(v.reshape(-1,16),axis=0))


def audit():
    # Observe the finite routes only after the blind seal, never in the live loop.
    opening=ev.read(d.file("opening.json"))
    ev.seal(opening["seal"])
    rec,banks=ev.verify()
    data,_=d.sample(bytes.fromhex(opening["key"]))
    check(ev.sha(data)==p.DRAW,"input")
    rows=p.split(data)
    where,x,_=evaluate.trace_audit(rec,banks,rows,None)
    maps,ids,product=group()
    seen=edges=correct=0
    # One transition function per static table. A route can occur many times.
    for i,(_,_,_,tables) in enumerate(rows):
        for world,v in enumerate(tables):
            actions=[ids[tuple(row)] for row in v[:,16:]]
            routes=where[i,world]
            edges_of={}
            for a,b in zip(routes[:2].ravel(),routes[1:].ravel(),strict=True):
                check(edges_of.setdefault(a,b)==b,"nonfunctional static routing")
                edges+=1
            seen+=len(edges_of)
            for lane,first in enumerate(routes[0]):
                slot=first
                g=0
                for step in range(3):
                    check(slot==routes[step,lane],"replay")
                    g=product[g,actions[slot]]
                    if step<2:
                        slot=edges_of[slot]
                observed=x[i,world,3,lane]
                check(np.array_equal(v[slot,:16][maps[g]],observed),"compiled endpoint")
                correct+=1
    return dict(loan_tables=192,group_elements=len(maps),products=64,associativity_checks=512,
                fixed_state_bound=32*len(maps),observed_edges=edges,per_table_unique_edges_summed=seen,
                matched_endpoints=correct,transition_table_bits=32*5,action_bits=32*2,
                blind_forwards=7168,enrollment_rows=1024,world_rows=int(np.prod(x.shape[:-1])),
                per_loan_distinct_inputs_summed=sum(count(loan) for scene in x for loan in scene),
                per_scene_distinct_inputs_summed=sum(count(scene) for scene in x),
                global_distinct_including_enrollment=len(banks["trace"]["x"]),
                usable_coverage="only edges visited in the logged study, given recorded first routes")


if __name__=="__main__":
    data=audit()
    f=d.file("bounds.json")
    if f.exists():
        check(data==ev.read(f),"changed bound")
    else:
        d.store(f,data)
    print(data)
