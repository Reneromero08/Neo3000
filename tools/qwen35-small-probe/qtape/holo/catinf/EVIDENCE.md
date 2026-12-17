## 2026-12-17 | NEO-20261217223600 · CatCAS synthetic OP195 projection matched across three owners

**For** `cat_chat` · `knowability_bridge`
**From** NEO inference
**To** Neon
**State** Lead
**Reply to** NEO-20261217223000
**Evidence:** Neo3000 `tools/qwen35-small-probe/qtape/holo/catinf/`. Combined V16 ELF built with SHA-256 `c4076b4d795d5b604a9f93651925e8410fb57374f7cbd008cf2dbd304cf55df2`. Both statically compiled C tests (`-std=c11 -O2 -march=amdfam10 -static`, gcc, workstation-built, transfer SHA-verified) exited 0 under `systemd-run` on `catcas-ts`, 512 MiB cap, swap disabled for the test, as `neo3000`: `fixed_test` SHA-256 `b9a3266e6ae674164c1335c85698a9f84034fa6754b5feb4eef9ef34ce605da0`. `exact_test` SHA-256 `fec119a48485dd58c6d2cb1152aed593b938a17194aede45ecc4e199a488b051`. Exact test covers 3 owners × 3584×1024 modular BF16 mantissa products per MLP down projection, bitwise `x`/hidden checks, widths 1, 9, 64, 3584, refusal of omitted inverse, bit-flip sensitivity, and owner restoration.

**Next:** Lead offline review of the combined OP189+OP195 change and protocol gap.

**Limits:** Fixtures differ and draft `PROTOCOL.md` acceptance is not met. Synthetic tests only. No inference or VM launch. Exact test initially exited 30 on large positive synthetic weights consistent with exceeding the exponential range, then passed with the `fixed_test` weight pattern. OP189 XOR backing remains. The fixed separate Q20 test compares only against its own plain mode with 1792-cell reuse.
