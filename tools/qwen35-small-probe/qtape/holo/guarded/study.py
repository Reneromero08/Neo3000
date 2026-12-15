"""CatCAS J calibration and roles. The key custodian and outcome scorer are separate."""
from pathlib import Path
import hashlib
import json
import io
import sys
from types import ModuleType

RUNTIME = "4f9a34547ba56966eb80b1649f5a653d4ec4409b66aed37ba7e6d263843961fb"


def runtime():
    f = Path("bin")/("g-runtime-"+RUNTIME[:14])
    raw = f.read_bytes()
    if f.is_symlink() or hashlib.sha256(raw).hexdigest() != RUNTIME:
        raise ValueError("runtime identity")
    api = ModuleType("guarded_runtime")
    exec(compile(raw, str(f), "exec"), api.__dict__)
    return api

import numpy as np

ID = "neo-guarded-j-20261215"
MPNET = "24358057be037796391f9fbfc52daf366365b3289946ea9fffb6db4e19ee5d3c"
MAPS = ["141305f943dc593fa96cc3bee0078239136ab4d2301669b3bd744aa1456edf19",
        "4a207bcd7ba704918a36639770b9ccece552b1ebca11c9636ceb4ad533667a4e",
        "d74f5b3419ec07bda6652ee6952fdfc0040c239d1cf15f793b2fffbccb2e85a7"]
N = 128


class Camera:
    def __init__(self, api, rig, name):
        s = rig.session
        repo = s.c.load("relay-images",s.c.IMAGE)
        self.rig = rig
        if name in "BC":
            old = s.nn.Camera(s.c,repo,name)
            self.w, self.net, self.depth, self.sha = old.w, s.nn, 6, old.sha
            self.sensor = old.sensor
            self.verify = lambda: s.nn.conformance(old.m,old.w)
        else:
            api.need(name=="D","camera")
            m = api.load("g-mpnet_code",MPNET)
            weights = repo.load("minilm")
            weights.CHECKPOINT = m.SHA
            self.w = weights.weights(api.pin("g-mpnet",m.SHA))
            self.net, self.depth, self.sha = m, m.LEVELS, m.SHA
            mat = np.random.default_rng(169730).normal(0,.04,(16,768))
            self.sensor = lambda x:(x@mat).astype("<f4")
            self.verify = lambda: m.conformance(self.w)

    def features(self, obj, queries, cut=0):
        # Only the hidden query slot goes to the readout. Opposite physical
        # probes enforce odd symmetry without any per-question centering.
        if obj.ndim!=2 or queries.shape!=(len(obj),16) or cut not in (0,4,self.depth):
            raise ValueError("query geometry")
        query = self.sensor(1.5*queries)
        out = []
        for i in range(0,len(obj),64):
            self.rig.room()
            v = query[i:i+64]
            pair = np.stack((np.repeat(obj[i:i+64],2,axis=0),
                             np.stack((v,-v),axis=1).reshape(-1,v.shape[1])),axis=1)
            z = self.net.embed(self.w,pair)
            if cut:
                z = self.net.blocks(self.w,z,0,cut,cut_edge=True)
            if cut < self.depth:
                z = self.net.blocks(self.w,z,cut,self.depth)
            out.append((z[::2,1].astype(float)-z[1::2,1].astype(float))*.5)
        return np.vstack(out)


def fit_readout(features, target):
    # One pooled linear functional per encoder, no intercept, query identity
    # or query-specific weights. Solve in the smaller of the two spaces.
    x = np.asarray(features,float)
    y = np.asarray(target,float)
    n,d = x.shape
    ridge = .01*np.sum(x*x)/min(n,d)
    if not np.isfinite(x).all() or not ridge>0 or y.shape!=(n,):
        raise ValueError("training")
    if d<=n:
        return np.linalg.solve(x.T@x+ridge*np.eye(d), x.T@y)
    return x.T@np.linalg.solve(x@x.T+ridge*np.eye(n),y)


def transform(s, view, targets, rotation):
    probes = np.vstack((np.zeros((1,32)),np.eye(32)))
    values = s.br.ridge(view,targets,probes@rotation)
    return np.vstack((values[1:]-values[0],values[0]))


def calibrate(api, rig, attempt):
    s = rig.session
    c = s.c
    p = c.load("relay-images",c.IMAGE)
    x, _, views, maps, fa, k = s.calibration(p,rig)
    api.need([c.digest(m) for m in maps] == MAPS and k==c.LAYERS.index(4),"frozen J")
    center = sum(z@r for z,r in zip(views,maps,strict=True))/3
    arrays = dict(center=fa.center, basis=fa.basis[:32].T, emit=maps[0]/fa.radius(32),
                  direct=transform(s,views[0],x,maps[0].T))
    checks = {}
    # Balanced, one single-axis probe per public calibration example.
    q = np.eye(16)[np.random.default_rng(330670).permutation(np.arange(len(x))%8)]
    target = (x*q).sum(1)
    for j,name in enumerate("BCD",1):
        cam = Camera(api,rig,name)
        conf = cam.verify()
        obj = cam.sensor(x)
        if name=="D":
            v = cam.net.blocks(cam.w,cam.net.embed(cam.w,obj[:,None,:]),0,4)[:,0]
            view = s.f.Frame(v.astype(float)).coords(32)
            rot = s.f.rotation(view,center)
        else:
            view,rot = views[j],maps[j]
        # Neither the old maps nor the donor camera are refitted for D.
        matrix = transform(s,view,obj,rot.T)
        a,d,b = np.linalg.svd(matrix,full_matrices=False)
        features = cam.features(obj,q)
        coef = fit_readout(features,target)
        api.need(np.isfinite(coef).all() and np.linalg.norm(coef)>0,"readout")
        arrays.update({name+"a":a[:,:16]*d[:16],name+"b":b[:16],name+"dense":matrix,name+"w":coef})
        checks[name] = dict(model=cam.sha, conformance=conf, alignment=c.digest(rot),
                            affine=c.digest(matrix), readout=c.digest(coef), features=c.digest(features),
                            tail=float(np.linalg.norm(d[16:])/np.linalg.norm(d)))
        print("calibrated",name,checks[name],flush=True)
    buf = io.BytesIO()
    np.savez(buf,**arrays)
    payload = buf.getvalue()
    path = Path("relay")/(ID+"-parameters.npz")
    rig.svc["durable_write"](path,payload)
    api.need(api.sha(path.read_bytes())==api.sha(payload),"parameters")
    attempt.finish(runtime=RUNTIME, maps=MAPS, checks=checks, count=len(x), questions=c.digest(q),
                   arrays={k:c.digest(a) for k,a in arrays.items()}, parameters=api.sha(payload))


def parameters(api, h):
    root = Path("relay")/ID
    record = root.with_name(ID+"-calibration.json")
    raw = record.read_bytes()
    api.need(not record.is_symlink() and api.sha(raw)==h,"calibration")
    metadata = json.loads(raw)
    p = root.with_name(ID+"-parameters.npz")
    buf = p.read_bytes()
    api.need(metadata["id"]==ID+"-calibration" and metadata["maps"]==MAPS and
             metadata["runtime"]==RUNTIME and metadata["count"]==512 and
             not p.is_symlink() and api.sha(buf)==metadata["parameters"],"parameter binding")
    with np.load(io.BytesIO(buf),allow_pickle=False) as f:
        return {k:f[k] for k in f.files},metadata


def trace(link,rig,attempt):
    # V15 appends the role to the study name. Do not add the role twice.
    prefix,side = attempt.name.rsplit("-",1)
    evidence = link.seal(rig,prefix,side)
    path = Path("relay")/(attempt.name+".trace")
    if path.is_symlink() or hashlib.sha256(path.read_bytes()).hexdigest()!=evidence["trace"]:
        raise ValueError("trace path or identity")
    return evidence


def sender(api,rig,attempt,params,calibration,source):
    registry = rig.register()
    s,c = rig.session,rig.session.c
    inp = np.frombuffer(api.pin("g-j_source",source).read_bytes(),"<f8").reshape(N,16)
    api.need(np.isfinite(inp).all() and np.allclose(np.linalg.norm(inp,axis=1),1),"input")
    probes = s.pr.record("cal",s.pr.CAL)["capture"]["probes"]
    rig.worker = str(c.pin("j-taps",c.TAP))
    rig.open_archive()
    hidden,capture = c.extract(rig,inp,probes,None)
    archive = rig.close_archive()
    x = (hidden[:,c.LAYERS.index(4)].astype(float)-params["center"]).astype("<f4")
    link = rig.link()
    def project(seed,off=False):
        return s.batches(link,x,params["basis"],params["emit"],seed,off)
    shared = project(17)
    repeat = project(0xDEADBEEF)
    off = project(17,True)
    direct = (x.astype(float)@params["basis"])@params["emit"]
    err = s.errors(shared,direct)
    api.need(c.digest(shared)==c.digest(repeat) and not off.any() and err["max"]<2e-5 and
             len(np.unique(shared,axis=0))==N,"emission")
    attempt.finish(runtime=RUNTIME, registry=registry, archive=archive, calibration=calibration,
                   capture=capture, inputs=source, maps=MAPS, shared=shared.tolist(), error=err,
                   repeat=c.digest(repeat), null=c.digest(off), tape=trace(link,rig,attempt))

def isolation(api, attempt, deny):
    api.need(Path("runs").samefile(Path("relay")/(attempt.name+"-store")), "private receipts")
    expected = {f"relay/{ID}-{label}-sender.{suffix}"
                for label in ("shift","replica") for suffix in ("json","trace")}
    sources = {str(p) for p in Path("bin").glob("g-j_source-*")}
    api.need(len(sources)==2 and len(deny)==6 and set(deny)==sources|expected, "complete isolation list")
    for name in ["models", *sorted(expected|sources)]:
        try:
            with Path(name).open("rb") as f:
                f.read(1)
        except PermissionError:
            continue
        raise ValueError("unmasked sender data")


def protect(api, link, reference, repeat, corrupt):
    # Check repeatability and recovery before the network reads any object.
    # Both candidates were emitted by the guest on different initial tapes.
    b = reference.astype("<f4")
    trial = repeat.astype("<f4")
    api.need(np.array_equal(reference, repeat) and len(b)%16 == 0, "projection mismatch")
    if corrupt:
        for i in range(len(trial)):
            trial.view("<u4")[i,(i*149+7)%trial.shape[1]] ^= 1
    guarded, flags = zip(*(link.guard(b[i:i+16],trial[i:i+16]) for i in range(0,len(b),16)))
    y = np.vstack(guarded)
    count = int(np.concatenate(flags).sum())
    api.need(y.tobytes() == b.tobytes() and count == (len(b) if corrupt else 0), "selection")
    return y,count


def receiver(api,rig,attempt,params,metadata,calibration,wire,query,*deny):
    isolation(api,attempt,deny)
    registry = rig.register()
    s,c = rig.session,rig.session.c
    link = rig.link()
    shared = np.frombuffer(api.pin("g-j_channel",wire).read_bytes(),"<f8").reshape(N,32)
    probes = np.frombuffer(api.pin("g-j_queries",query).read_bytes(),"<f8").reshape(N,2,16)
    api.need(np.isfinite(shared).all() and len(np.unique(shared,axis=0))==N and
             np.array_equal(probes[::2],probes[1::2]) and
             np.allclose(np.linalg.norm(probes,axis=-1),1.),"delivery")
    directions = probes.reshape(-1,16)
    def design(z):
        return np.column_stack((z,np.ones(len(z))))
    direct = design(shared)@params["direct"]
    donor = (direct[:,None,:]*probes).sum(-1)
    random = shared@s.f.orthogonal_random(32)
    scores,details = {},{}
    for name in "BCD":
        cam = Camera(api,rig,name)
        a,b,coef = [params[name+k] for k in ("a","b","w")]
        api.need(metadata["checks"][name]["model"]==cam.sha and
                 c.digest(coef)==metadata["checks"][name]["readout"],"camera")
        def project(z,seed=17):
            return s.batches(link,design(z),a,b,seed)
        primary = project(shared)
        repeat = project(shared,0xDEADBEEF)
        accepted,changed = protect(api,link,primary,repeat,False)
        recovered,restored = protect(api,link,primary,repeat,True)
        api.need(c.digest(accepted)==c.digest(recovered), "fault return")
        dense = design(shared)@params[name+"dense"]
        hashes = {}
        def score(tag,obj,cut=0):
            data = np.repeat(obj.astype("<f4"),2,axis=0)
            hashes[tag] = c.digest(data)
            out = cam.features(data,directions,cut)
            return (out@coef).reshape(N,2)
        live = score("live",accepted)
        margins = dict(live=live, dense=score("dense",dense),
                       null=score("null",project(np.zeros_like(shared))),
                       rotate=score("rotate",project(random)),
                       late=score("late",accepted,4), severed=score("severed",accepted,cam.depth),
                       swap=live[np.arange(N)^1], cross=live[:,::-1])
        api.need(all(np.isfinite(v).all() for v in margins.values()),"margins")
        # Independent subject values must not enter the query-only slot with that edge cut.
        api.need(np.allclose(margins["severed"][::2],margins["severed"][1::2],
                             atol=1e-6,rtol=0), "severed edge")
        scores[name] = {k:v.tolist() for k,v in margins.items()}
        details[name] = dict(model=cam.sha, common=c.digest(shared), received=hashes,
            projection_error=s.errors(primary,dense), seed_equal=c.digest(repeat)==c.digest(primary),
            readout=c.digest(coef), fresh_rollbacks=changed, injected_rollbacks=restored,
            sign_differences=int((np.sign(live)!=np.sign(margins["dense"])).sum()))
        print("sealed receiver arm",name,details[name]["sign_differences"],flush=True)
    attempt.finish(runtime=RUNTIME, registry=registry, calibration=calibration, wire=wire, query=query,
        scores=scores, details=details, donor=donor.tolist(), tape=trace(link,rig,attempt))


def main(role,*argv):
    *args,controller = argv
    api = runtime()
    api.need(api.pin("g-study",controller).resolve()==Path(__file__).resolve(), "controller")
    rig = api.Rig()
    if role=="calibration":
        api.need(not args, "calibration arguments")
        return calibrate(api, rig, api.Attempt(rig,ID+"-calibration",controller))
    panel, side = role.split("-")
    api.need(panel in ("shift","replica") and len(args)=={"sender":2,"receiver":9}.get(side),
             "role or arguments")
    calibration = args[0]
    params,meta = parameters(api, calibration)
    api.need(meta["controller"]==controller and meta["guest"]==api.MIXED, "calibrated code")
    attempt = api.Attempt(rig,ID+"-"+role,controller)
    if side=="sender":
        return sender(api,rig,attempt,params,calibration,*args[1:])
    return receiver(api,rig,attempt,params,meta,calibration,*args[1:])


if __name__ == "__main__":
    main(*sys.argv[1:])
