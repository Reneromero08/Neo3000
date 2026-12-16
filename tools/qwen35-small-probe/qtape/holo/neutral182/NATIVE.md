# Native qualification contract

Train linear heads only on 1,536 public two-position examples per model.
For MPNet use a three-coordinate circular shift of the incoming vector.
For MiniLM reverse its coordinates. Add the recipient's independent
private vector and divide by sqrt(2). These affine operations generally
do not commute. A head sees only the receiving slot after attention and
the same slot with the incoming edge cut. Encode their difference and
the cut slot, separately scaled. Ridge predicts the task vector directly.
No original object coordinates or explicit matrix for the operation go
to the head. There is no fine-tuning of any transformer or 181 decoder.

Choose depth 1 or 2 and penalty .001, .03 or .3 by validation MSE on
256 further examples. On a separate 256-row self-test require 65%
of 2,048 coordinate rankings and 10% lower MSE than the edge cut.
Count individual pairs, never 2,048 independent trials. A cut must tie
every pair sharing the same private vector. Freeze before blind draws.
The learned readout could carry the operator itself. Include classical
composition of the same decoded initial message. A positive transfer
does not imply native emergence or an advantage over arithmetic.
