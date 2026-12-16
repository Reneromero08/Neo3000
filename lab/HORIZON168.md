# One million reversible updates to a two-world contrast

15 December 2026 MST · CatCAS · neo-infinity-168-clock

**Every signed answer matched. Borrowing 100 bytes saved zero clean
bytes against the compact control.** The [protocol](../tools/qwen35-small-probe/qtape/holo/horizon/PLAN.md)
tests the arithmetic after the two endpoint images exist. The endpoints
are the 246 released pairs from [OP166](CERTIFIED.md). Ten other pairs
were unavailable. No new inference, unseen scene, language input or
guest execution occurred here.

## What fits in 50 bytes

For two centered Q24 images let X and Y denote the integers and D = X − Y.
Every coordinate has magnitude below 2²⁴ and each row sum has magnitude
at most eight. Reject out-of-domain inputs. A pair of arbitrary late
probes u,v asks for D · (u − v) / 2²⁴.

Store 15 signed 26-bit coordinates and the sum of all 16 plus 16 as
a six-bit unsigned integer. The last coordinate is the total less the
15 stored coordinates. This takes 396 bits, with four unused bits.
Swapping two pixels keeps the total fixed, including when one pixel is
implicit. Swapping the two worlds negates every coordinate and the total.
Replacing both images recomputes these fields. The partial integer sums
fit signed int32 and all probe scores here fit signed int64. Induction
on these three operations gives the exact represented contrast after
**any finite** sequence of valid updates, without retaining prior pairs.
This is a closure proof for a restricted stream. Its input arrives one
operation at a time. It requires neither a clock nor an index of history.

## Why each occupied word returns

For a 16-bit word z let F(z) be the XOR of its two bytes. Let R be
multiplication by x modulo the binary polynomial 0x11b in an eight-bit
field. Let W(b) have bytes R(b), R(b) XOR b. Both maps are linear over
bits and F(W(b)) = b. At entry retain a single clean byte A = F(O) per
original occupied word O. The borrower never receives the owner's
reference copy.

~~~text
live word Z = O XOR W(b)                read b = A XOR F(Z)
replace b by c through Z XOR W(b XOR c)
restore using Z XOR W(A XOR F(Z))
~~~

Linearity preserves the invariant at **each aligned word store**. A
multiword codeword can be torn between stores. Each word still has its
own decodable payload and clearing it is idempotent while the anchors
remain available. Clear all anchors after the words return. Reuse the
same addresses for a different pair, reverse the sign by swapping the
worlds, and clear again. No assumption about the owner's distribution
is needed. This proof assumes synchronized exclusive access, intact
anchors and completed 16-bit stores. It provides no crash persistence,
bit-flip correction or protection from an interleaved writer.

## Measurements

The [serial records](neo-infinity-168-clock.json) include the independent
two-array Python reference, the native C checker, executable and packet
digests, compiler stack accounting and a digest checked against the local
ASan/UBSan replay. Each C run also compares every answer to an expanded
two-image computation. Hashes cover **all** signed outputs through each
prefix, at 1, 256, 4,096, 65,536 and 1,048,576 updates.

| Representation | Incorrect | Ties | Matching prefixes | CPU seconds including checker |
|---|---:|---:|---:|---:|
| Clean 50 B | 0 | 14 | 5/5 | 0.626 |
| Occupied 100 B + 50 B clean | 0 | 14 | 5/5 | 0.801 |
| All zeros + 50 B clean | 0 | 14 | 5/5 | 0.800 |
| All ones + 50 B clean | 0 | 14 | 5/5 | 0.802 |

Each run performed 40,473,610 payload stores during the long loan.
A dirty store is twice the width of a clean one. Additional checks
crossed every 16-bit owner word with every payload byte, verified
linearity on all 65,536 byte pairs and exercised 324 interruption
boundaries per owner across installation, replacement, exchange,
negation and partial clearing. All 972 checks returned the complete
owner plus both guard words and cleared anchors.

Only the payload or anchors occupy 50 clean bytes. Both harnesses
charge 80 bytes for the instrumented C loan structure including pointer,
counters and padding. The compiled update frame is 48 bytes, emit 24,
field 8, answer 56 and the inlined main checker frame 912. The checker
keeps an expanded pair, reference owner, bank of 31,488 input bytes,
SHA state, counters and generator outside the borrower. The 31,588-byte
input file includes the initial occupied bytes. Python used 12.311 CPU
seconds and 15.7 MiB peak, the native group 3.214 and 2.2 MiB peak, per
systemd. Both were restricted to CPU 0 on CatCAS during a separate
neural experiment. Times are single observations and include checks.
There is no model throughput comparison.

## A limit on any exact substitute

Let K possible histories yield nonzero contrasts on distinct oriented
rays, with no external replay and the same future instructions. For two
distinct unit directions a,b, use u = (a − b) / ‖a − b‖ and v = −u.
The two true mixed signs are opposite. Thus an exact answer for every
continuous late query must distinguish the K histories. If all m owner
bits may be arbitrary, exact return must also distinguish all 2ᵐ owners.
With c other bits in total, including any retained control state,
2ᵐ⁺ᶜ ≥ K · 2ᵐ. Hence c ≥ ceil(log₂ K). This counts distinct response
functions, with exact signs and no indifference zone. It gives no
optimality guarantee for 396 bits or for a finite set of binary probes.

The same contrast cannot supply both absolute answers. The worlds
(x,y) and (−y,−x) have identical differences. For distinct nonopposite
unit images, the probe proportional to x+y gives two positives in the
first case and two negatives in the second. The compact solver only
addresses the mixed question. The full raw comparator in [Cross-167](CROSS167.md)
still has the original cameras and graph.

The replayable stream has a small deterministic generator and cycles
through a finite bank. External SHA history, a final digest and a
million updates do not demonstrate increasing useful inference per
unit of work. Every step still requires a new update and an answer.

## Replay without a model

Run from Neo3000 with TMPDIR pointing to an allocated disk payload.
Use a fresh packet filename. The audit excludes timing from equality.

~~~bash
B=tools/qwen35-small-probe/qtape/holo/horizon
python3 -B "$B/audit.py"
python3 -B "$B/reference.py" lab/neo-infinity-166-20261215-taps.npz
python3 -B "$B/packet.py" "$TMPDIR/horizon-input"
gcc -std=c11 -Wall -Wextra -Werror -O1 -g -no-pie -fno-omit-frame-pointer \
  -fsanitize=address,undefined -fno-sanitize-recover=all "$B/clock.c" \
  -o "$TMPDIR/horizon-test" -lcrypto
python3 -B "$B/audit.py" replay "$TMPDIR/horizon-test" "$TMPDIR/horizon-input"
~~~

## Publishing a valid answer · follow-up 170

The [edge test](../tools/qwen35-small-probe/qtape/holo/horizon/check_edges.c)
verified 8,704 extreme updates and inverses. My first disabled-write
test expected a read of zero before installation. It failed. Initial
zero fields encode a **biased sum of −16**, producing −32 on that
specific probe. The original experiment always installed before
answering. Its result stands. The corrected disabled control checks
the actual wrong sign and the original borrower remains unchanged.

A [separate guard](../tools/qwen35-small-probe/qtape/holo/horizon/publish.c)
uses the four previously spare bits. Entry gives zero. Clear the nibble
before touching a field. Publish 0xA in the last aligned store, then
clear it before returning the owner. An interrupted replacement before
the first write still exposes the old committed data. After invalidation
a query refuses and leaves its output word untouched until publication.
That follows by induction on stores because all data writes preserve
the high nibble. The two extra stores per modification buy validity at
a fixed 50-byte payload. The close operation also invalidates first.

[CatCAS evidence](neo-infinity-publish-170.json) covers six occupied
buffers and one clean control. The checker tried every stop count
in installation, replacement, each ordered transposition and both
world orders at 17 extreme sums. Each arm exposed 8,721 valid old
answers, blocked 345,967 invalid reads and committed 8,738 new
answers. All 363,426 cases per arm included immediate unrelated reuse.
Across all seven arms that gives **2,421,769 blocked reads** and
5,087,964 close checks, of which 4,361,112 checked occupied storage.
The six processes used 6.164 CPU seconds and peaked at 11.8 MiB as a
group. The local sanitized replay reproduced every count.

The [gate contract](../tools/qwen35-small-probe/qtape/holo/horizon/PUBLISH.md)
requires exclusive access and a live handle. This is a protocol for a
single borrower. It offers no protection against a forged flag, corruption,
simultaneous readers or loss of anchors. This experiment uses native CPU
memory. Integrating the nibble in a guest would require fresh validation.

~~~bash
B=tools/qwen35-small-probe/qtape/holo/horizon
for unit in check_edges publish
do
  gcc -std=c11 -Wall -Wextra -Werror -O1 -g -no-pie -fno-omit-frame-pointer \
    -fsanitize=address,undefined -fno-sanitize-recover=all "$B/$unit.c" \
    -o "$TMPDIR/$unit" -lcrypto
done
"$TMPDIR/check_edges"
python3 -B "$B/publish_run.py" replay "$TMPDIR/publish"
~~~
