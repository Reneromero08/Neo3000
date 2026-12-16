"""Public random wire exercise. No model forwards, fresh keys or labels."""
import io
import numpy as np
import reduce179 as fit
import submit
from study import rev

if __name__=='__main__':
    rng = np.random.default_rng(179)
    models,_ = fit.fitbank()
    b = io.BytesIO()
    np.savez(b,J=rng.normal(size=(1,8,32)),pads=rng.integers(0,256,16384,dtype=np.uint8),**models)
    block = submit.send('batch',b'Study 179 public mask check')
    submit.run('pilot',rev(),b.getvalue(),block)
