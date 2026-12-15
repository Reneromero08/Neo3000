# Lossless HOLO and V12 continuous observations

See [the archive report](../../../../HOLO.md). This opt-in probe leaves the
production runtime and AGS sources unchanged. It uses a private six-thread
CPU worker on CatCAS and a single TCG vCPU per V12 guest. No server.

## Weight gate · neo-holo-v12-weights-20261215

Starting point `d5bbfa8`. The pilot and its exact bitstream are pinned in
`holo.py` and `tape.py`. First compare the complete unpacked stream with
the independent GGUF SHA-256. The additional per-block digests must agree
again before any later random read. No low-rank substitution or rounding
of stored weights is permitted.

The public OP 44 graph now emits all four signed 576-bit accumulators from
each projection leaf. Eight profile groups and one weight group fit in a
single 11-node program, including the two alternative final consumers.
Read a four-row group at offset 519689120 (the first four mixed QKV rows).
Use its fourth BF16 row widened to F32 as input, and repeat the group nine
times as a wiring control. This is deliberately a self-dot calibration.
Each enabled result must equal an independent dyadic dot. Require the
same values from two initial dirty tapes, a changed mid-loan hash, return
of the complete 16 KiB tape including the eight bus words, the recomputed
IR trace, and a change in OP 43/45 destination with all writes suppressed.
No model forward or semantic claim in this gate.

The projection temporarily uses 4,608 bytes of seeded dirty guest storage.
The weights are read-only operands. Seeded bytes, the physical frame
of the VM, the archive block cache and the dense tensors materialized
during model loading are different things. Only the loan and bus are
restored. Duplicated operands and direct post-execution checks count as
ordinary classical evidence. Boot packets remain in private CatCAS runs.

## Embedding gate · neo-holo-embeddings-20261215

Require the sealed weight gate. Compare the same graph ending at the
final normalized hidden state on six independent 1,024-dimensional
Gaussian observations (seed 120815, standard deviation 0.02). Each
observation has position zero and no token IDs. Clear recurrent and KV
state first. Replay observation zero after all six and require exact
equality. Use separate dense and HOLO workers in that order. Compare
every float by digest, require finite and distinct responses. Only
the control opens the original. The archive path must supply over 1 GiB
via checked reads and consume less than three file lengths. Both paths
materialize normal CPU tensors. This isolates the loader and state reset.
