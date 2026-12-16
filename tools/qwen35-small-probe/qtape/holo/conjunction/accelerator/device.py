"""Single-use CatCAS service. Verify process-local NVK and guard host headroom."""
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
import time

NAME='neo-infinity-device-175'
VK={'libvulkan_nouveau.so':'e76a82468e2d8f90018c6dba860b9075cfe4f0dc3612aeb1dc3eb9f72cf9657d',
    'libdisplay-info.so.2':'8c996e9b357a4aa84de151c529e2eaa134feb65d5bf2eed870bd10b39a31815d',
    'nvk-26.1.6.json':'c5928e200b60ff90b250e2c5e05b7faf3d7afc279b98f047aebf55035dc43b0d'}


def need(ok,key):
    if not ok:
        raise ValueError(key)


def pin(k,h):
    p=Path('bin')/k
    need(len(h)==64 and p.is_file() and not p.is_symlink() and sha256(p.read_bytes()).hexdigest()==h,k)
    return p


def write(f,obj):
    with f.open('xb') as out:
        out.write((json.dumps(obj,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode())
        out.flush()
        os.fsync(out.fileno())
    need(json.loads(f.read_bytes())==obj,'readback')


def run(tag,exe,code,spv,data,rev):
    t0=time.monotonic()
    test=data=='check'
    need((tag.startswith('fixture') if test else tag=='audit') and tag.isalnum() and len(rev)==40,'role')
    name=NAME+'-'+tag
    root=Path('relay')/name
    group=Path('/proc/self/cgroup').read_text().strip()
    need(os.getuid()==1000 and os.uname().nodename=='catcas' and os.getpriority(os.PRIO_PROCESS,0)>=10
         and os.sched_getaffinity(0)==set(range(6)) and group=='0::/system.slice/neo-catcas-q38-n175-'+tag+'.service','unit')
    cg=Path('/sys/fs/cgroup'+group[3:])
    def number(k):
        return int((cg/k).read_text())
    def cpu():
        return int(dict(v.split() for v in (cg/'cpu.stat').read_text().splitlines())['usage_usec'])*1.e-6
    def available():
        return 1024*int(Path('/proc/meminfo').read_text().split('MemAvailable:')[1].split()[0])
    need([number(k) for k in ('memory.high','memory.max','memory.swap.max')]==[21<<30,23<<30,0],'limits')
    floor=available()
    need(floor>27<<30 and Path('/dev/dri/renderD128').is_char_device(),'room')
    for k,v in VK.items():
        pin(k,v)
    def pick(n,h):
        return pin('g-d175'+n+'-'+h[:14],h)
    need(pick('guard',code).resolve()==Path(__file__).resolve(),'guard')
    worker=pick('exe',exe)
    shader=pick('spv',spv)
    payload='check' if test else str(pick('input',data))
    bind=dict(id=name,exe=exe,guard=code,shader=spv,data=data,driver=VK,rev=rev)
    write(root.with_suffix('.start'),bind)
    env=dict(os.environ,LD_LIBRARY_PATH=str(Path('bin').resolve()),MESA_SHADER_CACHE_DISABLE='true',
             VK_DRIVER_FILES=str(Path('bin/nvk-26.1.6.json').resolve()))
    with subprocess.Popen([str(worker),str(shader),payload],stdout=subprocess.PIPE,env=env) as child:
        try:
            while True:
                try:
                    b=child.communicate(timeout=1)[0]
                    break
                except subprocess.TimeoutExpired:
                    floor=min(floor,available())
                    need(floor>7<<30 and number('memory.current')<21<<30,'pressure')
                    for i,m in enumerate((67000,81000)):
                        need(0<int(Path('/sys/class/hwmon/hwmon%d/temp1_input'%i).read_text())<m,'heat')
            need(child.returncode==0,'worker')
        finally:
            if child.poll() is None:
                child.terminate()
    stats=dict(available_min=floor,peak=number('memory.peak'),swap=number('memory.swap.peak'),
               elapsed=time.monotonic()-t0,cpu_seconds=cpu(),
               events={k:int(v) for k,v in (line.split() for line in (cg/'memory.events').read_text().splitlines())})
    need(stats['swap']==0 and not any(stats['events'].values()),'memory events')
    result=root.with_suffix('.json')
    write(result,dict(**bind,resource=stats,observation=json.loads(b)))
    print('sealed',name,sha256(result.read_bytes()).hexdigest(),flush=True)


if __name__=='__main__':
    run(*sys.argv[1:])
