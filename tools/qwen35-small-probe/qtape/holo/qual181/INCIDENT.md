# 181 · Spent-input qualification incident

At revision 603f967 the CatCAS controller returned 16 qualification tapes
on the spent Study 180 panel but failed before publishing arrays or the
final receipt. Both a positional payload and a keyword for parameter
digests were named arrays. The started ticket remains in place. The
journal reported a TypeError at the publish call, exit 1, no swap. No
claim or score uses this attempt. No new blind data existed.

For a separate preflight under recheck, change the digest field to
weight_hashes, use the first 256 archived Study 179 two-stroke messages,
new probes from seed 183401 and owner seeds 18201–18216. Require exact
repeatability of both copies and the historical decoder output. Frozen
weights, operation cues, decoder, firmware and qualification thresholds
are unchanged. The full publication path is exercised before blind work.
