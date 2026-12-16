"""Offline replay from delivered bytes. Nothing here is imported by the guest or live workers."""
from hashlib import sha256
import struct
import numpy as np
import stream as schedule


def check(ok,reason):
    if not ok:
        raise ValueError(reason)


def digest(x):
    return sha256(x).hexdigest()


def initial(seed):
    a=[]
    for _ in range(4096):
        seed=(1664525*seed+1013904223)%2**32
        a.append(seed)
    return np.array(a,"<u4")


def config(seed,limit,n,fault=0):
    data=struct.pack("<5I",0x3833554e,1,n,limit,fault)
    return digest(struct.pack("<8s4I32s2I",b"HOLO140",1,163,0,len(data),
                              sha256(data).digest(),seed,0)+data)


def check_receipt(event,n,limit,seed,fault=0):
    report=event["receipt"]
    before=digest(initial(seed))
    check(event["seed"]==seed and event["limit"]==limit and
          report==dict(opcode=163,initrd_sha256=config(seed,limit,n,int(fault==7)),
                       sha_tape_before=before,sha_tape_after=before,
                       error=fault,tape_restored_exact=True,loans=0 if fault else n,
                       checks=0 if fault else n*sum(v<=limit for v in schedule.LEVELS)),"receipt")
    check(len(event["sequences"])==(0 if fault else n) and
          all(r["restored"]==before for r in event["sequences"]),"guest exit")


def signed_codes(keys):
    a=np.rint(keys*4).astype(np.int64)
    dual=np.where(abs(a)==1,a,0)
    check(np.all(a@dual.transpose(0,2,1)==np.eye(4)*4),"dual geometry")
    return a,dual


def timeline(seeds,limit):
    # Two copies, one per assignment. This replay can retain history, the kernel cannot.
    runs=[]
    for seed in seeds:
        for sw in (0,1):
            pairs=[]
            orders=[]
            last={}
            for end,(ops,which) in zip(schedule.LEVELS,schedule.indices(seed,sw,limit)):
                for key,index in ops:
                    pairs.append((key,index))
                    last[key]=index
                check(len(pairs)==end and last[0]==sw and last[1]==1-sw and
                      pairs[:2]==[(0,2),(0,sw)] and sum(k==0 for k,_ in pairs)==2 and
                      [v for k,v in pairs if k==1][-2:]==[2,1-sw] and
                      sorted(which)==[0,1],"last write")
                orders.append(which)
            runs.append((pairs,orders))
    return tuple(np.asarray(col,dtype=np.int64) for col in zip(*runs))


def floating_reference(keys,jobs,values,probes,stops):
    """Classical controls on raw and already decoded vectors."""
    # Compare physical signed memory, an exact dual 16x16 update and a four-slot table.
    g=len(keys)
    idx=np.arange(g)
    state=np.zeros((g,16,16))
    exact=np.zeros_like(state)
    table=np.zeros((g,4,16))
    out=[]
    code=keys.astype(float)
    dual=np.where(abs(code)==.25,code*4,0.)
    for i,(which,slot) in enumerate(jobs.transpose(1,2,0),1):
        k=code[idx,which]
        u=dual[idx,which]
        x=values[idx,slot]
        state*=.8
        state+=.5*(x-np.einsum("bij,bj->bi",state,k))[:,:,None]*k[:,None,:]
        exact+=(x-np.einsum("bij,bj->bi",exact,k))[:,:,None]*u[:,None,:]
        table[idx,which]=x
        if i in stops:
            pair=probes[:,len(out)]
            q=code[idx[:,None],pair]
            retrieved=table[idx[:,None],pair]
            answers=np.stack([q@state.transpose(0,2,1),q@exact.transpose(0,2,1),retrieved],axis=1)
            check(np.max(abs(answers[:,1]-retrieved))<2.e-12,"dual")
            out.append(answers)
    return np.stack(out,axis=1)


def tape_mark(base,ordinary,feedback):
    words=base.copy()
    words[:512]^=ordinary.astype("<i4").view("<u4").ravel()
    words[512:1024]^=feedback.astype("<i4").view("<u4").ravel()
    return digest(words)


def replay(keys,seeds,j,records,banks,limit):
    """Unassisted fixed point by explicit rounding. Corrected state by a different closed form."""
    jobs,probes=timeline(seeds,limit)
    n=len(jobs)
    width=len(probes[0])
    idx=np.arange(n)
    ks,us=signed_codes(np.repeat(keys,2,axis=0))
    x=np.rint(np.repeat(j,2,axis=0)*2**24).astype(np.int64)
    check(np.max(abs(x))<2**25,"Q24")
    # Reconstruct all hashes, including SHA of the wire and every tape preimage.
    inputs=[sha256() for _ in range(n)]
    outputs={seed:[sha256() for _ in range(n)] for seed in records}
    bases={seed:initial(seed) for seed in records}
    live={seed:[seq for obj in events for seq in obj["sequences"]] for seed,events in records.items()}
    for seed,events in records.items():
        check(len(live[seed])==n,"sequence count")
        for event in events:
            check_receipt(event,min(16,n),limit,seed)
    ordinary=np.zeros((n,32,16),np.int64)
    slots=np.zeros((n,4,32),np.int64)
    wire=np.zeros((n,8),dtype=[("key","i1",16),("value","<i4",32)])
    check(wire.itemsize==144,"record")
    checkpoint=0
    peak=0
    for i,(key,source) in enumerate(jobs.transpose(1,2,0)):
        k=ks[idx,key]
        target=x[idx,source]
        wire[:,i%8]["key"]=k
        wire[:,i%8]["value"]=target
        # S is Q26. Round halves away from zero using integer magnitudes.
        p=np.einsum("bij,bj->bi",ordinary,k)
        delta=(16*target-p)[:,:,None]*k[:,None,:]
        ordinary+=np.sign(delta)*((abs(delta)+16)//32)
        slots[idx,key]=target
        if (i+1)%8:
            continue
        for h,block in zip(inputs,wire,strict=True):
            buf=block.tobytes()
            h.update(buf+sha256(buf).digest())
        if i+1!=schedule.LEVELS[checkpoint]:
            continue
        # Corrected matrix must equal the sum of current codeword outer products.
        corrected=slots.transpose(0,2,1)@ks
        ask=probes[:,checkpoint]
        queries=ks[idx[:,None],ask]
        dual=us[idx[:,None],ask]
        signs=np.where(dual[:,0]*dual[:,1]==-1,-1,1)
        rotated=corrected*signs[:,None]
        pred=np.stack([q@state.transpose(0,2,1) for q,state in (
            (queries,ordinary),(dual,ordinary),(queries,corrected),(dual,corrected),(dual,rotated))],1)
        peak=max(peak,int(abs(pred).max()))
        check(peak<2**31 and np.array_equal(pred[:,3],4*slots[idx[:,None],ask]) and
              np.array_equal(pred[:,4],pred[:,3,::-1]),"extraction")
        for seq in idx:
            inputs[seq].update(queries[seq].astype("i1").tobytes())
        for seed,base in bases.items():
            ref=banks[seed].reshape(n,width,5,2,32)[:,checkpoint]
            check(np.array_equal(ref,pred),"all guest words")
            for seq in idx:
                before=tape_mark(base,ordinary[seq],corrected[seq])
                moved=tape_mark(base,ordinary[seq],rotated[seq])
                row=live[seed][seq]
                check(before!=moved and before!=row["restored"] and len(row["states"])==width and
                      row["states"][checkpoint]==[before,moved],"tape digest")
                outputs[seed][seq].update(b"H"+bytes.fromhex(before)+b"Y"+
                    bytes.fromhex(moved+before)+pred[seq].astype("<i4").tobytes())
        checkpoint+=1
    for seed in records:
        end=b"Z"+sha256(bases[seed]).digest()+bytes(256)
        for i,log in enumerate(live[seed]):
            outputs[seed][i].update(end)
            check(log["input"]==inputs[i].hexdigest() and
                  log["output"]==outputs[seed][i].hexdigest(),"serial integrity")
    check(checkpoint==width,"levels")
    return dict(histories=n*len(records),writes=limit*n*len(records),
                commitments=width*n*len(records),peak_word=peak,
                returned_int32=n*width*320*len(records),
                input_bytes=n*len(records)*(limit//8*1184+width*32),
                output_bytes=n*len(records)*(width*1378+289))
