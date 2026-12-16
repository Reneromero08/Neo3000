"""Export one sealed reader. Prediction needs only this blob and J and frozen z."""
from hashlib import sha256
import json
from pathlib import Path
import sys
import numpy as np
import submit
import compact as c


def validate(name,raw):
    file = submit.HERE.parents[4]/'lab'/(c.ID+'-fit.json')
    expected = json.loads(file.read_bytes())['models'][name]
    if [len(raw),sha256(raw).hexdigest()]!=expected:
        raise ValueError('artifact')
    return np.frombuffer(raw,'u1')


def predict(name,raw,j,z):
    c.check(j.shape==(8,32) and z.shape==(8,16) and j.dtype==z.dtype=='<f8','schema')
    return c.predict(name,validate(name,raw),c.unit(j),z)


if __name__=='__main__':
    import custody179 as s
    name,dest = sys.argv[1:]
    blob = s.arrays('fit')[name].tobytes()
    validate(name,blob)
    with Path(dest).open('xb') as dst:
        dst.write(blob)
    validate(name,Path(dest).read_bytes())
    print(name,len(blob),sha256(blob).hexdigest())
