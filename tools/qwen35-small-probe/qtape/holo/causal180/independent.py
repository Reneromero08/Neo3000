"""Post-opening sensitivity audit. Does not import the scoring program."""
from fractions import Fraction as F
from hashlib import sha256
from pathlib import Path
import json
import math
import subprocess

import numpy as np

ROOT = Path(__file__).resolve().parents[5]
LABEL = 'neo-infinity-causal-180-'
OPS = ['direction','agreement']
ARMS = ['live','replace_K','replace_V','replace_both','static','cut','scramble','restore']


def require(ok,label):
    if not ok:
        raise ValueError(label)


def load(name):
    return json.loads((ROOT/'lab'/(LABEL+name+'.json')).read_bytes())


def anchors(result):
    """Every link must be a strict ancestor and exclude both key files."""
    files = ['design.json','encode.json','encode.npz','query.json','read.json','read.npz']
    stamps = [load('design')['code'],load('encode')['revision'],load('query')['encoded'],
              load('read')['revision'],result['predictions']]
    def git(*args):
        return subprocess.check_output(['git','-C',str(ROOT),*args])
    require(len(set(stamps))==len(stamps),'repeated revision')
    for left,right in zip(stamps,stamps[1:]):
        git('merge-base','--is-ancestor',left,right)
    for sha,count in zip(stamps,[0,1,3,4,6],strict=True):
        names = git('ls-tree','-r','--name-only',sha,'--','lab').decode().splitlines()
        observed = {f.removeprefix('lab/'+LABEL) for f in names if f.startswith('lab/'+LABEL)}
        require(observed==set(files[:count]),'premature evidence')
        for name in observed:
            h = sha256(git('show',sha+':lab/'+LABEL+name)).hexdigest()
            require(h==result['files'][name],'changed stage')
    for name,digest in result['files'].items():
        require(sha256((ROOT/'lab'/(LABEL+name)).read_bytes()).hexdigest()==digest,name)
    return stamps


def generate():
    seed = int(load('source')['seed'],16)
    seg = np.random.default_rng(seed).uniform(-.3,3.3,(256,2,2,2))
    u,d = seg[:,:,0],seg[:,:,1]-seg[:,:,0]
    values = []
    for i in range(16):
        r = np.array(divmod(i,4))-u
        g = ((r*d).sum(-1)/(d*d).sum(-1)).clip(0,1)
        dist = ((r-g[...,None]*d)**2).sum(-1)
        values.append(np.exp(-dist/.38).sum(-1))
    x = np.stack(values,axis=1)
    x -= x.mean(1)[:,None]
    x = np.rint(524288*x/np.sqrt((x*x).sum(1))[:,None]).astype('<i4')
    a = np.random.default_rng(int(load('late')['axes'],16)).normal(size=(128,2,16))
    u,v = a[:,0],a[:,1]
    u /= np.linalg.norm(u,axis=-1)[:,None]
    v -= u*np.sum(v*u,axis=-1)[:,None]
    v /= np.linalg.norm(v,axis=-1)[:,None]
    return x.reshape(128,2,16),a


def truth(row,q):
    a,b = [sum(F(float(i))*F(float(j)) for i,j in zip(row,axis,strict=True)) for axis in q]
    return a,a*b


def contrast(v):
    a,b,c,d = map(lambda f:F(float(f)),v)
    return ((a-c)+(b-d))/4,((a-c)-(b-d))/4


def sign(x):
    return 0 if abs(x)<=F(1e-8) else (1 if x>0 else -1)


def counts(pred,gold):
    ranks,all_correct = [],[]
    for op in range(2):
        correct = []
        discordant = both = inversions = 0
        order = []
        for p,g in zip(pred,gold,strict=True):
            y,z = g[0][op],g[1][op]
            a,b = p[0][op],p[1][op]
            okay = [sign(a)*y>0,sign(b)*z>0]
            correct.extend(okay)
            inversions += sign(a)*sign(b)<0
            if y*z<0:
                discordant += 1
                both += all(okay)
            order.append(int(sign(a-b)*(y-z)>0))
        ranks.append(order)
        all_correct.append(np.asarray(correct).reshape(-1,2).all(axis=1))
        yield dict(rank=sum(order),single=sum(correct),eligible=discordant,
                   joint=both,reversals=inversions)
    yield np.stack(ranks),int(np.logical_and(*all_correct).sum())


def audit():
    result = load('results')
    stamps = anchors(result)
    read = load('read')
    require(read['arms']==ARMS,'arm order')
    with np.load(ROOT/'lab'/(LABEL+'read.npz'),allow_pickle=False) as r:
        raw,z = r['raw'],r['z'].reshape(128,2,16)
    x,axes = generate()
    def project(obj):
        return [[truth(row,q) for row in pair] for pair,q in zip(obj,axes,strict=True)]
    gold = project(np.ldexp(x.astype(float),-19))
    scores = {}
    for i,arm in enumerate(ARMS):
        scores[arm] = [[contrast(v) for v in row] for row in raw[:,i].reshape(128,2,4)]
    scores.update(camera=gold,decoder=project(z))
    orders = {}
    for arm,pred in scores.items():
        d,a,(rank,dual_sign) = counts(pred,gold)
        row = result['accuracy'][arm]
        for name,c in zip(OPS,(d,a),strict=True):
            require(all(row[name][k]==v for k,v in c.items()),arm+' '+name)
        require(row['dual_rank']==rank.all(axis=0).sum() and row['dual_sign']==dual_sign,arm)
        orders[arm] = rank
    comparisons = {}
    for i,op in enumerate(OPS):
        v = orders['live'][i]
        comparisons[op+'_chance'] = v*2-1
        for k in ('static','scramble'):
            comparisons[op+'_'+k] = v-orders[k][i]
        direction = 1 if i==0 else -1
        comparisons[op+'_specific'] = direction*(orders['replace_K'][i]-orders['replace_V'][i])
    comparisons['both'] = orders['live'].prod(0)-orders['static'].prod(0)
    for label,v in comparisons.items():
        # Recurrence over symmetric wins, independent of math.comb.
        p = [F(1)]
        for _ in range(int(np.count_nonzero(v))):
            p = [(a+b)/2 for a,b in zip([0]+p,p+[0])]
        tail = float(sum(p[int((v>0).sum()):]))
        r = result['tests'][label]
        require(tail==r['p'] and int((v>0).sum())==r['wins'] and
                int((v<0).sum())==r['losses'] and float(v.mean())==r['gain'],label)
    print('Strict chronology',*[v[:9] for v in stamps])
    print('10 routes, 20 endpoint panels, 9 exact tests matched.')


if __name__=='__main__':
    audit()
