# Conditional correctness under a fixed address dictionary

This proof applies to [OP166](certified.c), a single writer and
uninterrupted verified operations. It assumes a fixed model, camera,
numerical implementation and physical key order for the entire loan.
The table values can change on every edit. It does not assume
injectivity of the model.

## Address invariant

Let q be the exact 16-word Q24 camera input to one hop. Let P(q)
encode the image with the frozen four-block Qwen, project to J, round
the normalized vector to Q13 and take the first closest Q13 key in
the enrolled order. Assume this function is deterministic and total
on the measured inputs. The checks reject a nonfinite or zero-norm
projection. The host is trusted to run the pinned computation. A
transport hash cannot prove the origin of a model call.

A nonempty cache entry stores precisely q and P(q). Initially the
storage is zero. On a miss the program invalidates that entry before
requesting a proposal. The only operation that creates a valid entry
copies the current 16 words and the admitted proposal. A hit requires
equality of every one of the 512 input bits. Hence its stored row
equals the result of a fresh call. A change smaller than the Q14
witness resolution is still a miss. Different inputs that quantize to
the same J address are misses too. A refused or inactive lane never
uses another lane's evidence. The dictionary is immutable until the
guest clears all entries. Changing the camera, model, dictionary or
arithmetic requires invalidation.

Both hits and misses run the same [Q14 test](../chain165/GUARD.md).
The initial cue is supplied as a Q24 observation. After the first read
the guest computes every witness from its own preceding reply. The
host supplies no second observation alongside the proposal. Under
the calibrated radius assumption, a unique admitted row must be the
intended row. Multiple candidates, no candidate or a disagreeing J
proposal yield a refusal. The first refusal sets the image to zero,
precludes every later query in the lane, and contributes no utility.
Queries are separate from table installation, verification and clearing,
which necessarily read record values.

This is conditional source attribution. An out-of-envelope cue can
be indistinguishable from another source. The alias test supplies
identical observed words in two lanes with different source intentions.
No deterministic function of those words and the common dictionary
can recover both intentions.

## Effect of editing the table

At the start of each epoch the [owner inverse](../natural/PROOF.md)
establishes a representation of the current rows X on the original
occupied image D. Write K for the 32 binary spreading rows and U for
their checked right inverse. Bitwise over GF(2),

~~~text
physical = D xor transpose(K) X
anchor   = transpose(U) D
read     = transpose(U) physical xor anchor = X
~~~

Installing the next X' by single-row replacements preserves this
identity without a history log. Full installation covers every row.
An independent digest of the requested payloads must agree with the
logical readback before any query is accepted. The guest also checks
a full physical digest after each query batch before release. This
detects the injected failures. It cannot defeat a dishonest writer
that changes the source and commitment together.

Assume fresh and cached execution start an epoch with the same X',
initial cues and identity pixel actions. Each active lane sees the
same q. Its proposal and admission therefore coincide. On success both
read X' at that row, even on a cache hit, compose the same action,
and emit the same next image. On failure their stopped states agree.
Induction over the three hops proves identical endpoints, including
interventions where an unchanged address now holds a new value.
Induction over edits preserves the cache invariant because P does
not depend on X. This argument applies to arbitrary finite lists of
such edits provided the assumptions persist. The binary executes five
edits on a main loan and one on a control loan.

Clearing current rows by the same inverse recovers D. The guest hashes
the restored owner before the outer mask reappears. The host replay
compares the entire seeded tape and guards. A mid-write power loss,
a corrupted dual or a compromised controller lies outside this proof.
Superseded payloads are discarded. The receiver consumes classical
terminal vectors. Neither prior messages nor the process heap are
reversibly reconstructed.

## Limit on inference leverage

For each completed lane a full walk costs three address evaluations
and one endpoint evaluation. The optimization can avoid at most three
of those four. For any sequence of edits with positive useful utility,
the terminal call alone gives a fresh-position floor of one quarter
against the same full-walk baseline on completed lanes, before common
preparation, verification, transfers and output. The baseline also
admits the very same cache on a conventional table. Repeated fixed
hardware reuse establishes no asymptotic advantage over it.

There is a second bottleneck. For arbitrary images and message values,
the OP164 injectivity bound still charges the clean projection bank.
The restricted synthetic family admits a smaller raw table and explicit
composition. Any future claim about leverage must use a task whose
compact solution and informational bottleneck have both been measured.
This experiment tests safety, utility and a count of model calls.
