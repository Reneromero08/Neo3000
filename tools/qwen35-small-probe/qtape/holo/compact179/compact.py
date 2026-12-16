"""One numerical reader at a time. No model depends on the reference arm."""
import numpy as np
import engine as e
from engine import check
import loans

ID = 'neo-infinity-compact-179'
N = 128
SIZES = dict(teacher=95328,exact=58624,all32=47712,all16=23904,medium=12376,
             double=4312,single=4312,half=4312,byte=4300,refined=4312,affine=4312)
ALL = tuple(SIZES)
LOADED = ('half','refined','byte','double')


def unit(x):
    d = np.sqrt((x*x).sum(-1,keepdims=True))
    check(np.isfinite(d).all() and (d>1.e-12).all(),'direction')
    return x/d


def expand(name,b):
    check(b.dtype==np.uint8 and b.shape==(SIZES[name],) and not b.flags.writeable,'budget')
    header = b[-88:].view('<f8')
    check(np.isfinite(header).all() and 0<header[0]<=1 and
          ((header[1:]>=.5)&(header[1:]<=1)).all(),'header')
    if name=='exact':
        bits = np.unpackbits(b[:26784],bitorder='little').reshape(248,32,27)
        z = bits.astype('i4')@np.array([2**i for i in range(26)]+[-2**26],'i4')
        keys = unit(z.astype(float))
        table = np.column_stack((keys,b[26784:-96].view('<f8').reshape(248,16)))
    elif name in ('teacher','all16','all32'):
        fmt = dict(teacher='<f8',all16='<f2',all32='<f4')[name]
        table = b[:-96].view(fmt).astype(float).reshape(248,48)
    elif name=='affine':
        table = b[:-88].view('<f8').reshape(33,16)
    elif name=='byte':
        def decode(block,width):
            scales = block[81*width:].view('<f2').astype(float)
            return block[:81*width].view('i1').reshape(81,width)*scales[:,None]
        table = np.column_stack((decode(b[:2754],32),decode(b[2754:-88],16)))
    else:
        fmt = dict(double='<f8',single='<f4').get(name,'<f2')
        table = b[:-88].view(fmt).reshape(-1,48).astype(float)
    check(np.isfinite(table).all(),'decoded')
    return table,header


def predict(name,blob,u,z):
    table,h = expand(name,blob)
    if name=='affine':
        v = u@table[:-1]+table[-1]
    else:
        scores = u@table[:,:32].T
        if name in ('exact','teacher','all16','all32'):
            gamma = blob[-96:-88].view('<f8')[0]
            check(gamma==2.,'kernel')
            scores = -gamma*np.maximum(0.,2.-2.*scores)
        else:
            scores -= 4.
        v = np.exp(scores)@table[:,32:]
    d = np.sqrt((z*z).sum(-1,keepdims=True))*unit((1-h[0])*unit(z)+h[0]*unit(v))
    p = e.neural(d,dict(reliability=h[1:]))[:,0]
    check(np.isfinite(d).all() and ((p>=0)&(p<=1)).all(),'forecast')
    return d,p


def read(j,z,models):
    check(j.dtype=='<f8' and j.shape==(8,32) and z.shape==(8,16)
          and z.dtype=='<f8' and np.isfinite(z).all() and set(models)==set(ALL),'schema')
    u = unit(j)
    rows = [predict(k,models[k],u,z) for k in ALL]
    return tuple(np.stack(col) for col in zip(*rows,strict=True))


def install_jobs(models,sink):
    for name in LOADED:
        raw = models[name].tobytes()
        words = np.frombuffer(raw+bytes(5120-len(raw)),'<u2').astype('<i4')
        for part in words.reshape(4,5,8,16):
            yield lease(part,sink.append)


def install(payload,models):
    check(len(payload)==16,'bundle')
    deployed = dict(models)
    for i,name in enumerate(LOADED):
        chunks = np.stack(payload[4*i:4*i+4])
        check(((chunks>=0)&(chunks<65536)).all(),'words')
        b = chunks.astype('<u2').tobytes()
        check(not any(b[SIZES[name]:]) and b[:SIZES[name]]==models[name].tobytes(),'asset')
        deployed[name] = np.frombuffer(b[:SIZES[name]],'u1')
    return deployed


def split(j):
    check(j.dtype=='<f8' and j.shape==(8,32) and np.isfinite(j).all(),'wire type')
    words = np.ascontiguousarray(j).view('<u2').reshape(8,8,16).transpose(1,0,2)
    halves = words.reshape(2,4,8,16)
    parity = np.bitwise_xor.reduce(halves,axis=1,keepdims=True)
    return np.concatenate((halves,parity),axis=1).astype('<i4')


def join(parts):
    a = np.asarray(parts)
    check(a.shape==(2,5,8,16) and a.dtype=='<i4' and
          ((a>=0)&(a<=65535)).all() and not np.bitwise_xor.reduce(a,axis=1).any(),'wire')
    words = a[:,:4].reshape(8,8,16).transpose(1,0,2)
    j = np.ascontiguousarray(words,dtype='<u2').view('<f8').reshape(8,32)
    check(np.isfinite(j).all(),'finite')
    return j


def lease(parts,accept):
    _,keys,witness,first,t,_ = loans.job(parts[0],lambda _:None)
    tables = np.repeat(t,5,axis=0)
    tables[:,1:9,:16] = parts
    phase = 0
    obs = []
    def callback(x):
        nonlocal phase
        epoch,hop = divmod(phase,3)
        phase += 1
        check(epoch<5 and x.shape==(8,16) and x.dtype=='<i4','wire state')
        if hop==0:
            check(np.array_equal(x,first),'address')
            return keys[1:9]
        if hop==1:
            check(np.array_equal(x,parts[epoch]),'tape reply')
            obs.append(x.copy())
            if epoch==4:
                accept(np.stack(obs))
        else:
            check(not x.any(),'terminal')
        return keys[np.zeros(8,int)]
    return 2,keys,witness,first,tables,callback
