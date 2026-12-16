"""Public random wire exercise. No model forwards, fresh keys or labels."""
import io
import numpy as np
import fit178 as fit
import submit

if __name__=='__main__':
    rng = np.random.default_rng(178)
    models,_ = fit.fit()
    b = io.BytesIO()
    np.savez(b,J=rng.normal(size=(1,8,32)),pads=rng.integers(0,256,8192,dtype=np.uint8),**models)
    block = submit.send('batch',b'Study 178 public mask check')
    submit.run('pilot',fit.study.rev(),b.getvalue(),block)
