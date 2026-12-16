"""Additional descriptive checks on opened inputs. Never select a width or a map here."""
import numpy as np
import blind182 as b
from geometry182 import data,meta,camera,metrics,ridge,apply,TAGS
from station_launch import save,encode,check,file


def decompose(x,v):
    r=np.linalg.norm(v,axis=1)
    y=np.linalg.norm(x,axis=1)
    cos=(x*v).sum(1)/r/y
    radial=(r-y)**2
    angular=2*r*y*(1-cos)
    check(np.max(abs(radial+angular-((x-v)**2).sum(1)))<1.e-10,'Pythagoras')
    return dict(radius=float(r.mean()),cosine=float(cos.mean()),radial=float(radial.mean()/16),
                angular=float(angular.mean()/16),mse=float(((x-v)**2).mean()),
                axis=((x-v)**2).mean(0).tolist())


def account():
    # Verify registered results already exist. All of the following is descriptive.
    meta('result')
    x=b.cues()/524288.
    train=b.frames()[:768]/524288.
    bank=data('cal')
    a=data('blind')
    output={}
    for k in TAGS:
        stages={}
        for name,z,u in [('camera',camera(train,k),camera(x,k)),
                         ('hidden',bank[k][:768].astype(float),a[k].reshape(512,-1).astype(float))]:
            stages[name]=apply(u,ridge(z,train))
        for n in [16,32,64,128,256]:
            for i,name in enumerate(('own','direct','chain','joint','wrong')):
                stages[name+str(n)]=a['N'+k+str(n)][:,i].reshape(512,16)
        output[k]={}
        for name,v in stages.items():
            row={}
            for panel,part in [('sphere',slice(128)),('stroke',slice(128,256))]:
                u=x.reshape(2,256,16)[:,part].reshape(-1,16)
                t=v.reshape(2,256,16)[:,part].reshape(-1,16)
                row[panel]=decompose(u,t)
                first,second=np.split(t,2)
                row[panel]['swap_mse']=float(np.mean((first-np.roll(second,8,axis=-1))**2))
            output[k][name]=row
    return output


if __name__=='__main__':
    r=account()
    if not file('accounting.json').exists():
        save('accounting.json',encode(r))
    check(encode(r)==file('accounting.json').read_bytes(),'accounting')
    for k in TAGS:
        print(k,[(label,round(r[k][label]['stroke']['mse'],6)) for label in
                 ('camera','hidden','own32','direct32','own256','direct256')])
