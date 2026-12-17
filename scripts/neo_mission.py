"""Fail closed before deploying the single reviewed CAT_CHAT integration."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
BLOCK = Path('tools/qwen35-small-probe/qtape/holo/block')
TASK = '- [ ] CAT_CHAT / OP188 / Qwen3.5 block 0 / public integration only'
CONTRACT = Path('lab/mission.json')
FILES = [Path(p) for p in ('AGENTS.md', 'TASKS.md', 'lab/MISSION.md', 'scripts/neo_mission.py',
                           'scripts/neo_draw_guard.py', 'src/models/qwen35.cpp')]
FILES += [BLOCK/p for p in ('build_cpu.py','build_guest.py','catcas.py','verify.py','guest.c','math32.h',
                            '../guarded/word.h','../guarded/worker_build.py','../natural/build16.py',
                            '../natural/natural.c','../latent.cpp','../jspace/build_taps.py')]
SSH = ['ssh','-o','BatchMode=yes','-o','ConnectTimeout=10','catcas-ts']


def require(ok, name):
    if not ok:
        raise ValueError(name)


def sha(data):
    return sha256(data).hexdigest()


def committed(p):
    f = ROOT/p
    name = str(f.resolve().relative_to(ROOT))
    raw = f.read_bytes()
    indexed = raw.replace(b'\r\n', b'\n') if name=='src/models/qwen35.cpp' else raw
    require(not f.is_symlink() and indexed==subprocess.check_output(
        ['git','show','HEAD:'+name], cwd=ROOT), 'uncommitted '+name)
    return raw


def validate(contract, files):
    tasks = files[Path('TASKS.md')].decode().splitlines()
    first = next((s for s in tasks if re.match(r'^\s*[-*+]\s+\[ \]',s)),None)
    require(first==TASK and tasks.count(TASK)==1,'STOP. No eligible CAT_CHAT integration')
    require(contract['stage']=='OP188' and contract['mode'] in ('bringup','qualify')
            and contract['claim']=='placement-only','closed or unapproved scope')
    require(contract['sources']=={str(p):sha(files[p]) for p in FILES},'source drift')
    require(contract['controller']==sha(files[BLOCK/'catcas.py']),'controller mismatch')
    require(set(contract['binaries'])=={'guest','native','tail'} and
            len(set(contract['binaries'].values()))==3 and all(
            re.fullmatch('[0-9a-f]{64}',h) for h in contract['binaries'].values()),'binary pins')
    require(all(h.encode() in files[BLOCK/'catcas.py'] for h in contract['binaries'].values()),
            'binary substitution')


LOOP=BLOCK.parent/'loop'
LOOP_TASK='- [ ] CAT_CHAT / OP189 / two full Qwen passes in V16 / placement only'
LOOP_FILES=FILES+[Path('lab/LOOP189.md')]+[LOOP/p for p in (
    'reference.py','build.py','catcas.py','model.h','loop.h','attention.h','guest.c','scalar.c',
    '../block/math32.h')]


def validate_loop(c, files, arm):
    require(c['stage']=='OP189' and c['mode'] in ('bringup','qualify') and
            c['claim']=='placement-only' and c['layers']==24 and c['passes']==2,'scope')
    tasks=files[Path('TASKS.md')].decode().splitlines()
    require(next((s for s in tasks if re.match(r'^\s*[-*+]\s+\[ \]',s)),None)==LOOP_TASK
            and tasks.count(LOOP_TASK)==1,'wrong cursor')
    require(c['sources']=={str(p):sha(files[p]) for p in LOOP_FILES},'loop source drift')
    source=files[LOOP/'catcas.py']
    require(c['controller']==sha(source) and set(c['binaries'])=={'native','scalar','guest'}
            and all(re.fullmatch('[0-9a-f]{64}',h) and (k+"='"+h+"'").encode() in source
                    for k,h in c['binaries'].items()),'unreviewed artifact')
    require(arm=='live' or (c['mode']=='qualify' and arm in ('keys','recurrent','feedback','rescue')),
            'unapproved intervention')


def preflight(arm="live"):
    raw = committed(CONTRACT)
    contract = json.loads(raw)
    require(isinstance(contract, dict), 'mission contract')
    require(contract['mode'] != 'closed',
            'STOP. Mission closed. No automatic successor. '
            'CAT_CHAT review only. OP190 closed. A single coordinate suffices on public cases. '
            'See lab/MISSION.md#next-architecture-review.')
    require(contract['stage'] == 'OP195', 'OP195 required')
    require(contract['mode'] == 'qualify' and contract['arm'] == arm == 'live',
            'OP195 live qualification required')
    require(set(contract) == {'stage','mode','arm','controller','binaries','sources'},
            'mission keys')
    live = Path('tools/qwen35-small-probe/qtape/holo/catinf/live.py')
    require(set(contract['binaries']) == {'guest','native'}, 'binary manifest')
    require(contract['binaries']['native'] ==
            '22cd74aa1dd95d5bfba78bf91d8b301ed7c6de42650e3e594754b239729d8d64',
            'native pin')
    sources = contract['sources']
    required = {'TASKS.md','scripts/neo_mission.py','lab/MISSION.md',
                'lab/neo-loop-189-live.json',str(live)}
    require(isinstance(sources, dict) and required <= set(sources), 'source manifest')
    require('scripts/neo_draw_guard.py' not in sources, 'hook source')
    for name, pin in sources.items():
        require(sha(committed(Path(name))) == pin, 'source drift '+str(name))
    require(sha(committed(live)) == contract['controller'], 'controller drift')
    import ast
    guard_src = committed(Path('scripts/neo_draw_guard.py'))
    subprocess.run([sys.executable,'-IB','scripts/neo_draw_guard.py','--status'],
                   cwd=ROOT,check=True)
    guard_pin = next(
        n.value for n in ast.parse(guard_src.decode('utf-8')).body
        if (isinstance(n, ast.Assign)
            and any(isinstance(t, ast.Name) and t.id == 'PIN' for t in n.targets))
        or (isinstance(n, ast.AnnAssign)
            and isinstance(n.target, ast.Name) and n.target.id == 'PIN'))
    require(ast.literal_eval(guard_pin) == sha(raw), 'manifest pin')
    return contract, raw


def launch(contract, raw, paths, arm):
    require(arm == 'live', 'live arm required')
    require(len(paths) == 1, 'one guest binary required')
    guest = paths[0].read_bytes()
    require(sha(guest) == contract['binaries']['guest'], 'build drift')
    live = Path('tools/qwen35-small-probe/qtape/holo/catinf/live.py')
    artifacts = {'guest': guest, 'controller': committed(live), 'contract': raw}
    require(sha(artifacts['controller']) == contract['controller'], 'controller drift')
    for k, b in artifacts.items():
        pin = sha(b)
        target = 'bin/g-l195'+k+'-'+pin[:14]
        mode = '0o500' if k in ('native', 'scalar') else '0o400'
        code = f"""import sys,hashlib,os,pathlib
os.chdir("/home/neo3000/neo-inference")
p=pathlib.Path("{target}")
b=sys.stdin.buffer.read()
assert not p.is_symlink() and not os.path.lexists(p), "target exists"
assert hashlib.sha256(b).hexdigest()=="{pin}"
os.umask(0o277)
with p.open("xb") as f: f.write(b)
p.chmod({mode})
assert p.read_bytes()==b"""
        subprocess.run([*SSH, "runuser -u neo3000 -- python3 -IB -c '"+code+"'"],
                       input=b, check=True)
    require(preflight(arm)[1] == raw, 'contract changed')
    properties = ('User=neo3000 WorkingDirectory=/home/neo3000/neo-inference CPUAffinity=0-5 '
                  'Nice=12 IOSchedulingClass=idle MemoryMax=8G MemoryHigh=6G MemorySwapMax=0 '
                  'TasksMax=48 NoNewPrivileges=yes PrivateNetwork=yes PrivateDevices=yes '
                  'ProtectSystem=strict ReadWritePaths=/home/neo3000/neo-inference/runs RuntimeMaxSec=2450')
    subprocess.run([*SSH, 'systemd-run', '--quiet', '--wait', '--pipe',
                    '--unit=neo-catcas-l195-'+arm+'-'+sha(raw)[:14],
                    *('--property='+p for p in properties.split()),
                    '--setenv=OPENBLAS_NUM_THREADS=1', '--setenv=OMP_NUM_THREADS=1',
                    '/usr/bin/python3', '-IB',
                    'bin/g-l195controller-'+contract['controller'][:14],
                    contract['mode'], sha(raw), arm], check=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['status','launch'])
    parser.add_argument('paths', type=Path, nargs='*', help='one OP195 guest ELF for launch')
    parser.add_argument('--arm',default='live')
    args=parser.parse_args()
    try:
        c,data=preflight(args.arm)
        print(c['stage'],c['mode'],sha(data),flush=True)
        if args.action=='launch':
            launch(c,data,args.paths,args.arm)
    except (OSError,KeyError,ValueError,subprocess.CalledProcessError) as exc:
        sys.exit('Blocked. '+str(exc))
