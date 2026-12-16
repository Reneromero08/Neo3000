"""Operator-side transport. Only public operands and content-addressed code go out."""
from pathlib import Path
import shlex
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'decision'))
from launch import SSH, send

FILES = ['driver.py','../decision/engine.py','../decision/loans.py','channel.py']


def run(role,rev,packet,block):
    if role not in ('encode','read','pilot') or len(rev)!=40:
        raise ValueError('invocation')
    ids = [send(k,(HERE/f).read_bytes()) for k,f in zip(('decide','algebra','loans','feral'),FILES)]
    h = send('batch',packet)
    opts = ['PrivateNetwork=yes','NoNewPrivileges=yes','ProtectSystem=strict',
            'PrivateDevices=yes','MemoryMax=8G','MemoryHigh=6G','MemorySwapMax=0',
            'RuntimeMaxSec=900','Nice=12','IOSchedulingClass=idle','CPUAffinity=0-5',
            'LimitCORE=0','UMask=0077','TasksMax=80']
    args = ['systemd-run','--unit=neo-catcas-q38-n178-'+role,'--wait','--collect',
            '--uid=neo3000','--gid=neo3000','--setenv=OPENBLAS_NUM_THREADS=1',
            '--setenv=OMP_NUM_THREADS=1'] + ['-p'+opt for opt in opts]
    command = shlex.join(args)+ ' --working-directory="$PWD" -p"ReadWritePaths=$PWD/runs $PWD/relay" '
    if role!='encode':
        if len(block)!=64 or set(block)-set('0123456789abcdef'):
            raise ValueError('mask')
        command += '-p"InaccessiblePaths=$PWD/bin/g-batch-'+block[:14]+'" '
    command += shlex.join(['/usr/bin/python3','-B','-u','bin/g-decide-'+ids[0][:14],
                            role,*ids,h,rev,block])
    subprocess.run(SSH+['cd ~neo3000/neo-inference && '+command],check=True)
