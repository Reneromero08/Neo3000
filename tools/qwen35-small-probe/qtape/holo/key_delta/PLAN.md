# Remove a key projection in the actual downstream receiver

Local, public, tokenizer-free arithmetic test only. Preserve the sealed
Cross-167 code and result. Use its real Qwen J32 deliveries, alignment,
signed late probe, all twelve MPNet blocks (four singleton prefix blocks,
eight paired blocks) and Dw score. No semantic, tape or scaling claim.

On a two-slot block the key term is (x0 Wk + b) - (x1 Wk + b).
Compute (x0 - x1) Wk once. Preserve learned relative bias, both attention
directions and all nonlinearities. Do this only after the first interaction,
where late probes have already changed states. Preserve the original layer
4 so reusable independent projections remain cacheable. Both paths may
discard the unobserved terminal slot. Measure the key work separately.

Use the first 1,024 original neural rows (all primary rows) in batches of
16. Also compose the first 128 messages with the next row's signed probe
rotated by one coordinate, cyclically within that panel. Freeze both here.
Run the original path before the candidate. Compare against unlimited
exact memoization of each dense key input, including repeats within a pair,
across all signs and batches. Give the cache free storage, no lookup cost,
and no eviction. Count every candidate row, even repeats. If key work
does not fall, reject the mechanism. A compact solver allowed to use this
identity can match it. Do not claim a lower bound against general algorithms.

Require maximum absolute errors at most 1e-10 per receiving coordinate,
1e-8 per score, unchanged signs, identical scores rounded to binary32,
and no nonfinite results. Keep all receiver arithmetic binary64 after
the original input sensor. Report raw binary64 differences. Preserve
the dense path for bitwise consumers. Run a separate first-batch cut,
wrong-key and restoration control. Charge counts and report paired
timings as descriptive only. No tuning, refit or substitution of rows.
