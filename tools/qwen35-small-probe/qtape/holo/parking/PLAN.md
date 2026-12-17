# Can serving an interruption avoid a full prefix replay?

Independent position-controlled replication, 16 December 2026 Arizona. Zero verified fresh
inference omissions. One run, no tuning. This tests a second execution
of a real Qwen prefill under checkpoint pressure, not a novel input.

A single context must finish unrelated request B while A is suspended.
A continuation then requires the exact A state. Sixteen other suspended
clients must survive. Workload analogue: interleaved sensor streams
with a priority interruption. Use zero-based rows 139 through 277 of the unlabeled scikit-learn
digit images projected into continuous embeddings by the pinned sign
map. Sixteen histories of eight input rows, A of eight, B of one,
two successive A continuation rows. Use the same next input on another
owner as a causal negative control. Never tokenize or use a server.

One fixed checkpoint payload allocation of 16 times the measured full
eight-position serialized state length, plus at most 1 MiB explicit codec
workspace including the length index. One active context and fixed
model. No file spill or extra checkpoint buffer. This is a hard limit
on this storage arena. Report the separate whole-service peak, including
the runtime and any internal staging. One 5 GiB CPU job, zero swap,
360-second maximum and 10 GiB initial host reserve.

The original experiment is consumed at a91ce5f. Its failed native
replay is preserved in a61101c. The implicit M-RoPE embedding input
could read uninitialized positions. Here explicitly supply all four
planes (t,t,t,0), assert the plane count, and require exact A/B/A
replay before any lending. Test disjoint source rows. The previous
run never reached a loan or compression. No capacity or quality
adjustments. If the control fails, stop. Require the complete A
checkpoint digest before and after reload. Count the preflight as
three additional model calls. No reuse of old experimental outcomes.

1. Full native bank. Serve B by clearing the only live context, then
   replay A once. This is the conventional fixed-format policy.
2. Borrow the same occupied bank exclusively. Byte-shuffle 64 KiB pages
   and DEFLATE at level one, retaining raw pages on expansion. Stop
   after the first whole owner that makes enough room. Use the gap for A only if it fits. Deserialize after B and check the complete
   round trip. Expand backward and verify the bank digest before reuse.
3. Stronger ordinary policy. Independently regenerate the sixteen clients
   as setup, immediately pack each on admission, never rewrite earlier
   packed owners to admit A. Same capacity, codec, restoration and input.
   Charge setup separately. Also expand this bank for the same digest.

Compare the actual number of full 24-block calls after bank setup. Require
matching digests of the entire 1024-word outputs for A, B, both A resumes
and owner reuse. Require the owner to change the answer on the same next
input. A fitting tail eliminates one eight-position replay against the
native policy only. An identical ordinary result ends any exclusive
advantage claim. No inference from single timings. Do not retry a
failed measurement. Software loan only. No arbitrary-content guarantee.
