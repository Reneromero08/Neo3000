"""One approved OP190 panel. Native evidence gates every blind execution."""
import json
from pathlib import Path
import re
import subprocess

from neo_mission import LOOP_FILES, LOOP, SSH, require, sha, preflight, committed
from neo_draw_guard import REVISION

DIR=LOOP.parent/'revision'
FILES=LOOP_FILES+[Path('lab/REVISION190.md'),Path('scripts/neo_op190.py')]+[
    DIR/p for p in ('build.py','policy.py','catcas.py','guest.c')]
SEED='38025157e2b4d7013f7287f804594275b3c8ec44de18c6173ee9199ed161bec0'
GUEST='eed83db1c6c23cc169f230280442b5495ac2771b839b84efcf5f2d70fb0ee3cf'


def manifest(read,mode='native'):
    files={str(p):sha(read(p)) for p in FILES}
    return dict(stage='OP190',claim='bounded-policy',mode=mode,seed=SEED,guest=GUEST,
                controller=files[str(DIR/'catcas.py')],policy=files[str(DIR/'policy.py')],sources=files)


def validate(c,arm):
    tasks=committed(Path('TASKS.md')).decode().splitlines()
    require(next(s for s in tasks if re.match(r'^\s*[-*+]\s+\[ \]',s))==REVISION
            and tasks.count(REVISION)==1,'wrong cursor')
    native=manifest(committed)
    if c['mode']=='native':
        require(c==native and arm in ('native','live'),'native scope')
    else:
        q=committed(Path('lab/op190-native.json'))
        record=json.loads(q)
        require(c==dict(native,mode='blind',qualification=sha(q))
                and record['contract']==sha((json.dumps(native,sort_keys=True)+'\n').encode())
                and record['pick'] in ('isolated','supervised')
                and record['public'][record['pick']]['eligible']
                and arm in ['live','cpu']+[str(i) for i in range(11)],'blind scope')


def launch(c, raw, paths, arm):
    require(arm!='live' and len(paths)==int(c['mode']=='blind'),'explicit arm and guest')
    artifacts=dict(controller=committed(DIR/'catcas.py'),policy=committed(DIR/'policy.py'),contract=raw)
    if paths:
        artifacts['guest']=paths[0].read_bytes()
        require(sha(artifacts['guest'])==GUEST,'wrong guest')
    for k,b in artifacts.items():
        pin = sha(b)
        target = 'bin/g-r190'+k+'-'+pin[:14]
        mode = '0o500' if k in ('native','scalar') else '0o400'
        probe = ('runuser -u neo3000 -- sha256sum /home/neo3000/neo-inference/'+target)
        existing = subprocess.run([*SSH,probe],capture_output=True)
        if existing.returncode==0 and existing.stdout.split()[:1]==[pin.encode()]:
            continue
        code = f"""import sys,hashlib,os,pathlib
os.chdir("/home/neo3000/neo-inference")
p=pathlib.Path("{target}")
b=sys.stdin.buffer.read()
assert not p.is_symlink() and hashlib.sha256(b).hexdigest()=="{pin}"
os.umask(0o277)
if not p.exists():
    with p.open("xb") as f: f.write(b)
    p.chmod({mode})
assert p.read_bytes()==b"""
        subprocess.run([*SSH, "runuser -u neo3000 -- python3 -IB -c '"+code+"'"],input=b,check=True)
    require(preflight(arm)[1]==raw,'contract changed')
    properties = ('User=neo3000 WorkingDirectory=/home/neo3000/neo-inference CPUAffinity=0-5 '
                  'Nice=12 IOSchedulingClass=idle MemoryMax=8G MemoryHigh=6G MemorySwapMax=0 '
                  'TasksMax=48 NoNewPrivileges=yes PrivateNetwork=yes PrivateDevices=yes '
                  'ProtectSystem=strict ReadWritePaths=/home/neo3000/neo-inference/runs RuntimeMaxSec=1400')
    subprocess.run([*SSH,'systemd-run','--quiet','--wait','--pipe','--unit=neo-catcas-r190-'+arm+'-'+sha(raw)[:14],
                    *('--property='+p for p in properties.split()),'--setenv=OPENBLAS_NUM_THREADS=1',
                    '--setenv=OMP_NUM_THREADS=1','/usr/bin/python3','-IB',
                    'bin/g-r190controller-'+c['controller'][:14],c['mode'],sha(raw),arm],check=True)
