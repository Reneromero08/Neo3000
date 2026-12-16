"""CatCAS launcher and offline verifier. Each child touches its own simulated tape."""
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
import time

HERE=Path(__file__).resolve().parent
BINARY='47ca65c3a895bdd75166a2e3e6179267eb15165551b7b4b765fb725434a9c1a9'


def check(c):
    if not c:
        raise ValueError('publication guard')


def sha(p):
    return sha256(p.read_bytes()).hexdigest()


def expected():
    # Count starts, each intervening single store, and the completion.
    costs=[64,64]+[2+4*(int(i!=15)+int(j!=15))+62*f
                    for i in range(16) for j in range(16) for f in (0,1)]
    total=17*sum(1+k for k in costs)
    prior=17*(len(costs)-1)
    done=17*len(costs)
    return [dict(worker=i,clean=j,prior=prior,blocked=total-prior-done,
                 committed=done,returns=total*2) for i in range(6) for j in range(1+(i==0))]


def run(binary,pin):
    b=Path(binary)
    check(not b.is_symlink() and sha(b)==BINARY and sha(Path(__file__))==pin)
    start=time.monotonic()
    jobs=[]
    for i in range(6):
        os.sched_setaffinity(0,{i})
        check(os.sched_getaffinity(0)=={i})
        jobs.append(subprocess.Popen([binary,str(i)],stdout=subprocess.PIPE))
    rows=[json.loads(l) for j in jobs for l in j.stdout]
    check([j.wait() for j in jobs]==[0]*6)
    print(json.dumps(dict(driver=pin,binary=BINARY,rows=rows,elapsed=time.monotonic()-start)))
    check(rows==expected())


def replay(sanitized):
    rows=[json.loads(l) for i in range(6)
          for l in subprocess.check_output([sanitized,str(i)]).splitlines()]
    check(rows==expected())


def verify(lines):
    [r]=[json.loads(l) for l in lines if l.startswith('{')]
    check(any('Deactivated successfully.' in l for l in lines))
    check(r['driver']==sha(Path(__file__)) and r['binary']==BINARY and r['rows']==expected())
    return dict(journal=lines,source={name:sha(HERE/name) for name in ('clock.c','publish.c','PUBLISH.md')},
                total={k:sum(a[k] for a in expected()) for k in ('prior','blocked','committed','returns')})


if __name__=='__main__':
    if sys.argv[1:2]==['run']:
        run(*sys.argv[2:])
    else:
        report=HERE.parents[4]/'lab'/'neo-infinity-publish-170.json'
        if sys.argv[1:2]==['record']:
            tmp=Path(sys.argv[2])
            result=verify((tmp/'publish.journal').read_text().splitlines())
            replay(str(tmp/'publish-san'))
            with report.open('x') as f:
                json.dump(result,f,indent=2,sort_keys=True)
                f.write('\n')
        elif sys.argv[1:2]==['replay']:
            replay(sys.argv[2])
        d=json.loads(report.read_text())
        check(verify(d['journal'])==d)
        print(d['total'])
