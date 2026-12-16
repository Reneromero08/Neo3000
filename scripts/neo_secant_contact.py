"""Operator transport for one public panel. Use a fresh managed payload."""
import os
from pathlib import Path
import shlex
import subprocess
import sys


def main():
    root = Path(__file__).resolve().parents[1]
    if (root/'lab/neo-secant-v1.bin').exists():
        raise RuntimeError('panel already consumed')
    paths = ['scripts/neo_secant.py', 'scripts/neo_secant_contact.py', 'lab/SECANT_PLAN.md']
    for p in paths:
        if subprocess.check_output(['git', 'show', 'HEAD:'+p], cwd=root) != (root/p).read_bytes():
            raise RuntimeError('plan differs from Git')
    code = (root/paths[0]).read_text()
    opts = ['PrivateNetwork=yes', 'NoNewPrivileges=yes', 'ProtectSystem=strict',
            'PrivateDevices=yes', 'MemoryMax=5G', 'MemoryHigh=4G', 'MemorySwapMax=0',
            'RuntimeMaxSec=300', 'Nice=12', 'IOSchedulingClass=idle', 'CPUAffinity=0-5',
            'LimitCORE=0', 'UMask=0077', 'TasksMax=80']
    args = ['systemd-run','--unit=neo-catcas-secant-v1','--wait','--collect','--pipe',
            '--quiet','--uid=neo3000','--gid=neo3000','--setenv=OPENBLAS_NUM_THREADS=1',
            '--setenv=OMP_NUM_THREADS=1'] + ['-p'+s for s in opts]
    payload = ['/usr/bin/python3','-B','-c',code, 'catcas-public-v1']
    cmd = ('cd ~neo3000/neo-inference && ' + shlex.join(args) +
           ' --working-directory="$PWD" ' + shlex.join(payload))
    target = Path(os.environ['AGS_LAB_SCRATCH']) / 'neo-secant-v1.bin'
    with target.open('xb') as f:
        result = subprocess.run(['ssh','-o','BatchMode=yes','-o','StrictHostKeyChecking=yes',
                                 '-o','ConnectTimeout=10','catcas-ts',cmd],
                                stdin=subprocess.DEVNULL, stdout=f, timeout=340)
        f.flush()
        os.fsync(f.fileno())
    if result.returncode:
        raise RuntimeError('CatCAS exited '+str(result.returncode))
    print('received', target.stat().st_size, 'bytes')


if __name__ == '__main__' and sys.argv[1:] == ['--public-panel']:
    main()
