"""Fail closed on a stale contract, bad matched pairs, scoring drift or route mismatch."""
from pathlib import Path
import json
import math
import re
import sys

import numpy as np

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[4]
sys.path.insert(0,str(HERE))
import policy as P


def check(value,why):
    if not value:
        raise ValueError(why)


def accounting(record):
    a=record['accounting']
    check(a['max_bytes']==8<<30 and a['high_bytes']==6<<30 and a['peak']<a['max_bytes']
          and a['swap']==a['oom']==0 and int(a['memory_events']['oom_kill'])==0,'limits')


def validate_rows(panel,group):
    weights=np.frombuffer(bytes.fromhex(group['heads']),P.F).reshape(2,1025)
    check(np.isfinite(weights).all(),'weights')
    counts={}
    for fault,key in enumerate(('live','erased','wrong')):
        rows=group[key]
        check(len(rows)==len(panel),'panel size')
        for i,((case,_),row) in enumerate(zip(panel,rows,strict=True)):
            a,b=row['choices']
            s0,s1=row['scores']
            check(math.isfinite(s0) and s0!=0 and a==((s0>0)^(fault==2))
                  and b==(s1>0) and row['late']==P.sha(case[1][a]),'probe')
            check(case[2][b*16:b*16+16].hex()==row['consumed'],'action')
            trace=row['trace']
            check(len(trace)==50 and all(re.fullmatch('[a-f0-9]{64}',s) for s in trace),'hash')
            raw=bytes.fromhex(row['final'])
            x=np.frombuffer(raw,P.F)
            check(len(x)==1024 and P.sha(raw)==trace[-1] and np.isfinite(x).all()
                  and P.score(weights[1],x)==s1,'final')
            match=group['live'][i&~1]
            check(trace[:25]==match['trace'][:25] and s0==match['scores'][0],'paired prefix')
            if fault:
                check(trace[25]!=group['live'][i]['trace'][25],'cut')
        counts[key]=P.assess(panel,rows)
    return counts


def qualify(record,contract):
    check(record['contract']==P.sha(contract) and record['arm']=='native','contract')
    accounting(record)
    panel=list(P.panel(19002,4))
    pick=None
    for name in ('isolated','supervised'):
        group=record['public'][name]
        counts=validate_rows(panel,group)
        live,wrong=counts['live'],counts['wrong']
        check(group['counts']==live and group['blocked']==wrong,'counts')
        eligible=P.passes(live,32) and live['switch']-wrong['switch']>=6
        check(group['eligible']==eligible,'qualification')
        if pick is None and eligible:
            pick=name
    check(record['pick']==pick,'selection')
    check(record['public']['isolated']['heads'][:8200]==
          record['public']['supervised']['heads'][:8200],'probe substitution')
    return pick


if __name__=='__main__':
    print('Qualified:',qualify(json.loads(Path(sys.argv[1]).read_bytes()),
                              Path(sys.argv[2]).read_bytes()))
