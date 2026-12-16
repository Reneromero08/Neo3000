"""Operator-side transport. Only public operands and content-addressed code go out."""
from pathlib import Path
import hashlib
import os
import shlex
import subprocess
import sys

HERE = Path(__file__).resolve().parent
FILES = ['catcas176.py','engine.py','loans.py']
SSH = ['ssh','-o','BatchMode=yes','-o','StrictHostKeyChecking=yes',
       '-o','ConnectTimeout=10','catcas-ts']
UPLOAD = """import os,sys,hashlib,pathlib
assert os.getuid()==1000
p=pathlib.Path(sys.argv[1])
data=sys.stdin.buffer.read()
assert hashlib.sha256(data).hexdigest()==sys.argv[2] and not p.is_symlink()
if not p.exists():
    with p.open('xb') as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
assert p.read_bytes()==data
"""


def send(prefix,raw):
    h = hashlib.sha256(raw).hexdigest()
    args = ['runuser','-u','neo3000','--','python3','-B','-c',UPLOAD,
            'bin/g-'+prefix+'-'+h[:14],h]
    subprocess.run(SSH+['cd ~neo3000/neo-inference && umask 077 && '+shlex.join(args)],
                   input=raw,check=True)
    return h


def run(role,rev,packet=None):
    if role not in ('first','paid','pilot') or len(rev)!=40:
        raise ValueError('invocation')
    ids = [send(k,(HERE/f).read_bytes()) for k,f in zip(('decide','algebra','loans'),FILES)]
    h = send('batch',packet) if role!='pilot' else 'pilot'
    opts = ['PrivateNetwork=yes','NoNewPrivileges=yes','ProtectSystem=strict',
            'PrivateDevices=yes','MemoryMax=8G','MemoryHigh=6G','MemorySwapMax=0',
            'RuntimeMaxSec=900','Nice=12','IOSchedulingClass=idle','CPUAffinity=0-5',
            'LimitCORE=0','UMask=0077','TasksMax=80']
    args = ['systemd-run','--unit=neo-catcas-q38-n176-'+role,'--wait','--collect',
            '--uid=neo3000','--gid=neo3000','--setenv=OPENBLAS_NUM_THREADS=1',
            '--setenv=OMP_NUM_THREADS=1'] + ['-p'+opt for opt in opts]
    command = shlex.join(args)+ ' --working-directory="$PWD" -p"ReadWritePaths=$PWD/runs $PWD/relay" '
    command += shlex.join(['/usr/bin/python3','-B','-u','bin/g-decide-'+ids[0][:14],
                            role,*ids,h,rev])
    subprocess.run(SSH+['cd ~neo3000/neo-inference && '+command],check=True)


if __name__=='__main__' and sys.argv[1:]==['pilot']:
    run('pilot',subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip())
