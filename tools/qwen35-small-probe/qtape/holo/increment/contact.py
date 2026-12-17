"""Content-addressed CatCAS launch. No automatic retry of a consumed capture."""
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys
import zipfile
import numpy as np

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[4]
LAB=ROOT/'lab'
PUBLIC=LAB/'neo-increment-v1.json'
WEIGHT='53aa51172d142c89d9012cce15ae4d6cc0ca6895895114379cacb4fab128d9db'
SSH=['ssh','-o','BatchMode=yes','-o','StrictHostKeyChecking=yes','-o','ConnectTimeout=12','catcas-ts']
BASE='cd ~neo3000/neo-inference && umask 077 && '
FILES={'attention.py':HERE/'attention.py','patch.py':HERE/'patch.py','evaluate.py':HERE/'evaluate.py',
       '__main__.py':HERE/'run.py','minilm.py':HERE.parent/'minilm.py','neural.py':HERE.parent/'jspace/neural.py'}


def check(ok,why):
    if not ok:
        raise ValueError(why)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def package():
    buf=io.BytesIO()
    with zipfile.ZipFile(buf,'w',compression=zipfile.ZIP_STORED) as z:
        for key,path in FILES.items():
            z.writestr(zipfile.ZipInfo(key),path.read_bytes())
    return buf.getvalue()


def panel():
    path=HERE.parent/'scale'
    check(sha((path/'panel.py').read_bytes())=='19525f5cc76041977376b02395f93aa01ac44ad5c4509290b90ca8327f920af0','sampler')
    sys.path.insert(0,str(path))
    import panel as p
    _,y,ix=p.data()
    check(sha(np.stack([ix,y]).astype('<i4').tobytes())==json.loads((path/'manifest.json').read_bytes())['key'],'key')
    with gzip.open(os.environ['DIGITS']) as f:
        x=np.loadtxt(f,delimiter=',')[ix,:64]
    check(np.array_equal(x,x.astype('u1')),'pixels')
    return x.astype('u1').tobytes()+y.astype('u1').tobytes()


def manifest():
    return dict(weights=WEIGHT,worker=sha(package()),panel=sha(panel()),
                files={k:sha(p.read_bytes()) for k,p in FILES.items()},
                plan=sha((HERE/'PLAN.md').read_bytes()))


UPLOAD="""
import hashlib,os,pathlib,sys
assert os.getuid()==1000 and os.uname().nodename=='catcas'
p=pathlib.Path(sys.argv[1])
data=sys.stdin.buffer.read()
assert hashlib.sha256(data).hexdigest()==sys.argv[2] and not p.is_symlink()
if not p.exists():
 with p.open('xb') as f:
  f.write(data)
  f.flush()
  os.fsync(f.fileno())
  os.fchmod(f.fileno(),0o400)
assert p.read_bytes()==data
"""
VERIFY="""
import hashlib,os,pathlib,sys
assert os.getuid()==1000 and os.uname().nodename=='catcas'
p=pathlib.Path(sys.argv[1])
assert not p.is_symlink() and hashlib.sha256(p.read_bytes()).hexdigest()==sys.argv[2]
os.execv(sys.executable,[sys.executable,'-IB',str(p),*sys.argv[3:]])
"""


def start():
    frozen=json.loads((HERE/'manifest.json').read_bytes())
    check(frozen==manifest() and not PUBLIC.exists(),'identity or consumed')
    for f in [*FILES.values(),HERE/'PLAN.md',HERE/'manifest.json',HERE/'contact.py']:
        check(subprocess.check_output(['git','show','HEAD:'+str(f.relative_to(ROOT))],cwd=ROOT)==f.read_bytes(),str(f))
    worker='bin/increment-'+frozen['worker'][:16]+'.pyz'
    inp='runs/increment-input-'+frozen['panel'][:16]
    for name,data in [(worker,package()),(inp,panel())]:
        cmd=shlex.join(['runuser','-u','neo3000','--','python3','-IB','-c',UPLOAD,name,sha(data)])
        subprocess.run(SSH+[BASE+cmd],input=data,check=True)
    opts=['PrivateNetwork=yes','NoNewPrivileges=yes','ProtectSystem=strict','PrivateDevices=yes',
          'MemoryMax=3G','MemorySwapMax=0','RuntimeMaxSec=900','Nice=12','IOSchedulingClass=idle',
          'LimitCORE=0','UMask=0077','TasksMax=24','Environment=OPENBLAS_NUM_THREADS=1',
          'Environment=OMP_NUM_THREADS=1','Environment=MKL_NUM_THREADS=1']
    args=['systemd-run','--unit=neo-increment-v1','--collect','--uid=neo3000','--gid=neo3000']+['-p'+k for k in opts]
    cmd='test ! -e runs/neo-increment-v1.start && '+shlex.join(args)+' --working-directory="$PWD" -pReadWritePaths="$PWD/runs" '+shlex.join(
        ['/usr/bin/python3','-IB','-c',VERIFY,worker,frozen['worker'],inp,frozen['panel']])
    subprocess.run(SSH+[BASE+cmd],check=True)


def collect():
    folder=Path(os.environ['AGS_LAB_SCRATCH'])
    result=subprocess.check_output(SSH+[BASE+'cat runs/neo-increment-v1.json'])
    data=json.loads(result)
    for k in ('worker','panel','weights'):
        check(data[k]==json.loads((HERE/'manifest.json').read_bytes())[k],'identity')
    out=folder/'increment.npz'
    offset=out.stat().st_size if out.exists() else 0
    with out.open('ab') as f:
        subprocess.run(SSH+[BASE+'tail -c +'+str(offset+1)+' runs/neo-increment-v1.npz'],stdout=f,check=True)
        f.flush()
        os.fsync(f.fileno())
    check(sha(out.read_bytes())==data['trace'],'raw trace')
    from run import save
    save(folder/'increment.json',result)


if __name__=='__main__':
    if sys.argv[1:]==['manifest']:
        print(json.dumps(manifest(),sort_keys=True,indent=2))
    elif sys.argv[1:]==['start']:
        start()
    elif sys.argv[1:]==['collect']:
        collect()
    else:
        raise SystemExit('use manifest, start or collect')
