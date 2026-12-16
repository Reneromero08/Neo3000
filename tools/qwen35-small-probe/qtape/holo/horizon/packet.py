"""Extract a fixed packet for the native Horizon control."""
from hashlib import sha256
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
from reference import pairs

LAB=Path(__file__).resolve().parents[5]/'lab'
OLD='neo-infinity-166-20261215-'
OWNER='541171b16b6b8182f68e46ab71adb1ac64495a6a0e82f2c2cd8762e5905d5f6e'


def packet():
    p=LAB/(OLD+'owners.bin')
    raw=p.read_bytes()
    if p.is_symlink() or sha256(raw).hexdigest()!=OWNER:
        raise ValueError("owner hash")
    return pairs(LAB/(OLD+'taps.npz')).tobytes()+raw[:100]


if __name__=='__main__':
    b=packet()
    with open(sys.argv[1],'xb') as fp:
        fp.write(b)
    print(sha256(b).hexdigest())
