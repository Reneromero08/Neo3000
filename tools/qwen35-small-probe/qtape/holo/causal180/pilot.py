"""Non-scored public dry run. No encoder contact or outcome logging."""
import io
import subprocess
import numpy as np
import submit180 as submit

if __name__=='__main__':
    rng = np.random.default_rng(180)
    root = submit.HERE.parents[4]
    with np.load(root/'lab/neo-infinity-compact-179-encode.npz',allow_pickle=False) as old:
        j = old['J'][:1]
    axes = np.linalg.qr(rng.normal(size=(1,4,16,2)))[0].swapaxes(-1,-2)
    buf = io.BytesIO()
    np.savez(buf,J=j,axes=axes,pads=rng.integers(0,256,size=8192,dtype='u1'))
    mask = submit.send('batch',b'180-public-mask-test')
    submit.run('pilot',subprocess.check_output(['git','rev-parse','HEAD']).decode().strip(),buf.getvalue(),mask)
