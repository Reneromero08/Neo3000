# OP165 · Can a dirty-tape read become a model's next question?

15 December 2026 MST · neo-infinity-165-20261215 · one draw after OP164.
Use the verified snapshot V16 build and the unaltered OP164 primitives
in a separate OP165. Host Qwen3.5-0.8B on CatCAS CPU, same four frozen
HOLO blocks, same continuous camera, same J projection and frozen
43,952-parameter receiver. No tokenizer, text, training, server or GPU.
All scientific services have a 6 GiB high threshold and an 8 GiB limit,
zero swap, low priority and no network. Leave the stable runtime alone.

## Blind design

Draw 32 independent scenes of two-stroke images. Each has 32 enrolled
keys in random physical order. Eight disjoint three-link paths use 24
of the keys. The rest are distractors. The borrower sees a 32-row
numeric table. Each value carries 16 Q24 camera coordinates and a
16-index pixel permutation. After committing the table, supply only
eight continuous initial cues, independently perturbed at magnitude
0.10 and normalized. Carry each reply to a fresh model evaluation. The
first two replies are perturbed views of the next nodes. Only after
the last hop does the guest apply the composed permutation to the
returned image. All three reply batches go straight through the dense
camera and Qwen. Only the final J rows enter the receiver. The guest
returns no routing indices, marker tokens or instructions to the host.
No action changes the intermediate coordinate frame.

Run six loan conditions per scene. Base links carry rotation and
reflection in random order followed by identity. For a middle mutation
swap only the two G destinations per pair. For the order test transpose
the first two actions, leaving every destination fixed. For presentation
permute physical rows. For a second 64-byte address use a fixed
Rademacher projection of the 1,024D hidden state to 32 coordinates in
place of J. Charge the projection separately. Finally replace all eight
middle destinations by the same distractor. Both keys use Q13 nearest
neighbor. Run all three hops on one committed physical loan per condition.
Reuse the restored substrate for unrelated scenes.

The local opening stays outside CatCAS. Only shuffled neutral numeric
operands travel. The controller can infer graph structure and holds a
classical source table. The receiver gets only a random permutation of
the final J rows and a zero control. Mask the weights during the chain
and the model, draw, trace and permutation during prediction. Seal the
full output, receipts and analysis code in Git before opening. Blinding
is procedural with one custodian. Count every scene even on error.

## Preregistered judgments

1. Require the clean direct 32-row solver to agree on every emitted
   Q24 word given identical Qwen addresses. Verify each live digest
   against a second implementation, all returned owners and V16 OP60
   compatibility. Test a wrong logical value before commitment and an
   interruption after one read on public synthetic inputs. Require
   refusal, no answer and exact restoration. Any challenge rank failure
   fails the experiment. Require unchanged final rows under presentation.
2. For the middle intervention use the base and swapped final images
   as two alternatives. For the order intervention use both ordered
   transforms of the same endpoint. A win requires BOTH arms of a pair
   to select the right alternative, with strict target minus foil inner
   product above 1e-10. Require at least 75% joint wins per intervention.
   Test scene means above 50% by one-sided exact sign tests ignoring
   ties, each p < .025, and require the lower end of each paired 95%
   interval above .50. The .50 hurdle is deliberately conservative for
   joint wins. It is a performance threshold, not a randomization null
   for correlated choices. Use 50,000 scene bootstraps, seed 165016.
   Count the eight queries within each scene together. Require at
   least 90% complete intended paths in base, and at most 60% single
   choice accuracy against the base endpoint foil after disabling G.
   Single choices count ties as half. Use the residual head first.
3. Report the linear head, constant answer, alternate hidden sketch,
   raw Q24 direct table, and isolated or missing links separately.
   Reversing the action order tests ordered composition, which is
   programmed in the guest. Do not attribute this algorithm to Qwen.
   Replay equal-budget J and sketch storage, count actual model calls,
   table and projection bytes, audit evidence and private workspace.
   This test can show causal use of a continuous intermediate under
   explicit routing. It cannot show a model is necessary, autonomous
   reasoning, a clean-space win, cross-model transfer or infinity.
