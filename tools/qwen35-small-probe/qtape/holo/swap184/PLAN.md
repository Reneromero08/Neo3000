# Study 184 · cross recipient assignments

Question. Does the higher MPNet transition loss in 183 track the recipient
or its assigned permutation? Keep the frozen 183 sender and shared J32.
D denotes MPNet and B MiniLM. S is a cyclic shift right by three and R a
reversal. Original DS and BR, crossed DR and BS. Each applies its
permutation, adds a private vector, then divides by √2. Run both model
orders for both assignments on the same fresh decoded inputs. Bind
private operands to the law, so that S→R has identical arithmetic targets
in the two assignments and likewise for R→S.

Use the original 1,536 public 182 training rows to fit the two new
affine heads, holding layer, input normalization, model-specific penalty
and training algorithm fixed. Reproduce old coefficients byte for byte.
Require all four native fits to qualify on the 256 original qualification
rows with at least 65% paired coordinate ranks, at least 10% lower MSE
than cut, and all cuts tied. Prior data are public development inputs.
Use the captured 183 inputs for a spent first-position comparison. Also
match penalties (.001 and .03) and compare train-only PCA restricted
to 768 features on both sides for each penalty. All live runs use the
original full feature counts. All diagnostic fits precede blind data.

Both first states are retained with each private operand. The operation
does not enter the recipient network. It is implemented in the affine
head. Therefore compare both laws on each identical first state. The
second model receives different bridges. Do not infer a component cause
from final MSE alone. No new masks, tokens, server or guest changes.
