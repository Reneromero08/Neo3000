"""Synthetic checks only. Does not load a model or enter the guest."""
import contextlib
import io
import unittest
import numpy as np
import decoder as d
import emitter as e


class TestDecoder(unittest.TestCase):
    def test_gradient_every_layer(self):
        r = np.random.default_rng(867)
        x,y = r.normal(size=(11,4)),r.normal(size=(11,2))
        weights = d.init(r,4,2,6)
        def loss():
            return .5*np.square(d.forward(x,weights)[0]-y).sum()/len(y)
        for w,g in zip(weights,d.gradients(x,y,weights),strict=True):
            for i in np.ndindex(w.shape):
                old = w[i]
                w[i] = old+1e-5
                plus = loss()
                w[i] = old-1e-5
                minus = loss()
                w[i] = old
                self.assertAlmostEqual((plus-minus)/2e-5,g[i],places=8)

    def test_linear_and_whitening(self):
        r = np.random.default_rng(867)
        j,w = r.normal(size=(240,32)),r.normal(size=(33,16))
        x = d.design(j)@w
        np.testing.assert_allclose(d.linear(j,x,0),w,atol=1e-12)
        a = d.design(j)@d.basis(j)
        np.testing.assert_allclose(a.T@a/len(j),np.eye(32),atol=1e-12)
        with self.assertRaises(ValueError):
            d.basis(np.ones_like(j))

    def test_nonlinear_generalization_and_row_independence(self):
        r = np.random.default_rng(54683)
        j = r.standard_normal((3328,32))
        x = .2*j[:,:16]+.2*j[:,:16]*j[:,16:]
        with contextlib.redirect_stdout(io.StringIO()):
            p,report = d.fit(j[:3072],x[:3072],2560,np.zeros((33,16)),lambda:None,
                             epochs=(4,16,32),seeds=(330,331))
        self.assertLess(report["candidate"]["mse"],.55*report["linear"]["mse"])
        pred = d.predict(j[3072:],p,2)
        self.assertLess(d.risk(x[3072:],pred["residual"])["mse"],.6*d.risk(x[3072:],pred["linear"])["mse"])
        np.testing.assert_allclose(pred["residual"][37],d.predict(j[[3109]],p,2)["residual"][0],atol=1e-14)
        with self.assertRaises(ValueError):
            d.predict(np.full((1,32),np.nan),p,2)

    def test_public_draw(self):
        x = e.anchors()
        self.assertEqual(len(np.unique(x,axis=0)),e.TRAIN+e.VALID)
        np.testing.assert_allclose(np.linalg.norm(x,axis=1),1.,atol=1e-14)


if __name__=="__main__":
    unittest.main()
