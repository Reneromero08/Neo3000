"""Post-lock integer replay, alignment audit and pre-question controls. No model forward."""
import hashlib
from pathlib import Path
import sys
from types import ModuleType

import numpy as np

RUN = "f694c01667288afded2a965a63f33d278caa912d15edb68688be9f5f31be2cc6"
OLD = "f19f34c590f9e9c39bcbe9332518bb2454d05f4372dcc4328735813544236205"


def need(test,label):
    if not test:
        raise ValueError(label)


def verify_fit(h,j,p):
    """PCA eigen-equation, selected spectrum and polar optimality without running the fitter."""
    x = h-h.mean(0)
    b = p["basis"]
    z = x@b
    target = j-j.mean(0)
    r = p["emit"]/float(p["gain"])
    eig = (z*z).sum(0)
    spectrum = np.linalg.eigvalsh(x.T@x)
    cross = z.T@target
    polar = r.T@cross
    errors = dict(center=float(abs(h.mean(0)-p["center"]).max()),
                  offset=float(abs(j.mean(0)-p["mean"]).max()),
                  basis=float(abs(b.T@b-np.eye(32)).max()),
                  eigen=float(abs(x.T@z-b*eig).max()/eig.max()),
                  selected=float(abs(eig-spectrum[-32:][::-1]).max()/eig.max()),
                  rotation=float(abs(r.T@r-np.eye(32)).max()),
                  symmetry=float(abs(polar-polar.T).max()/np.linalg.norm(polar)),
                  negative=float(max(0,-np.linalg.eigvalsh(polar).min())/np.linalg.norm(polar)),
                  radius=float(abs(np.linalg.norm(z@p["emit"])/np.linalg.norm(target)-1)))
    need(max(errors.values())<1e-9,"fit witness")
    return errors


def verify_origin(a,jw,w,rows,z,p,shared):
    signature,scale = jw.factors(p["basis"],p["emit"])
    need(len(rows)==3*a.N//8 and z.shape==(a.N,768) and shared.shape==(a.N,32),"OP57 geometry")
    for i,row in enumerate(rows):
        mode,slot = divmod(i*8,a.N)
        expected,e = jw.fixed(z[slot:slot+8])
        need(row["op"]==57 and row["shape"]==(8,768,32,32) and row["matrices"]==signature and
             row["seed"]==(0xdeadbeef if mode==1 else 17) and row["mode"]==int(mode==2) and
             np.array_equal(row["x"],expected),"OP57 inputs")
        y = w.real(row,e+scale)
        if mode==2:
            need(not y.any(),"disabled patch")
        else:
            need((y+p["mean"]).tobytes()==shared[slot:slot+8].tobytes(),"OP57 emitted bytes")


def contrast_inputs(e,w,z,raw,p,c):
    def project(v,left,right):
        return e.project(w,v,dict(basis=left,emit=right))+p["mean"]
    return dict(unaligned=project(z,p["basis"],np.eye(32)*p["gain"]),
                wrong_pair=project(z,p["basis"],c["bad"]),
                raw_aligned=project(raw.astype(float)-c["raw_center"],c["raw_basis"],c["raw_emit"]))


def controls(a,e,rig,d,old,model,j,raw,z,p,c,qwen,order,observed):
    # Independent evaluation of the exact primary and all receiver-side diagnostics.
    dense = (z@p["basis"]@p["emit"]+p["mean"])[order]
    def independent(inputs,production):
        ref = old.reference(inputs,model)
        return {k:float(abs(v-ref[k]).max()) for k,v in production.items()}
    delta = independent(j,{k:observed[k] for k in ("original","linear","residual")})
    for key,values in (("null",np.zeros((1,32))),("rotated",np.roll(j,7,axis=1))):
        delta[key] = float(abs(observed[key]-old.reference(values,model)["residual"]).max())
    dense_pred = d.predict(dense,model)
    delta.update({"dense_"+k:v for k,v in independent(dense,dense_pred).items()})
    messages = contrast_inputs(e,rig.session.w,z,raw,p,c)
    messages["qwen"] = qwen
    answers = {}
    for key,m in messages.items():
        alt = d.predict(m[order],model)
        delta[key] = independent(m[order],alt)["residual"]
        answers[key] = alt["residual"]
    need(all(v<1e-11 for v in delta.values()),"independent decoder")
    scores = (z@p["basis"])[order]
    answers["direct"] = np.column_stack((scores,np.ones(a.N)))@c["direct"]
    answers["raw_inverse"] = raw[order].astype(float)@c["inverse"]
    need(all(v.shape==(a.N,16) and np.isfinite(v).all() for v in answers.values()),"controls")
    return dict(independent=delta,arms={k:v.tolist() for k,v in answers.items()},
                dense={k:v.tolist() for k,v in dense_pred.items()},messages=a.hashes(messages),
                errors={k:rig.session.errors(observed[k],v) for k,v in dense_pred.items()})


def main(mode,alignment,sender,qref,receiver,controller):
    path = Path("bin")/("g-cross_run-"+RUN[:14])
    raw = path.read_bytes()
    need(not path.is_symlink() and hashlib.sha256(raw).hexdigest()==RUN and mode=="replay","run")
    run = ModuleType("run")
    exec(compile(raw,str(path),"exec"),run.__dict__)
    a,tr,t,e,api,d = run.boot()
    need(api.pin("g-cross_replay",controller).resolve()==Path(__file__).resolve(),"origin")
    rig = api.Rig()
    old = api.load("g-witness",OLD)
    jw = api.load("g-j_witness",tr.WITNESS)
    w = api.load("v15-witness",jw.WITNESS)
    p,meta = run.load_map(a,t,e,alignment)
    model,f = run.frozen(a,tr,t,e)
    def read(role,key):
        r = run.record(a,t,e,role,key)
        need(r["controller"]==RUN and r["alignment"]==alignment and r["decoder"]==a.DECODER
             and r["guest"]==api.MIXED and r["receiver"]==a.TRIAL,"binding")
        return r
    def history(r,store):
        trace = jw.checked(run.ROOT/(r["id"]+".trace"),r["tape"]["trace"])
        need(not store.is_symlink() and r["tape"]["guest"]==api.MIXED,"packet store")
        return jw.history(w,r,lambda k:jw.checked(store/("v12-"+k+".holo"),k),trace,rig.room)
    s,q,r = read("sender",sender),read("qref",qref),read("receiver",receiver)
    need(s["inputs"]==q["inputs"] and s["mapping"]==meta["mapping"] and
         s["registry"]==r["registry"],"paired input and tape")
    attempt = api.Attempt(rig,a.ID+"-witness",controller)
    pairs = t.arrays(e,a.ID+"-pairs",meta["pairs"])
    need(a.digest(pairs["j"])==meta["qwen"]["j"] and
         a.digest(pairs["hidden"])==meta["mpnet"]["hidden"],"public alignment states")
    fit_errors = verify_fit(pairs["hidden"],pairs["j"],p)
    c = t.arrays(e,a.ID+"-controls",meta["controls"])
    need(a.hashes(c)==meta["control_arrays"],"control identity")
    # Validate OLS normal equations and the analytical camera inverse.
    train = (pairs["hidden"]-p["center"])@p["basis"]
    design = np.column_stack((train,np.ones(len(train))))
    ols = float(abs(design.T@(design@c["direct"]-a.anchors())).max()/len(train))
    camera = float(abs(pairs["raw"].astype(float)@c["inverse"]-a.anchors()).max())
    need(ols<1.e-10 and camera<1.e-6,"direct baselines")
    native = t.arrays(e,a.ID+"-hidden",s["hidden"])
    z = native["h"]-p["center"]
    need(a.digest(native["h"])==s["capture"]["hidden"] and
         a.digest(native["raw"])==s["capture"]["raw"],"MPNet hidden")
    shared = np.asarray(s["shared"],"<f8")
    rows,st = history(s,Path("runs"))
    verify_origin(a,jw,w,rows,z,p,shared)
    print("OP57 witnessed",st)
    wire = api.pin("g-o_wire",r["wire"]).read_bytes()
    rows,rt = history(r,run.ROOT/(r["id"]+"-store"))
    old.verify_guard(rows,wire)
    j = np.frombuffer(wire,"<f8").reshape(a.N,32)
    lookup = {v.tobytes():i for i,v in enumerate(shared)}
    order = np.array([lookup[v.tobytes()] for v in j],"<i8")
    need(len(set(order))==a.N,"permutation")
    src = t.arrays(e,a.ID+"-baseline",q["baseline"])["j"]
    need(a.digest(src)==q["qwen"]["j"],"Qwen baseline")
    obs = {k:np.asarray(v,"<f8") for k,v in r["predictions"].items()}
    need(a.hashes(obs)==r["outputs"],"predictions")
    extra = controls(a,e,rig,d,old,model,j,native["raw"],z,p,c,src,order,obs)
    run.check_frozen(a,t,e,model,f)
    need(rig.boots==0,"replay boot")
    attempt.finish(fit=a.FIT,package=a.PACKAGE,alignment=alignment,sender=sender,qref=qref,
                   receiver=receiver,transport=dict(sender=st,receiver=rt),fit_errors=fit_errors,
                   ols=ols,camera=camera,order=a.digest(order),frozen=a.hashes(model),**extra)


if __name__=="__main__":
    main(*sys.argv[1:])
