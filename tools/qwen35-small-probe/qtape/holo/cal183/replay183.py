"""Preserve the original source lock. Restore the missing verifier import only."""
import sys
import study183
import wire183
from geometry182 import apply

# The locked wire183 calls apply on relay input but omitted the import.
# Use the same affine implementation as the 182 audit already bound in Git.
if hasattr(wire183,'apply') and wire183.apply is not apply:
    raise RuntimeError('unexpected verifier')
wire183.apply=apply

if __name__=='__main__':
    if sys.argv[1:]==['check-relay']:
        print(study183.closed('relay'))
    elif sys.argv[1:] in (['ideal-relay'],['open'],['verify']):
        study183.main(sys.argv[1])
    elif sys.argv[1:]==['tamper']:
        import unittest
        import robustness183
        unittest.main(module=robustness183,argv=sys.argv[:1])
    else:
        raise ValueError('replay action')
