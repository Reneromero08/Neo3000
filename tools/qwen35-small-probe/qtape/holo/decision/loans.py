"""A single immutable V16 ABI. The question code runs inside the live callback."""
from hashlib import sha256
import numpy as np
from engine import check

KEYS = (8191*np.eye(32)).astype('<i2')
WITNESS = np.vstack([np.zeros((1,16)),np.eye(16),-np.eye(16)[:15]])
WITNESS = (WITNESS*(1<<24)).astype('<i4')
FIRST = WITNESS[1:9].copy()


def job(payload, decide):
    # Magnitude below 0.1 routes every nonterminal observation to witness
    # zero. It contains a null value, so terminal pixels carry no evidence.
    check(payload.shape==(8,16) and payload.dtype=='<i4' and
          np.max(np.linalg.norm(payload,axis=1))<1<<20, 'packet')
    table = np.zeros((1,32,32),'<i4')
    table[0,1:9,:16] = payload
    table[0,:,16:] = np.arange(16)
    phase = 0

    def query(x):
        nonlocal phase
        check(x.shape==(8,16) and x.dtype=='<i4', 'shape or refusal')
        phase += 1
        if phase==1:
            check(np.array_equal(x,FIRST),'opening')
            return KEYS[1:9]
        if phase==2:
            # Only the guest reply goes into the decision. Verification
            # against the input comes after the decision has been sealed.
            decide(x)
            check(np.array_equal(x,payload), 'live answer')
        else:
            check(phase==3 and not x.any(),'null')
        return KEYS[np.zeros(8,int)]
    return 0,KEYS,WITNESS,FIRST,table,query


def seal(record):
    h = sha256()
    for name,v in sorted(record.items()):
        x = np.asarray(v)
        check(np.isfinite(x).all(),name)
        h.update(repr((name,x.shape,x.dtype.str)).encode())
        h.update(x.tobytes())
    return h.hexdigest()


def pack(reports):
    check(reports.shape==(8,2,2) and np.isin(reports,[-1,0,1]).all(),'report')
    a = np.zeros((8,16),'<i4')
    a[:,:4] = (reports.reshape(8,4).astype("<i4")+1)*32768
    return a


def unpack(x):
    check(not x[:,4:].any() and np.isin(x[:,:4],[0,32768,65536]).all(),'coding')
    return (x[:,:4]//32768-1).astype('i1').reshape(8,2,2)
