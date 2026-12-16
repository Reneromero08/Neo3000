"""Custodian-side role launcher. Roles run in restricted, disposable CatCAS units."""
import io
import json
import shlex
import subprocess
import sys
from pathlib import Path
from hashlib import sha256
import numpy as np

HERE=Path(__file__).resolve().parent
H=HERE.parent
ROOT=HERE.parents[4]
sys.path.insert(0,str(H/'decision'))
from launch import SSH,send
from study import rev,encode,sha,git
from engine import check

ID='neo-infinity-qual-181'


def file(k):
    return ROOT/'lab'/(ID+'-'+k)


def save(name,data):
    with file(name).open('xb') as f:
        f.write(data)
    check(file(name).read_bytes()==data,'receipt')


def packet(**values):
    buf=io.BytesIO()
    np.savez(buf,**values)
    return buf.getvalue()


def get(role):
    check(role in ('diagnose','encode','predict','recheck'),'role')
    for ext in ('.json','.npz'):
        k=role+ext
        b=subprocess.check_output(SSH+['cd ~neo3000/neo-inference && cat relay/'+ID+'-'+k])
        if ext=='.json':
            meta=json.loads(b)
            r=meta['resources']
            check(meta['id']==ID+'-'+role and r['oom']==r['swap']==0 and all(
                int(r['memory_events'][key])==0 for key in ('high','max','oom','oom_kill')),'resources')
        else:
            check(sha(b)==meta['arrays_sha'],'array')
        if not file(k).exists():
            save(k,b)
        check(file(k).read_bytes()==b,'mutation')
    return meta


def run(role,body,modules,deny=()):
    check(role in ('diagnose','encode','predict','recheck','pilot') and not file(role+'.json').exists(),'stage')
    revision=rev()
    for p in [HERE/'launch181.py',*modules]:
        check(not p.is_symlink() and git('show',revision+':'+str(p.resolve().relative_to(ROOT)))==p.read_bytes(),'code')
    ids=[send('q181',p.read_bytes()) for p in modules]
    h=send('batch',body)
    opts=['PrivateNetwork=yes','NoNewPrivileges=yes','ProtectSystem=strict','PrivateDevices=yes',
          'MemoryMax=8G','MemoryHigh=6G','MemorySwapMax=0','RuntimeMaxSec=2400','Nice=12',
          'IOSchedulingClass=idle','CPUAffinity=0-5','LimitCORE=0','UMask=0077','TasksMax=80']
    args=['systemd-run','--unit=neo-catcas-q38-n181-'+role,'--wait','--collect',
          '--uid=neo3000','--gid=neo3000','--setenv=OPENBLAS_NUM_THREADS=1',
          '--setenv=OMP_NUM_THREADS=1']+['-p'+v for v in opts]
    cmd=shlex.join(args)+' --working-directory="$PWD" -p"ReadWritePaths=$PWD/runs $PWD/relay" '
    if role=='encode':
        check(not deny,'sender masks')
        for name in ('neo-janchors-20261215-fit.npz','neo-janchors-20261215.npz'):
            cmd+='-p"InaccessiblePaths=$PWD/relay/'+name+'" '
    for key in deny:
        check(len(key)==64 and set(key)<=set('0123456789abcdef'),'mask')
        cmd+='-p"InaccessiblePaths=$PWD/bin/g-batch-'+key[:14]+'" '
    cmd+=shlex.join(['/usr/bin/python3','-B','-u','bin/g-q181-'+ids[0][:14],role,revision,h,*ids,*deny])
    subprocess.run(SSH+['cd ~neo3000/neo-inference && '+cmd],check=True)
    if role!='pilot':
        meta=get(role)
        check(meta['revision']==revision and meta['controller']==ids[0] and meta['packet']==h,'binding')


def old():
    sys.path.insert(0,str(H/'causal180'))
    import trial as t
    for k,digest in t.load('results.json')['files'].items():
        check(sha(t.path(k).read_bytes())==digest,k)
    return t


if __name__=='__main__':
    t=old()
    run('diagnose',packet(x=t.cues(),J=t.arrays('encode')['J'],axes=t.late()[0]),[HERE/'capture.py'])
