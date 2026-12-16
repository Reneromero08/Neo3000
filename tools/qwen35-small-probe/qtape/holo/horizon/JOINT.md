# Public realignment · neo-infinity-joint-171

This is a question-design check on the already opened Cross-167 archive.
No fresh evidence for a decoder, model call or trial. Run before choosing
a neural mechanism. Keep the MPNet rejection fixed. The aim is a question
where even a perfect single camera gives exactly chance conditional on
availability, and to measure the price of that condition.

For each scene take the four paths with original query indices 0,2,4,6.
Each has two destinations, given by the two different middle graphs.
The four endpoint-index pairs are disjoint. Form all six unordered pairs
of these paths. For each pair use 64 independent pairs of public binary
unit probes from NumPy PCG64 seed 171016, one bit per coordinate for
each 16-vector. Zero maps to −1/4, one to +1/4. The study unit for
resampling remains a whole scene.

At a given pair of probes retain an entire 2 by 2 grid if both paths
individually change sign when their graph changes and all four true
magnitudes exceed 1e−8. The target in a cell is the product of the two
signs in that cell. Keep all four cells together. If any of the four
endpoints is missing, the entire grid scores zero for live methods.
Report the number lost at both filters. Score direct frozen residual,
linear and raw estimates by the product of their signs. Give no credit
to estimates with unresolved factors. Also count grids with four strict
wins, and grids where both sign factors are independently correct
throughout. Two reversed factors can cancel in the product. Resample
32 scenes together 50,000 times with seed 171017. Control confidence
intervals describe this archive only.

For every accepted grid and each fixed choice on either axis, test
both labels exactly once over the other axis. Check that this property
survives the real availability mask. Check the raw solver on all
eligible grids. Demonstrate a failing one-cell deletion. Answers to a
future neural test may depend on the two observed images and probes.
They may never receive the hidden choices, order within a grid,
shared batch context, selection bits, row identifiers, later evaluation
labels or the unselected alternatives. The receiver stays frozen.
