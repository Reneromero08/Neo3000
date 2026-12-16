"""Two independent contacts from common sealed J writes. No supervised material."""
from hashlib import sha256
from pathlib import Path
import runpy
import sys
from types import SimpleNamespace
import numpy as np

ENC="88fe422452b77d148e5c899d28526dd736eeb4cb30721ce91dcda4b5f56b2dad"


def inputs():
    f=Path("bin")/("g-uenc-"+ENC[:14])
    if f.is_symlink() or sha256(f.read_bytes()).hexdigest()!=ENC:
        raise ValueError("encoder")
    return SimpleNamespace(**runpy.run_path(str(f)))


def masks(name,source,role):
    files=["bin/g-uimage-"+source[:14],"relay/"+name+"-vectors.npz",
           "relay/neo-guarded-j-20261215-parameters.npz","relay/neo-janchors-20261215-fit.npz",
           "bin/g-mpnet-78c0197b6159d9"]
    return files+(["models","bin/g-unative-ea30d0fa53cdba"] if role=="tape" else
                  ["bin/g-uguest-32fba3a3dc73a5"])


def main(role,controller,encoded):
    src=inputs()
    u,n,c,env,s,save,receipt=src.setup()
    api,rig,driver,a,tr,t,e,d=env
    c.need(role in ("tape","native") and api.pin("g-umem",controller).resolve()==Path(__file__).resolve(),"role")
    blocked=masks(n.NAME,src.X,role)
    a.masked(blocked)
    record=receipt("encode",encoded)
    c.need(record["controller"]==ENC and record["source"]==src.X and record["commission"]==src.COMMISSION,"source")
    j=t.arrays(e,n.NAME+"-values",record["values"])["j"]
    c.need(j.shape==(s.N,8,32) and c.digest(j)==record["projected"],"values")
    keys,seeds=s.load(api.pin("g-usched",src.SCHEDULE).read_bytes())
    def groups(i,sw,length):
        return s.groups(keys[i],seeds[i],j[i],sw,length)
    common=dict(encode=encoded,masked=blocked,protocol=src.STREAM,schedule=src.SCHEDULE)
    if role=="native":
        att=api.Attempt(rig,n.NAME+"-native",controller)
        log=[]
        maxima=np.zeros(2)
        outputs=[]
        rig.open_archive()
        with n.worker(api,rig,log) as step:
            for i,sw in np.ndindex(8,2):
                y,error=n.execute(step,groups(i,sw,512),True)
                maxima=np.maximum(maxima,error)
                outputs.append(y)
                print("native",i,sw,flush=True)
        out=np.stack(outputs).reshape(8,2,4,2,32)
        att.finish(**common,worker=n.WORKER,io=log,archive=rig.close_archive(),maxima=maxima.tolist(),
                   parity=save("parity",out=out))
        return
    registry=u.attach(api,rig)
    c.need(registry==receipt("commission",src.COMMISSION)["registry"],"registry")
    att=api.Attempt(rig,n.NAME+"-tape",controller)
    events=[]
    def run(count,seed,limit):
        batches=[]
        for start in range(0,count,8):
            seq=[groups(i,sw,limit) for i in range(start,min(start+8,count)) for sw in (0,1)]
            rec,words=u.boot(api,rig,seed,limit,seq)
            events.append(rec)
            batches.append(words)
            print("closed",seed,start,len(seq),limit,flush=True)
        return np.concatenate(batches).reshape(count,2,len(u.levels(limit)),5,2,32)
    a0=run(s.N,17,512)
    a1=run(s.N,u.DARK,512)
    extended=run(4,71,8192)
    att.finish(**common,module=u.GUEST,registry=registry,events=events,
               seed_equal=np.array_equal(a0,a1),prefix_equal=np.array_equal(a0[:4],extended[:,:,:4]),
               taps=save("taps",first=a0,second=a1,tail=extended))


if __name__=="__main__":
    main(*sys.argv[1:])
