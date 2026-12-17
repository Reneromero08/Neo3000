"""Check the frozen single-context receipt without launching a model."""
import hashlib
import json
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
LAB = HERE.parents[4]/'lab'
BUILD = json.loads((HERE/'build.json').read_bytes())


def check(ok,reason):
    if not ok:
        raise ValueError(reason)


def parse(data):
    lines = data.decode('ascii').splitlines()
    check(len(lines)==7,'row count')
    pos,pre,interrupt,repeat=lines.pop(0).split()
    check(pos=='position' and pre==repeat and pre!=interrupt,'position')
    head, size, cap, scratch, bank = lines[0].split()
    size, cap, scratch = map(int,(size,cap,scratch))
    good = lambda s: re.fullmatch('[0-9a-f]{64}',s)
    check(head=='bank' and good(bank) and cap==16*size and 16_000_000<size<30_000_000
          and scratch==695424,'bank')
    arms=[]
    for i,name in enumerate(('native','loan','admission')):
        label, arm, used, touched, fit, calls, micros, *h = lines[i+1].split()
        used,fit,calls,micros=map(int,(used,fit,calls,micros))
        check(label=='arm' and int(arm)==i and 0<used<=cap and micros>0,'arm')
        check(0<=int(touched)<=16 and cap-used<=int(touched)*size,'owner count')
        check(h[:2]==[pre,interrupt],'control')
        check(fit==int(cap-used>=size) and calls==5-fit,'cost')
        check(len(h)==5 and all(good(v) for v in h) and h[0]!=h[1] and h[2]!=h[4],'ablation')
        if i==0:
            reference=h
            check(used==cap,'native')
        check(h==reference,'parity')
        arms.append(dict(name=name,used=used,touched=int(touched),headroom=cap-used,admitted=fit,
                         full_calls=calls,positions=11+8*(1-fit),observed_us=micros))
    check(arms[1]['touched']>0 and (arms[1]['admitted'] or arms[1]['touched']==16)
          and arms[0]['touched']==0 and arms[2]['touched']==16 and
          arms[1]['used']>=arms[2]['used'],'policy')
    end, total, arena, state=lines[4].split()
    check(end=='close' and 0<int(arena)<=512*1024,'end')
    check(bool(good(state)) if arms[1]['admitted'] else state=='none','roundtrip')
    # 3 preflight + 32 owner setup calls plus one unrelated reuse per policy
    check(int(total)==38+sum(a['full_calls'] for a in arms),'total')
    meta=json.loads(lines[5])
    check(meta['model']=='cedf89af31c9041b601fa58303285bc46d99c51baee1b13f5e919626ca526ee5'
          and meta['inputs']==BUILD['inputs'] and meta['worker']==BUILD['parking-position'],'identity')
    check(meta['exit']==meta['swap']==meta['events']['oom']==meta['events']['oom_kill']==meta['events']['oom_group_kill']==0
          and cap < meta['peak']<=5*2**30,'service')
    return dict(sha256=hashlib.sha256(data).hexdigest(),state_bytes=size,cap=cap,codec_bytes=scratch,
                arms=arms,total_calls=int(total),service_peak=meta['peak'],
                saved_vs_native=arms[0]['full_calls']-arms[1]['full_calls'],
                saved_vs_admission=arms[2]['full_calls']-arms[1]['full_calls'],
                fresh_inference_credit=0)


def verify(data):
    result=parse(data)
    check(result['sha256']=='247d1974773673f0ceba29f252655ee78b2c0f4eb00f6f6376266e86b17e76fa',
          'different receipt')
    return result


if __name__=='__main__':
    print(json.dumps(verify((LAB/'neo-parking-position.txt').read_bytes()),indent=2))
