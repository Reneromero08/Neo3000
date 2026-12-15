"""Read-only, second implementation of 32-sum packet and projection replay."""
import hashlib
from importlib.machinery import SourceFileLoader
import json
from pathlib import Path
import struct
import sys

BASE = "592c035205e06af9f913d505a6596ed920d108c8fedcc57d7049146a22b362c0"
ID = "neo-jspace-20261215"


def sha(x):
    return hashlib.sha256(x).hexdigest()


def need(x,msg):
    if not x:
        raise ValueError(msg)


def inspect(base,raw,row,expected,bank):
    need(sha(raw)==row["packet"],"file hash")
    ir = raw[64:]
    need(raw[:64]==struct.pack("<8s4I32s2I",b"HOLO140\0",1,44,0,len(ir),
                                hashlib.sha256(ir).digest(),17,0),"envelope")
    need(struct.unpack_from("<II4H",ir)==(0x52493434,1,10,10,0,0),"header")
    initial = base.tape(17)
    need(row["tape"]==sha(initial) and row["scores"]==32 and row["seed"]==17,"initial")
    normalized = bytearray(ir)
    vectors = bytearray()
    off = row["disabled"]
    scores = []
    for i in range(8):
        need(struct.unpack_from("<3I",ir,16+32*i)==(0x4e454f0c,12304*i,12304),"node")
        start = 336+12304*i
        arg = ir[start:start+12304]
        need(arg[:12]==struct.pack("<3I",11,200,0) and
             arg[-4:]==struct.pack("<I",int(off)),"switch")
        normalized[start+12300:start+12304] = bytes(4)
        if i==0:
            observation = arg[12:4108]
            x = [base.scaled(v,149) for v in struct.unpack("<1024f",observation)]
        need(arg[12:4108]==observation,"drift")
        coefficients = arg[4108:-4]
        vectors.extend(coefficients)
        w = base.weights(coefficients)
        products = [[a*b for a,b in zip(x,w[j:j+1024],strict=True)] for j in range(0,4096,1024)]
        if i==0:
            mid = initial if off else base.scatter(initial,products)
            need(sha(mid)==row["mid"] and (initial==mid)==off,"first write")
        scores.extend([0]*4 if off else [sum(u) for u in products])
    need(sha(vectors)==bank,"projection")
    need(row["consumer"]==(43 if scores[-4:].index(max(scores[-4:]))<2 else 45),"route")
    raw_scores = struct.pack("<32d",*(t/(1<<282) for t in scores))
    need(raw_scores==struct.pack("<32d",*expected) and sha(raw_scores)==row["profile"],"sums")
    return observation,sha(normalized)


def replay(sender,digest):
    pin = Path("bin")/("relay-check-"+BASE[:14])
    need(not pin.is_symlink() and sha(pin.read_bytes())==BASE,"helper")
    base = type(sys)("checker")
    SourceFileLoader("checker",str(pin)).exec_module(base)
    raw = sender.read_bytes()
    need(sha(raw)==digest,"sender")
    data = json.loads(raw)
    rows = data["boots"]
    need(data["id"]==ID and len(rows)==9*128 and len(set(data["banks"]))==8,"extent")
    inputs,signatures = [],[]
    for j,row in enumerate(rows):
        group,i = divmod(j,128)
        need(row["disabled"]==(group==8),"order")
        target = Path("runs")/("v12-"+row["packet"]+".holo")
        need(target.is_file() and not target.is_symlink(),"path")
        expected = data["off"][i] if group==8 else data["on"][i][group*32:group*32+32]
        x,s = inspect(base,target.read_bytes(),row,expected,data["banks"][group%8])
        if not group:
            inputs.append(x)
            signatures.append(s)
        else:
            need(x==inputs[i] and (group!=8 or s==signatures[i]),"unmatched")
    need(len(set(inputs))==128 and sha(b"".join(inputs))==data["centered"],"subjects")
    print(json.dumps(dict(study=ID,source=digest,programs=len(rows),midpoints=len(rows),
                          distinct_inputs=len(inputs),paired_disabled=128,live_products=128*256*1024,
                          normalized=sha("".join(signatures).encode()),helper=BASE,
                          checker=sha(Path(__file__).read_bytes())),sort_keys=True))


if __name__=="__main__":
    replay(Path("relay")/(ID+"-sender.json"),sys.argv[1])
