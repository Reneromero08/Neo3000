"""Bind raw measurements, compare independent replays and compile a portable record."""
import json
import math
from pathlib import Path
import os
import sys

import numpy as np

import language
from panel import HERE,MODELS,data,sha,check,identity
import score

ROOT=HERE.parents[4]
REPORT=ROOT/'lab/neo-scale-v1.json'
MAN=json.loads((HERE/'manifest.json').read_bytes())
BUILD=json.loads((HERE/'build.json').read_bytes())
PLAN='5bb156da636437e13c2edd39b08d3d91ffa544d3'


def close(a,b,path='root'):
    if isinstance(a,dict):
        check(isinstance(b,dict) and set(a)==set(b),path)
        for k in a:
            close(a[k],b[k],path+'/'+k)
    elif isinstance(a,list):
        check(isinstance(b,list) and len(a)==len(b),path)
        for i,(x,y) in enumerate(zip(a,b)):
            close(x,y,path+'/'+str(i))
    elif isinstance(a,float):
        check(math.isclose(a,b,abs_tol=1e-7,rel_tol=1e-7),path)
    else:
        check(a==b,path)


def receipt(r,m,mode):
    name='neo-scale-v1-'+m+'-'+mode
    inp=MAN['frames'][m] if mode=='digits' else MAN['text']
    check(r['job']==name and r['mode']==mode and
          r['model']==MAN['models'][m][2] and r['inputs']==inp and
          r['worker']==BUILD['neo-scale'],'identity')
    check(r['exit']==r['swap']==r['events']['oom']==r['events']['oom_kill']==
          r['events']['oom_group_kill']==0 and 0<r['peak']<=9*2**30 and
          0<r['elapsed']<=6400,'service')
    if mode=='digits':
        check(r['size']==4*MODELS[m][1]*score.VIEWS*(4*score.N+2*score.E),'count')


def audit(record):
    check(record['plan']==PLAN,'plan')
    for name in ['worker.cpp','build.py']:
        check(sha((HERE/name).read_bytes())==BUILD[name],'source')
    check(sha((HERE/'passages.txt').read_bytes())==MAN['text'],'text')
    stats=record['digits']
    check(stats['key']==MAN['key'],'sample')
    check(len(record['labels'])==score.E,'labels')
    y=np.array(record['labels'])
    check(np.array_equal(np.bincount(y),np.full(10,30)),'class balance')
    draw=score.boot_indices(np.r_[np.zeros(score.C,dtype=int),y])
    for m in MODELS:
        for mode in ('digits','text'):
            r=record['receipts'][m][mode]
            receipt(r,m,mode)
            if mode=='digits':
                check(r['output']==stats['captures'][m],'trace binding')
            else:
                raw=record['text_rows'][m].encode('ascii')
                check(r['output']==sha(raw) and len(raw)==r['size'],'loss binding')
                doc=record['language'][m]
                lines=raw.decode('ascii').splitlines()
                check(len(doc['passages'])==len(lines)==4,'prose count')
                nll=[]
                for j,(line,d) in enumerate(zip(lines,doc['passages'])):
                    fields=line.split()
                    ids=[int(fields[2])]+list(map(int,fields[3::2]))
                    losses=list(map(float,fields[4::2]))
                    check(ids==d['ids'] and list(map(int,fields[:2]))==[j,len(ids)]
                          and len(losses)==len(ids)-1==d['scored'] and
                          all(math.isfinite(v) and v>=0 for v in losses),'pairing')
                    loss=math.fsum(losses)
                    close(loss,d['nll'])
                    close(math.exp(loss/len(losses)),d['perplexity'])
                    nll.extend(losses)
                check(sum(d['bytes'] for d in doc['passages'])==doc['bytes'] and
                      doc['scored']==len(nll),'denominators')
                close(math.fsum(nll),doc['nll'])
                close(math.exp(math.fsum(nll)/len(nll)),doc['perplexity'])
                close(math.fsum(nll)/(doc['bytes']*math.log(2)),doc['bits_per_byte'])
        check(len(stats['models'][m])==2,'both orientations')
        for v in stats['models'][m]:
            base=np.array(v['classes']['final']['predictions'])
            for c in [*v['classes'].values(),stats['pixels']]:
                p=np.array(c['predictions'])
                check(p.shape==y.shape and p.min()>=0 and p.max()<10,'digits')
                close(score.interval(p==y,draw),c['accuracy'])
            for f in [*v['future'].values(),v['increment']]:
                check(len(f['error'])==len(f['base'])==score.E and min(f['error'])>=0 and min(f['base'])>=0,'residuals')
                close(1-math.fsum(f['error'])/math.fsum(f['base']),f['skill'])
            for d in v['removed'].values():
                p=np.array(d['predictions'])
                check((p!=base).sum()==d['flips'] and 0<=d['exact']<=score.E-d['flips'],'skip')
                close(score.interval(p==y,draw),d['accuracy'])
                close(score.interval((p==y)*1.-(base==y),draw),d['change'])
    close(language.compare(record['language']['08'],record['language']['2']),record['language']['paired'])
    close(score.paired(stats['models'],stats['pixels'],np.r_[np.zeros(score.C,dtype=int),y],draw),stats['paired'])
    for g in stats['geometry'].values():
        for arm in ('aligned','unaligned','permuted'):
            for row in g[arm]:
                close(score.interval(np.array(row['nearest'])==np.arange(score.E),draw),row['retrieval'])
                close(score.interval(np.array(row['predictions'])==y,draw),row['transfer'])


def assemble(root,local):
    close(json.loads(json.dumps(identity())),MAN)
    record=dict(plan=PLAN,receipts={},text_rows={},labels=data()[1][score.C:].tolist())
    for m in MODELS:
        record['receipts'][m]={}
        for mode in ('digits','text'):
            base=root/('neo-scale-v1-'+m+'-'+mode)
            r=json.loads(base.with_suffix('.json').read_bytes())
            receipt(r,m,mode)
            raw=base.with_suffix('.bin').read_bytes()
            check(sha(raw)==r['output'] and len(raw)==r['size'],'evidence')
            record['receipts'][m][mode]=r
            if mode=='text':
                record['text_rows'][m]=raw.decode('ascii')
    server=(root/'catcas-stats.json').read_bytes()
    record['catcas_sha256']=sha(server)
    record['digits']=json.loads(server)
    close(record['digits'],score.run(root,root/'scale-key.npz'))
    record['language']=language.score(root,local)
    audit(record)
    return record


if __name__=='__main__':
    if sys.argv[1:]==['--assemble']:
        result=assemble(Path(os.environ['AGS_LAB_SCRATCH']),Path(os.environ['LM']))
        output=(json.dumps(result,allow_nan=False,sort_keys=True,separators=(',',':'))+'\n').encode()
        with REPORT.open('xb') as f:
            f.write(output)
            f.flush()
            os.fsync(f.fileno())
    else:
        check(len(sys.argv)==1,'usage')
    audit(json.loads(REPORT.read_bytes()))
    print('Scale record verified',sha(REPORT.read_bytes()))
