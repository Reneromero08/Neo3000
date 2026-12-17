"""Launch one isolated CatCAS scale capture. Read-only collection is resumable."""
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys
import zlib
from panel import HERE, MODELS, sha, inputs, check

T=Path(os.environ['AGS_LAB_SCRATCH'])
ROOT=HERE.parents[4]
BIN=json.loads((HERE/'build.json').read_bytes())['neo-scale']
MAN=json.loads((HERE/'manifest.json').read_bytes())
EXE='bin/scale-'+BIN[:16]
SSH=['ssh','-o','BatchMode=yes','-o','StrictHostKeyChecking=yes','-o','ConnectTimeout=15',
     '-o','ServerAliveInterval=25','-o','ServerAliveCountMax=6','catcas-ts']
BASE='cd ~neo3000/neo-inference && umask 077 && '
UPLOAD=r"""
import os,pathlib,sys,hashlib,zlib
assert os.getuid()==1000 and os.uname().nodename=='catcas'
p=pathlib.Path(sys.argv[1])
d=zlib.decompress(sys.stdin.buffer.read())
assert hashlib.sha256(d).hexdigest()==sys.argv[2] and not p.is_symlink()
if not p.exists():
 with p.open('xb') as f:
  f.write(d)
  f.flush()
  os.fsync(f.fileno())
  os.fchmod(f.fileno(),0o500 if p.parent.name=='bin' else 0o400)
assert hashlib.sha256(p.read_bytes()).hexdigest()==sys.argv[2]
"""
RUN=r"""
import os,sys,pathlib,hashlib,json,subprocess,time
p=pathlib.Path
assert os.getuid()==1000 and os.uname().nodename=='catcas'
job,exe,worker,m,mode,model,digest,inp,frame=sys.argv[1:]
cg=p('/sys/fs/cgroup')/p('/proc/self/cgroup').read_text().strip().split('::')[-1].lstrip('/')
assert cg.name==job+'.service'
read=lambda k:int((cg/k).read_text())
assert read('memory.max')==9*2**30 and read('memory.swap.max')==0
def hashfile(path):
 assert not p(path).is_symlink()
 with open(path,'rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
assert hashfile(exe)==worker and hashfile(inp)==frame
assert hashfile('models/'+model)==digest
assert int(p('/proc/meminfo').read_text().split('MemAvailable:')[1].split()[0])>14*2**20
name='runs/'+job
with open(name+'.start','xb') as f:f.write(frame.encode())
began=time.monotonic()
with open(inp,'rb') as source,open(name+'.bin','xb') as out,open(name+'.err','xb') as err:
 rc=subprocess.run([exe,m,mode],stdin=source,stdout=out,stderr=err).returncode
 os.fsync(out.fileno())
elapsed=time.monotonic()-began
events=dict((k,int(v)) for k,v in (line.split() for line in (cg/'memory.events').read_text().splitlines()))
info=dict(job=job,elapsed=elapsed,exit=rc,model=digest,inputs=frame,worker=worker,
          mode=mode,peak=read('memory.peak'),swap=read('memory.swap.current'),events=events,
          size=p(name+'.bin').stat().st_size,output=hashfile(name+'.bin'))
with open(name+'.json','x') as f:
 json.dump(info,f,sort_keys=True)
 f.flush()
 os.fsync(f.fileno())
assert not (rc or info['swap'] or events['oom'] or events['oom_kill'])
"""


def upload(path,data,digest):
    check(sha(data)==digest,'local identity')
    cmd=shlex.join(['runuser','-u','neo3000','--','python3','-IB','-c',UPLOAD,path,digest])
    subprocess.run(SSH+[BASE+cmd],input=zlib.compress(data,1),timeout=450,check=True)


def main(action,m,mode):
    check(m in MODELS and mode in ('digits','text'),'selection')
    model,w,digest=MODELS[m]
    job='neo-scale-v1-'+m+'-'+mode
    frame=MAN['frames'][m] if mode=='digits' else MAN['text']
    inp='runs/scale-input-'+frame[:16]
    name='runs/'+job
    if action=='stage':
        upload(EXE,(T/'neo-scale').read_bytes(),BIN)
        upload(inp,inputs(m,mode),frame)
    elif action=='start':
        for p in HERE.iterdir():
            if p.is_file() and p.name in ('PLAN.md','build.py','build.json','panel.py','manifest.json',
                                           'passages.txt','worker.cpp','contact.py'):
                check(subprocess.check_output(['git','show','HEAD:'+str(p.relative_to(ROOT))],cwd=ROOT)
                      ==p.read_bytes(),p.name)
        opts=['PrivateNetwork=yes','NoNewPrivileges=yes','ProtectSystem=strict','PrivateDevices=yes',
              'MemoryMax=9G','MemoryHigh=8G','MemorySwapMax=0','RuntimeMaxSec=6400','Nice=12',
              'IOSchedulingClass=idle','CPUAffinity=0-5','LimitCORE=0','UMask=0077','TasksMax=80']
        args=['systemd-run','--unit='+job,'--collect','--uid=neo3000','--gid=neo3000']+['-p'+k for k in opts]
        cmd='test ! -e '+name+'.start && '+shlex.join(args)+' --working-directory="$PWD" -pReadWritePaths="$PWD/runs" '+shlex.join(
            ['/usr/bin/python3','-IB','-c',RUN,job,EXE,BIN,m,mode,model,digest,inp,frame])
        subprocess.run(SSH+[BASE+cmd],check=True)
    elif action=='collect':
        meta=subprocess.check_output(SSH+[BASE+'cat '+name+'.json'])
        r=json.loads(meta)
        check((r['job'],r['inputs'],r['worker'],r['model'])==(job,frame,BIN,digest),'remote identity')
        out=T/(job+'.bin')
        size=out.stat().st_size if out.exists() else 0
        if size<r['size']:
            with out.open('ab') as f:
                subprocess.run(SSH+[BASE+'tail -c +'+str(size+1)+' '+name+'.bin'],stdout=f,check=True)
                f.flush()
                os.fsync(f.fileno())
        check(sha(out.read_bytes())==r['output'],'remote output')
        receipt=T/(job+'.json')
        if not receipt.exists():
            with receipt.open('xb') as f:f.write(meta)
        check(receipt.read_bytes()==meta,'metadata')
        print(meta.decode())
    else:
        raise ValueError('action')


if __name__=='__main__':
    main(*sys.argv[1:])
