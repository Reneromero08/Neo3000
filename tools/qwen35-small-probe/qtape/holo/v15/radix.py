"""Exact dyadic multiply via OP57. The host shifts emitted limbs and rounds once."""
import numpy as np

BITS=7


def need(ok,label):
    if not ok:
        raise ValueError(label)


def split(values):
    a=np.asarray(values,np.float64)
    need(a.ndim==2 and np.isfinite(a).all(),"finite matrix")
    v=abs(a[a!=0])
    e=int(np.frexp(v.min())[1])-8 if len(v) else 0
    integers=np.ldexp(abs(a),-e)
    need(integers.max()<2**52 and np.array_equal(integers,np.rint(integers)),"BF16 extent")
    u=integers.astype(np.int64)
    sign=np.sign(a).astype(np.int64)
    limbs=[]
    while not limbs or u.any():
        limbs.append((u&127)*sign)
        u>>=BITS
    return limbs,e


def single(num,scale):
    """Encode normal FP32 with round to nearest, ties to even. No double rounding."""
    if not num:
        return 0
    n=abs(int(num))
    shift=n.bit_length()-24
    if shift>0:
        sig,rem=divmod(n,1<<shift)
        sig+=int(rem>1<<(shift-1) or (rem==1<<(shift-1) and sig%2))
    else:
        sig=n<<-shift
    if sig==1<<24:
        sig>>=1
        shift+=1
    biased=scale+shift+23+127
    need(0<biased<255,"non-normal")
    return ((int(num<0)<<31)|(biased<<23)|(sig-(1<<23)))


def merge(t,scale):
    return np.asarray([[single(k,scale) for k in row] for row in t],"<u4").view("<f4")


def radix(link,x,W,seed):
    need(x.shape[1]==W.shape[0]==1024 and W.shape[1]==16,"beta dimensions")
    a,ea=split(x)
    b,eb=split(W)
    H=np.kron(np.eye(8,dtype=int),[[1,1],[1,-1]])
    # H H = 2 I. Each partial dot and its transformed latent fit in 25 bits.
    # Exact power-of-two changes of units cannot discard a significant bit.
    total=np.zeros((len(x),16),object)
    for i,u in enumerate(a):
        for j,v in enumerate(b):
            left=v@H
            part=np.vstack([link.multiply(u[k:k+16],left,H*.5,seed) for k in range(0,len(x),16)])
            need(np.array_equal(part,np.rint(part)) and abs(part).max()<=1024*127**2,"partial")
            total+=part.astype(np.int64).astype(object)*(1<<((i+j)*BITS))
    out=merge(total,ea+eb)
    # A verification-only unsplit integer dot on exact operands.
    check=np.ldexp(x.astype(float),-ea).astype(np.int64).astype(object)
    weight=np.ldexp(W.astype(float),-eb).astype(np.int64).astype(object)
    need(np.array_equal(total,check@weight),"external integer check")
    return out,dict(limbs=[len(a),len(b)],exponents=[ea,eb],bits=BITS)
