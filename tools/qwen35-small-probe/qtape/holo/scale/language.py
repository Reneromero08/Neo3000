"""Independent token and UTF-8 accounting for the full-head text runs only."""
import hashlib
import json
import math
from pathlib import Path
import struct

HERE=Path(__file__).resolve().parent


def check(ok,reason):
    if not ok:
        raise ValueError(reason)


def vocabulary(gguf,expected):
    with gguf.open('rb') as f:
        check(hashlib.file_digest(f,'sha256').hexdigest()==expected,'weight identity')
        f.seek(0)
        raw=f.read(16*1024*1024)
    name=b'tokenizer.ggml.tokens'
    start=raw.index(struct.pack('<Q',len(name))+name)+8+len(name)
    kind,sub,n=struct.unpack_from('<IIQ',raw,start)
    check((kind,sub,n)==(9,8,248320),'metadata')
    off=start+16
    tokens=[]
    for i in range(n):
        length,=struct.unpack_from('<Q',raw,off)
        off+=8
        tokens.append(raw[off:off+length])
        off+=length
    check(off<=len(raw),'truncated')
    return tokens


def parse(raw,docs,vocab):
    check(raw.endswith(b"\n"),"incomplete text output")
    lines=raw.decode('ascii').splitlines()
    check(len(lines)==len(docs)==4,'documents')
    result=[]
    for i,(line,doc) in enumerate(zip(lines,docs)):
        fields=line.split()
        j,n=map(int,fields[:2])
        losses=list(map(float,fields[4::2]))
        # First ID has no loss. Remaining pairs are (ID, loss).
        ids=[int(fields[2])]+list(map(int,fields[3::2]))
        check(j==i and 20<n<=192 and len(ids)==n and len(losses)==n-1,'boundary')
        check(all(0<=v<len(vocab) for v in ids),'token id')
        check(all(math.isfinite(v) and v>=0 for v in losses),'loss')
        # All registered material is printable ASCII. Only GPT-style spaces need translation.
        pieces=[vocab[k].replace('Ġ'.encode(),b' ') for k in ids]
        check(b''.join(pieces)==doc and all(pieces),'byte roundtrip')
        score=math.fsum(losses)
        result.append(dict(ids=ids,nll=score,scored=n-1,bytes=len(doc)-len(pieces[0]),
                           perplexity=math.exp(score/(n-1))))
    total=math.fsum(d['nll'] for d in result)
    num=sum(d['scored'] for d in result)
    length=sum(d['bytes'] for d in result)
    return dict(passages=result,scored=num,bytes=length,nll=total,
                perplexity=math.exp(total/num),bits_per_byte=total/(length*math.log(2)))


def compare(a,b):
    check([x['ids'] for x in a['passages']]==[x['ids'] for x in b['passages']],'different tokenization')
    return dict(relative_reduction=1-b['perplexity']/a['perplexity'],
                passages_lower=sum(y['nll']<x['nll'] for x,y in zip(a['passages'],b['passages'])))


def score(root,local):
    man=json.loads((HERE/'manifest.json').read_bytes())
    prose=(HERE/'passages.txt').read_bytes()
    check(hashlib.sha256(prose).hexdigest()==man['text'],'prose')
    result={}
    for m,(name,w,h) in man['models'].items():
        vs=vocabulary(local/name.replace('-BF16.gguf','-GGUF')/name,h)
        raw=(root/('neo-scale-v1-'+m+'-text.bin')).read_bytes()
        result[m]=parse(raw,prose.splitlines(),vs)
    result['paired']=compare(result['08'],result['2'])
    return result
