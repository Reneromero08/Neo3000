"""Score the public census, independently replay all OP187 tape mutations. No boot."""
import hashlib
import itertools
import json
import math
import re
import struct
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
LAB = HERE.parents[4]/'lab'
ARMS = ['live','plain','negate','cut','erase','late','rescue']


def check(ok, why):
    if not ok:
        raise ValueError(why)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def fingerprint(x):
    check(math.isfinite(x) and x != 0, 'score')
    return int(x > 0)


def replay(boot, seq, seed, fault=False):
    # Reconstruct firmware seed and mask in bytes, independent of numpy word arithmetic.
    payload = struct.pack('<5I',187,1,32,len(seq),int(fault))
    packet = struct.pack('<8s4I32s2I',b'HOLO140',1,187,0,20,bytes.fromhex(sha(payload)),seed,0)+payload
    value = seed
    raw = bytearray()
    for _ in range(4096):
        value = (1664525*value + 1013904223) % (1<<32)
        raw.extend(value.to_bytes(4,'little'))
    pad = hashlib.sha256(packet+b'owner').digest()
    owner = bytes(v ^ (pad[i%32] if i<152 else 0) for i,v in enumerate(raw))
    check(boot['seed']==seed and boot['packet']==sha(packet) and boot['owner']==sha(owner),'packet or mask')
    check(boot['receipt']==dict(opcode=187,before=sha(raw),after=sha(raw),
          done=0 if fault else len(seq),error=8 if fault else 0),'boot closure')
    if fault:
        check(boot['events']==[], 'fault accepted')
        return
    for (p,m,s),hashes in zip(seq,boot['events'],strict=True):
        def encoded(data):
            return sha(bytes(x^y for x,y in zip(owner,data))+owner[len(data):])
        initial = struct.pack('<37f',*p,*m)
        # Keep IEEE negative zero even for integer commissioning fixtures.
        v = float(p[int(m[0]>0)])
        composed = struct.pack('<37f',*p,m[0],*(v*x for x in m[1:]))
        check(hashes==[encoded(initial),encoded(composed),encoded(composed+struct.pack('<f',s))],
              'wire hashes')


def commission(data):
    check(data['controller']==sha((HERE/'resident.py').read_bytes()), 'commission source')
    check(data['resources']['boots']==3 and data['resources']['oom']==0
          and data['resources']['swap']==0, 'commission resources')
    first,fault = data['boots']
    replay(first,[([-1,1,1,-1],[a,*range(-16,16)],b)
                  for a,b in itertools.product((-1,1),repeat=2)],18701)
    replay(fault,[None],18702,True)


def capacity():
    """Best final accuracy encoding the two initial signs before seeing any suffix.

    Allow the decoder all four later signs, including the two not read by Qwen.
    Uniform complete factorial, no index, noise fingerprints or other side channel.
    """
    signs = list(itertools.product((-1,1), repeat=2))
    table = [[int((x,y)[int(p*(u,v)[int(r>0)]>0)] > 0)
              for u,v,x,y in itertools.product((-1,1),repeat=4)] for r,p in signs]
    def best(code):
        correct = 0
        for group in set(code):
            rows = [row for index,row in zip(code,table) if index==group]
            for col in zip(*rows):
                correct += max(sum(col),len(col)-sum(col))
        return correct
    return [max(map(best,itertools.product(range(n),repeat=4))) for n in range(1,5)]


def score(data):
    pins = json.loads((HERE/'manifest.json').read_bytes())
    for name in ['guest.c','build_leaf.py']:
        check(pins[name]==sha((HERE/name).read_bytes()),'build inputs')
    check(pins['resident.elf']==data['guest'], 'guest')
    worker = json.loads((HERE.parent/'guarded/worker_build.json').read_bytes())['artifacts']['worker']
    check(data['worker']==worker and data['runtime']==sha((HERE.parent/'guarded/runtime.py').read_bytes()),
          'guarded graph or runtime')
    check(data['model']['archive']=='be347e453843b63d8674d81a49689db5d53bd9b5e3773940a1f2357bb57a7f9f'
          and data['model']['streamed']==1537627008 and data['model']['reads']==23464,'weight access')
    check(data['head_hashes']==[
        '05040e0cec70ac7f0592ea395109a79fad1372305860b2a7159d328d72a06a35',
        '881e231db7cbec745a816918bffe3140a8ca64e656a96e518b74cfd300c2f310',
        '3b71ef3ddee48ccaa91f17b657ee29d26486fcc986dcce81a8514b6f9f87b01c'], 'frozen heads')
    check(data['controller']==sha((HERE/'resident.py').read_bytes()),'controller')
    r = data['resources']
    check(r['boots']==6 and r['oom']==r['swap']==0 and r['peak'] < 6<<30,'resources')
    check(data['model']['steps']==1984 and data['head_bytes']==1025*35*8,'budget')
    arms = data['arms']
    check(set(arms)==set(ARMS) and len(data['boots'])==6,'arms')
    check(arms['live']==arms['plain']==arms['rescue'],'parity')
    check(len({row['hidden'][0] for row in arms['erase']})==1,'reset probe mismatch')
    cases = list(itertools.product((-1,1),repeat=6))
    np.random.default_rng(18711).shuffle(cases)
    metrics = {}
    boots = iter(data['boots'])
    decisions = {}
    for idx,name in enumerate(ARMS):
        outputs,events = [],[]
        for case,row,live in zip(cases,arms[name],arms['live'],strict=True):
            route,phase,*p = case
            if name=='late':
                p[:2] = [-x for x in p[:2]]
            m,s,f = row['message'],row['second'],row['final']
            check(len(m)==33 and all(math.isfinite(v) for v in m),'message')
            a,b,y = map(fingerprint,(m[0],s,f))
            check(row['response']==dict(first_port=a,next_port=b,polarity=2*y-1),'translation')
            check(len(row['hidden'])==(3 if name=='erase' else 4)
                  and all(re.fullmatch('[0-9a-f]{64}',h) for h in row['hidden']),'hidden')
            if name!='erase':
                check(row['hidden'][:2]==live['hidden'][:2], 'prefix')
                factor = {'negate':-1,'cut':0}.get(name,1)
                check(m[0]==live['message'][0] and m[1:]==[factor*v for v in live['message'][1:]],
                      'intervention')
            outputs.append((a,b,y))
            events.append((p,m,s))
        if name!='plain':
            replay(next(boots),events,18720+idx)
        decisions[name] = np.array(outputs)
    # Score against the original task in every arm, including the two interventions.
    gold = []
    for route,phase,u,v,x,y in cases:
        port = route>0
        next_port = phase*(v if port else u)>0
        gold.append((port,next_port,(y if next_port else x)>0))
    for name,arr in decisions.items():
        ok = arr==gold
        metrics[name] = [*map(int,ok.sum(axis=0)),int(ok.all(axis=1).sum())]
    check(all(x['hidden']==y['hidden'] and x['second']==y['second'] and x['final']==y['final']
              for x,y in zip(arms['negate'],arms['late'],strict=True)), 'sign equivalence')
    check(len({b['owner'] for b in data['boots']})==6,'owner repetition')
    cf = decisions['negate']
    live = decisions['live']
    unequal = np.array([x!=y for *_,x,y in cases])
    flips = int((live[:,1]!=cf[:,1]).sum())
    paired = int(((live[:,2]==np.array(gold)[:,2]) & (live[:,2]!=cf[:,2]) & unequal).sum())
    stable = int(((live[:,2]==cf[:,2]) & ~unequal).sum())
    a,b,_,all_ok = metrics['live']
    gates = dict(triples=all_ok>=60, history=a-metrics['erase'][0]>=24,
                 feedback=b-metrics['cut'][1]>=24, reversal=flips>=60,
                 paired=paired>=30, stable=stable==32)
    # Exploratory post-freeze alternative. Read one fixed coordinate, never
    # select a channel based on outcomes, and perform the same two lookups.
    scalar = []
    for row,(_,_,u,v,x,y) in zip(arms['live'], cases, strict=True):
        route, phase = row['message'][:2]
        i = int(route>0)
        j = int(phase*(u,v)[i]>0)
        scalar.append((i,j,int((x,y)[j]>0)))
    scalar = np.array(scalar)
    signs = sum(int((v>0)==(case[1]>0)) for row,case in zip(arms['live'],cases)
                for v in row['message'][1:])
    return dict(scores=metrics, second_flips=flips, paired=paired, stable=stable, gates=gates,
                posthoc_correct_phase_signs=signs,
                errors=np.flatnonzero((live!=gold).any(axis=1)).tolist(),
                posthoc_scalar_triples=int((scalar==gold).all(axis=1).sum()),
                posthoc_scalar_same_triples=int((scalar==live).all(axis=1).sum()),
                best_final_by_prefix_states=capacity(), passed=all(gates.values()))


if __name__=='__main__':
    pilot, pre = [(LAB/('neo-resident-187-'+tag+'.json')).read_bytes()
                  for tag in ('pilot','commission')]
    check(sha(pilot)=='3d93cf16a3c56b6d0d94a89e59927f3111382360e36c7e19730fafeed746f3bc'
          and sha(pre)=='894653a0b439cac01185f9c8a91774b097186e8f3d7c308a2423440aefc3174c',
          'original CatCAS artifacts')
    print(sha(pilot),sha(pre))
    c,p = json.loads(pre),json.loads(pilot)
    check(all(c[k]==p[k] for k in ('guest','runtime','controller')), 'commission drift')
    commission(c)
    print(json.dumps(score(p),indent=2))
