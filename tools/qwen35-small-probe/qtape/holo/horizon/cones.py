"""Integer enclosures for 1-angle/pi. This file uses only the standard library."""
from fractions import Fraction as F
from hashlib import sha256
import json
from math import isqrt
import os
from pathlib import Path
import subprocess
import sys
import time

Q=1<<128
TERMS=68


def need(condition):
    if not condition:
        raise ValueError('angular audit')


def small(n,d):
    """Enclose Q atan(n/d), using an even partial sum (lower bound)."""
    need(0<=2*n<=d and d>0)
    lo=0
    a,b=n*Q,d
    for i in range(TERMS):
        m=a//(b*(2*i+1))
        lo+=(-m-1 if i&1 else m)
        a*=n*n
        b*=d*d
    return lo,lo+TERMS+a//(b*(2*TERMS+1))+1


def machin():
    a,b=small(1,5)
    c,d=small(1,239)
    return 16*a-4*d,16*b-4*c


PL,PH=machin()


def complement(x,m):
    return PL//m-x[1],-(-PH//m)-x[0]


def angle(dot,det):
    """Unsigned acute or right angle between the two unoriented lines."""
    if dot==0:
        return PL//2,(PH+1)//2
    inv=det>dot*dot
    a,b=(dot*dot,det) if inv else (det,dot*dot)
    n=isqrt((a*Q*Q)//b)
    # z lies in [n/Q,(n+1)/Q). arctan is increasing and 1-Lipschitz.
    l,h=small(n,Q) if n*2<=Q else complement(small(Q-n,Q+n),4)
    pair=(max(l,0),h+1)
    return complement(pair,2) if inv else pair


def probability(row):
    if row is None:
        return (0,0)
    dot,xx,yy=row
    det=xx*yy-dot*dot
    need(xx>0 and yy>=0 and det>=0)
    if not yy:
        return (Q//2,Q//2)
    l,h=angle(dot,det)
    a,b=max(0,l*Q//PH),min(Q,-(-(h*Q)//PL))
    if dot>=0:
        a,b=Q-b,Q-a
    need(0<=a<=b<=Q and b-a<1<<28)
    return a,b


def selfcheck():
    bound=314159265358979323846264338327950288419
    need(PL*10**38<bound*Q<PH*10**38)
    for row,v in ((None,0),((1,1,1),1),((-1,1,1),0),((0,1,1),F(1,2)),
                  ((0,4,0),F(1,2)),((1,2,1),F(3,4)),((-1,2,1),F(1,4)),
                  ((1,4,1),F(2,3)),((-1,1,4),F(1,3))):
        l,h=probability(row)
        need(l<=v*Q<=h)


def batch(rows):
    return [probability(row) for row in rows]


def packed(obj):
    return json.dumps(obj,separators=(',',':'),sort_keys=True).encode()


def digest(obj):
    return sha256(packed(obj)).hexdigest()


def worker(index):
    os.sched_setaffinity(0,{index})
    need(os.sched_getaffinity(0)=={index})
    selfcheck()
    rows=json.load(sys.stdin)
    begin=time.process_time()
    values=batch(rows)
    print(packed(dict(cpu=index,count=len(values),sha=digest(values),
                      max_width=max(b-a for a,b in values),sums=list(map(sum,zip(*values))),
                      cpu_seconds=time.process_time()-begin)).decode())


def run(packet,expected,controller):
    raw=Path(packet).read_bytes()
    need(sha256(raw).hexdigest()==expected and sha256(Path(__file__).read_bytes()).hexdigest()==controller)
    rows=json.loads(raw)
    need(len(rows)==6 and all(len(r)==768 for r in rows))
    start=time.monotonic()
    children=[subprocess.Popen([sys.executable,'-IB',__file__,'worker',str(i)],
                               stdin=subprocess.PIPE,stdout=subprocess.PIPE) for i in range(6)]
    for c,r in zip(children,rows):
        c.stdin.write(packed(r))
        c.stdin.close()
    result=[json.load(c.stdout) for c in children]
    need([c.wait() for c in children]==[0]*6)
    print(packed(dict(packet=expected,driver=controller,workers=result,elapsed=time.monotonic()-start,
                      host=os.uname().nodename)).decode())


if __name__=='__main__':
    if sys.argv[1]=='worker':
        worker(int(sys.argv[2]))
    elif sys.argv[1]=='run':
        run(*sys.argv[2:])
    else:
        selfcheck()
        print('angle checks passed')
