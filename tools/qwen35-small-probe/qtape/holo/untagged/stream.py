"""Side-effect free schedule. The guest only receives four-dimensional-address codes in R16 and J."""
import numpy as np

N=128
LEVELS=(8,32,128,512,2048,8192)
SCALES=np.array([28,26,28,26,26])


def load(buf):
    if len(buf)!=N*(4*16+1)*8:
        raise ValueError("schedule length")
    keys=np.frombuffer(buf,"<f8",N*64).reshape(N,4,16)
    seed=np.frombuffer(buf,"<i8",offset=N*64*8)
    dual=np.where(abs(keys)==.25,4*keys,0.)
    if not ((keys@keys.transpose(0,2,1)==.75+.25*np.eye(4)).all() and
            (dual@keys.transpose(0,2,1)==np.eye(4)).all() and (seed>0).all()):
        raise ValueError("address code")
    return keys,seed


def indices(seed,swap,limit):
    # Fixed-width integer generator, identical in local and remote NumPy versions.
    z=int(seed)
    def draw():
        nonlocal z
        z=(1664525*z+1013904223)&0xffffffff
        return z
    def segment(lo,hi,refresh):
        for j in range(lo,hi):
            key=(draw()>>16)%3+1
            source=(draw()>>16)%5+3
            if j<2:
                yield 0,2 if not j else swap
            elif j==2 or j==3:
                yield j,source
            elif j==refresh-1:
                yield 1,2
            elif j==refresh:
                yield 1,1-swap
            else:
                if j>refresh:
                    key=2+(key%2)
                yield key,source
    last=0
    for end in LEVELS:
        if end>limit:
            break
        refresh=end-1-((draw()>>16)%(end//4))
        order=draw()>>31
        yield segment(last,end,refresh),[order,1-order]
        last=end


def groups(keys,seed,values,swap,limit):
    for ops,order in indices(seed,swap,limit):
        yield ((keys[k],values[j]) for k,j in ops),keys[order]


def decode(y):
    return np.ldexp(y.astype(float),-SCALES[:,None,None])
