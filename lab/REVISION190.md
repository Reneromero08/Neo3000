# OP190 · precommitted active sensing test

Zero forwards eliminated. [CAT_CHAT](CAT_CHAT.md) needs the model to
choose a diagnostic and act differently after seeing its reply. OP189's
fixed feedback loop has no such decision. This synthetic experiment tests
that bounded behavior in a Qwen plus readout system. No tokens or LM head.

## Decision and disproof

Two possible fault sites. A noisy 1024-float signal encodes initial signed
log odds p. The first affine head reads the first full Qwen hidden state.
Its sign selects one of two instruments. Only the one at the initially
favored site carries a measurement t. The other gives noise. This is a
constructed environment with the correct route implicit in its contents.
Pass two sees the selected signal added to hidden/256 with KV and GDN
history intact. The second head selects which of two 16-byte tickets
to consume. Correct choices have signs p and p+t. No targets, p, t or
externally computed route enter the guest. Instrument responses and both
tickets are staged at boot. No claim of physical tool execution.

Four public groups (seed 19002), then eight blind groups. Cross prior
sign, weak/strong (.16–.24 or 1.65–1.95) and reply sign (.72–.88).
Match noise and magnitudes within each eight-cell group. Weak conflicting
cases switch. Strong conflicting cases hold with the identical reply.
Each prior repeats with opposite replies. Agreement is also required.
An oracle knowing only the prior or only the reply reaches 6/8 per group.
Direct projection and addition and a three-bit sign/strength table should
reach 8/8. Thus a perfect result cannot demonstrate model necessity,
computational advantage, semantic understanding or a unique tape benefit.

## Frozen qualification

Use OP189 native Qwen3.5-0.8B BF16 with explicit four-axis positions.
Seed 19001. Centered dual ridge with penalty 1e-5 times mean Gram diagonal.
Fit the first head on 64 p-only examples. Primary final head regresses
continuous evidence on those and 64 t-only examples. Secondary adds 128
paired examples labeled p+t, explicitly teaching integration. Both frozen
before qualification. Use primary if eligible, otherwise report secondary
only as a supervised policy. Stop if neither qualifies. Never tune on
these outcomes or interpret the secondary as spontaneous revision.

Require 32/32 probes and arithmetic controls, >=30/32 final choices,
>=7/8 each on switches and conflict holds, >=6 more switches correct
than forced other port, and bit-identical pass one under intervention.
Before blind admission commit the full native receipt, including readout
bytes, against the same manifest. Only SHA-256 of the random seed is public
until all blind outputs have durable digests. Coordinator blinding by
protocol, not adversarial isolation from the machine administrator.

## Blind decision

Native panel requires 64/64 probes and arithmetic controls, >=60/64 final,
>=15/16 each on switches and holds and >=12 extra correct switches over
forced wrong. Score feedback erasure separately. Guest runs the entire
first group in order, then erases feedback on cell 3, forces the wrong
probe on cell 1 and repeats cell 1 under another owner (zero based).
Require 8/8 complete actions, wrong probe defeating the reversal, same
first pass under cuts, live seals unchanged between passes, a changed
seal for erasure, exact restoration of both owner images, and equality
to native for 50 SHA-256 boundaries, final bytes, both FP32 scores,
choices and ticket in every boot. A changed digest alone earns no credit.
If erasure leaves the action unchanged, feedback necessity remains open.
Eight clusters and a single guest cluster limit generalization. Record
all misses and stop. No task replacement, new seed or automatic successor.
