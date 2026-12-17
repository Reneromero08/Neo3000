"""Execute paired statistics on the completed CatCAS captures, verify locally."""
import json
from pathlib import Path
import shlex
import subprocess

from contact import SSH,BASE,T,MAN,upload
from panel import HERE,sha,check,data
import numpy as np

RUN=r"""
import os,pathlib,sys,subprocess,hashlib
assert os.getuid()==1000 and os.uname().nodename=='catcas'
cg=pathlib.Path('/sys/fs/cgroup')/pathlib.Path('/proc/self/cgroup').read_text().strip().split('::')[-1].lstrip('/')
assert int((cg/'memory.max').read_text())==3*2**30 and int((cg/'memory.swap.max').read_text())==0
for i in (1,3):
 assert hashlib.sha256(pathlib.Path(sys.argv[i]).read_bytes()).hexdigest()==sys.argv[i+1]
env=dict(os.environ,OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1')
subprocess.run([sys.executable,'-IB',sys.argv[1],'runs',sys.argv[3]],env=env,check=True)
"""


def main():
    key=T/'scale-key.npz'
    if not key.exists():
        x,y,ix=data()
        with key.open('xb') as f:
            np.savez(f,x=x,y=y,ix=ix)
    with np.load(key,allow_pickle=False) as f:
        check(all(np.array_equal(a,f[k]) for a,k in zip(data(),('x','y','ix'))),'key')
    script=(HERE/'score.py').read_bytes()
    h=sha(script)
    k=sha(key.read_bytes())
    codepath='bin/stats-'+h[:16]
    keypath='runs/scale-key-'+k[:16]
    upload(codepath,script,h)
    upload(keypath,key.read_bytes(),k)
    opts=['PrivateNetwork=yes','NoNewPrivileges=yes','ProtectSystem=strict','PrivateDevices=yes',
          'MemoryMax=3G','MemorySwapMax=0','RuntimeMaxSec=720','Nice=12',
          'IOSchedulingClass=idle','LimitCORE=0','UMask=0077','TasksMax=30']
    args=['systemd-run','--wait','--pipe','--quiet','--collect','--uid=neo3000','--gid=neo3000']+['-p'+k for k in opts]
    cmd=shlex.join(args)+' --working-directory="$PWD" '+shlex.join(
        ['/usr/bin/python3','-IB','-c',RUN,codepath,h,keypath,k])
    result=subprocess.check_output(SSH+[BASE+cmd],timeout=780)
    obj=json.loads(result)
    check(obj['key']==MAN['key'],'evaluation identity')
    path=T/'catcas-stats.json'
    with path.open('xb') as f:f.write(result)
    print(len(result),sha(result))


if __name__=='__main__':
    main()
