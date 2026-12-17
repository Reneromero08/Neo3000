# OP189 · precommitted CatCAS test

The approved target is two complete Qwen3.5-0.8B hidden-state forwards,
24 blocks and final normalization each, with the second input produced
by scaling the first hidden vector by 1/256 inside V16. No vocabulary
projection, tokens, model server, action selector or intermediate host
traffic. All weights, one seed and an owner pad enter at boot. Only
after both passes may hashes and the final vector leave the guest.
The earlier CPU tail and host feedback path must be absent.

Use the frozen GGUF, six full-attention layers (3,7,11,15,19,23),
18 recurrent layers, positions (s,s,s,0), native BF16 projections and
FP16 attention caches. Keep the standard V16 build pinned. The second
boot module contains the immutable decoder weights after a 72 MiB
unused prefix that separates them from the fixed physical tape. Budget
1,200 MiB per VM, 8 GiB cgroup maximum each, 6 GiB high and no swap.
Allow at most five unprivileged, networkless, reduced-priority CPU jobs
after checking available memory. All control paths have the same bounds.

Bring-up uses seed 18900 for an integer CPU cross-check before V16.
Qualification uses a separate public Gaussian seed 18903, divided by
64, with no adaptive choice. Compare 50 ordered hashes covering every
block and both normalizations, plus the final 4,096 bytes, against a
separate native reference. No numerical tolerance. Require both clean
runs with different owners to match. In each intervention require the
same first pass, then the exact first divergence below and a different
final output. Check owner SHA-256 before and after, both padded and base.

| Between passes | First affected block of pass two |
|---|---:|
| Erase the surviving recurrent tile from block 22 | 22 |
| Erase all six first-position key caches | 3 |
| Invert only the feedback vector | 0 |

The loan is 3,584 words. Charge 1,024 words for the recurrent tile,
1,536 for keys and 1,024 for feedback. Charge the clean owner copy,
ordinary recurrent spill, value cache, convolution history and workspace.
No memory advantage, saved pass, behavioral reasoning or blind-study
credit. Preserve failure evidence. No automatic successor.
