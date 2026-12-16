"""Record CatCAS serial output once. Replay the open arithmetic on any host."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import packet

REPORT=packet.LAB/'neo-infinity-168-clock.json'
HERE=Path(__file__).resolve().parent


def sha(b):
    return hashlib.sha256(b).hexdigest()


def check(x):
    if not x:
        raise ValueError('Horizon 168 mismatch')


def stable(record):
    return dict(record,runs={k:{i:j for i,j in z.items() if i!='cpu_seconds'}
                             for k,z in record['runs'].items()})


def parse(lines,job):
    [result]=[json.loads(z) for z in lines if z.startswith('{')]
    check(any('Deactivated successfully.' in l for l in lines))
    check(any('Started neo-catcas-q38-n168-'+job+'.service' in l for l in lines))
    return result


def verify(d):
    b=packet.packet()
    check(d['packet']==sha(b))
    check(d['source']=={x:sha((HERE/x).read_bytes()) for x in ('clock.c','packet.py','reference.py')})
    j=d['journal']
    ref=parse(j['reference'],'reference')
    c=parse(j['clock'],'clock')
    check(sha(b[:-100])==ref['pairs'])
    check(d['binary'][:14] in str(j['clock']) and d['packet'][:14] in str(j['clock']))
    check(d['source']['reference.py'][:14] in str(j['reference']))
    check(set(ref['prefix'])=={'1','256','4096','65536','1048576'})
    check(set(c['runs'])=={'clean','occupied','zero','ones'})
    for r in c['runs'].values():
        check(r['prefix']==ref['prefix'] and r['zero']==ref['zero'])
        check(r['checked']==1048576 and r['returns']==2 and r['negation'] is True)
        check(r['stores']==c['runs']['clean']['stores'] and r['cpu_seconds']>0)
    check(c['interruptions']==[324]*3 and c['truth_table']==65536*256)
    check(sha(json.dumps(stable(c),sort_keys=True).encode())==d['sanitized'])
    return c


def record(tmp):
    j={k:(tmp/(k+'.journal')).read_text().splitlines() for k in ('reference','clock')}
    candidate=json.loads((tmp/'replay168').read_bytes())
    d=dict(journal=j,source={x:sha((HERE/x).read_bytes()) for x in ('clock.c','packet.py','reference.py')},
           packet=sha((tmp/'inputs').read_bytes()),binary=sha((tmp/'clock').read_bytes()),
           stack=next(tmp.glob('clock*.su')).read_text().splitlines(),
           sanitized=sha(json.dumps(stable(candidate),sort_keys=True).encode()))
    verify(d)
    with REPORT.open('x') as f:
        json.dump(d,f,indent=2,sort_keys=True)
        f.write('\n')


if __name__=='__main__':
    if len(sys.argv)==3 and sys.argv[1]=='record':
        record(Path(sys.argv[2]))
    d=json.loads(REPORT.read_bytes())
    c=verify(d)
    if len(sys.argv)==4 and sys.argv[1]=='replay':
        check(Path(sys.argv[3]).read_bytes()==packet.packet())
        check(stable(json.loads(subprocess.check_output(sys.argv[2:])))==stable(c))
    print('verified',c['runs']['occupied'], c['interruptions'])
