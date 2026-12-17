"""Operator transport for a single isolated, read-only application-level pilot."""
import gzip, hashlib, json, os, shlex, subprocess, sys
from pathlib import Path
import numpy as np
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[4]
SSH=['ssh','-o','BatchMode=yes','-o','StrictHostKeyChecking=yes','-o','ConnectTimeout=8','catcas-ts']
BASE='cd ~neo3000/neo-inference && umask 077 && '
MODEL='cedf89af31c9041b601fa58303285bc46d99c51baee1b13f5e919626ca526ee5'
sha=lambda data:hashlib.sha256(data).hexdigest()

def panel(digits):
    data=digits.read_bytes()
    if sha(data)!='09f66e6debdee2cd2b5ae59e0d6abbb73fc2b0e0185d2e1957e9ebb51e23aa22':
        raise ValueError('dataset')
    pix=np.loadtxt(gzip.decompress(data).splitlines(),delimiter=',')[139:278,:64]
    mask=np.random.default_rng(1708).choice([-1,1],size=(64,1024))
    x=((pix-5)@mask/2048).astype('<f4')
    if x.shape!=(139,1024) or len(np.unique(x,axis=0))!=139:
        raise ValueError('panel')
    return x.tobytes()

UPLOAD="""import hashlib,sys,os,pathlib
assert os.getuid()==1000
h=sys.argv[1]
p=pathlib.Path('bin/neo-park-'+h[:16])
data=sys.stdin.buffer.read()
assert hashlib.sha256(data).hexdigest()==h and not p.is_symlink()
if not p.exists():
 with p.open('xb') as f:
  f.write(data)
  f.flush()
  os.fsync(f.fileno())
  os.fchmod(f.fileno(),0o500)
assert p.read_bytes()==data and p.stat().st_mode & 0o777 == 0o500
"""
RUN="""import sys,os,hashlib,json,pathlib,subprocess
p=pathlib.Path
assert os.uname().nodename=='catcas' and os.getuid()==1000
cg=p('/sys/fs/cgroup')/p('/proc/self/cgroup').read_text().strip().split('::')[-1].lstrip('/')
assert cg.name=='neo-catcas-parking-position.service'
read=lambda k:int((cg/k).read_text())
assert read('memory.max')==5*2**30 and read('memory.swap.max')==0
assert int(p('/proc/meminfo').read_text().split('MemAvailable:')[1].split()[0])>10*2**20
h,model,inputs=sys.argv[1:]
exe=p('bin/neo-park-'+h[:16])
for name,expect in ((exe,h),(p('models/Qwen3.5-0.8B-BF16.gguf'),model)):
 assert not name.is_symlink()
 with name.open('rb') as f:
  assert hashlib.file_digest(f,'sha256').hexdigest()==expect
data=sys.stdin.buffer.read()
assert hashlib.sha256(data).hexdigest()==inputs
r=subprocess.run([str(exe),'dense'],input=data)
events=dict((k,int(v)) for k,v in (line.split() for line in (cg/'memory.events').read_text().splitlines()))
print(json.dumps(dict(exit=r.returncode,peak=read('memory.peak'),events=events,swap=read('memory.swap.current'),model=model,worker=h,inputs=inputs),sort_keys=True))
assert not (r.returncode or events['oom'] or events['oom_kill'] or read('memory.swap.current'))
"""

def main(digits):
    tmp=Path(os.environ['AGS_LAB_SCRATCH'])
    if (ROOT/'lab/neo-parking-position.txt').exists(): raise ValueError('consumed')
    for name in ('build.py','contact.py','pack.h','probe.inc','PLAN.md','build.json'):
        f=HERE/name
        if subprocess.check_output(['git','show','HEAD:'+str(f.relative_to(ROOT))],cwd=ROOT)!=f.read_bytes():
            raise ValueError(name)
    data=panel(digits)
    raw=(tmp/'parking-position').read_bytes()
    h=sha(raw)
    frozen=json.loads((HERE/'build.json').read_bytes())
    if h!=frozen['parking-position'] or sha(data)!=frozen['inputs']: raise ValueError('identity')
    args=['runuser','-u','neo3000','--','python3','-IB','-c',UPLOAD,h]
    subprocess.run(SSH+[BASE+shlex.join(args)],input=raw,check=True)
    opts=['PrivateNetwork=yes','NoNewPrivileges=yes','ProtectSystem=strict','PrivateDevices=yes',
          'MemoryMax=5G','MemoryHigh=4G','MemorySwapMax=0','RuntimeMaxSec=360','Nice=12',
          'IOSchedulingClass=idle','CPUAffinity=0-5','LimitCORE=0','UMask=0077','TasksMax=80']
    args=['systemd-run','--unit=neo-catcas-parking-position','--wait','--collect','--pipe','--quiet',
          '--uid=neo3000','--gid=neo3000']+['-p'+k for k in opts]
    command=BASE+shlex.join(args)+' --working-directory="$PWD" '+shlex.join(
        ['/usr/bin/python3','-IB','-c',RUN,h,MODEL,sha(data)])
    with (tmp/'position.txt').open('xb') as f:
        result=subprocess.run(SSH+[command],input=data,stdout=f,timeout=390)
        f.flush()
        os.fsync(f.fileno())
    if result.returncode: raise RuntimeError('CatCAS job failed')

if __name__=='__main__' and sys.argv[1:2]==['--public']:
    main(Path(sys.argv[2]))
