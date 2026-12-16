# NEO ∞ · Does MPNet use Qwen’s message to answer a later question?

15 December 2026 MST · CatCAS · neo-infinity-cross-167

**Reject this handoff.** With both paths available every change in
world changed the MPNet query state. Only one of the 496 such
comparisons changed the sign of the score. The model got zero of
234 required opposite-sign pairs right. Supplying the camera directly
to MPNet also failed. The frozen J decoder retained more useful
information on this task than this particular continuation extracted.

[Predicted scores and locked tests](neo-infinity-cross-167-results.json)
· [Exact arithmetic](neo-infinity-cross-167-exact.json)
· [Q24 certificate](neo-infinity-cross-167-rounding.json)
· [Fixed-space sequel](HORIZON168.md)

## The intervention

The [prior public grid](../tools/qwen35-small-probe/qtape/holo/receiver/BRIDGE.md)
exposed a problem with using a score change as proof. On four probes,
MPNet's scores depended on both the message and the probe. Varying the
message never changed the sign for any probe. A second problem is
algebraic. The alignment followed by its inverse reproduces any J vector
even if no transformer is executed. Neither observation tests usefulness.

This [registered test](../tools/qwen35-small-probe/qtape/holo/receiver/PAIRED.md)
therefore intervenes on both sides of a handoff. A path in a synthetic
world has three transitions. Changing a middle destination changes which
image arrives at the end. The two worlds share their initial observation
and their programmed pixel actions. Write x and y for the correct final
images. After the sender finishes, draw two independent unit probes u
and v. The same pair is used in both worlds. Let S(A,u) be the score for
the first world under the first probe.

~~~text
predicted difference  = S(A,u) − S(B,u) − S(A,v) + S(B,v)
intended difference  = (x − y) · (u − v)
~~~

The primary decision compares their signs. If S is a sum of a message
effect and a probe effect, each term occurs once with each sign and
the result is exactly zero. A nonzero result could be an arbitrarily
bad interaction. The predicted direction must follow a new target,
beat the edge cut and survive comparisons with substitution of each
input. Correct ordering still allows an arbitrarily large additive bias.
The absolute criterion separately counts questions where the two true
signs differ and requires both signs to be correct.

## What crossed between models

1. On the [V16 OP166 loan](CERTIFIED.md), Qwen supplies 32 continuous
   dictionary keys. At query time the first cue is supplied externally.
   Subsequent cues are the guest's actual preceding replies. Each
   admitted key must match a unique Q14 camera witness. An exact repeated
   camera can reuse an address while the guest rereads the current value.
   Five tables share the loan. A separate loan permutes the base graph.
2. Four BF16 HOLO blocks of Qwen3.5-0.8B convert each completed final
   image to a 1,024-dimensional hidden state, projected to 32 J coordinates.
   The host retains the classical transcript and can see the operands.
   The sender never receives the later probes. The numerical inputs
   contain no vocabulary IDs, text, prompts or external write tags.
3. MPNet receives a shuffled J vector and a probe. The previously frozen
   scaled orthogonal map lifts J into its 32-dimensional subspace after
   block four. The remaining 736 coordinates relative to that subspace
   are unknown. The signed probe goes through four singleton blocks.
   Blocks five through twelve exchange information via attention.
   Only the difference between the two signed final query slots reaches
   the frozen Dw functional. MPNet uses FP32 camera inputs and weights
   with FP64 computation.
4. A second pass cuts all eight object-to-query attention edges. At
   entry the query is independent of the message. Under the cut each
   layer reads only its own query value, followed by operations local
   to that position. Inductively it stays independent of the message.
   Check the signed query-state hashes as well as the scores.
5. Separate processes run the explicit-camera MPNet baseline and the
   frozen 43,952-entry J decoder. Its two heads supply image estimates
   for an ordinary dot product. The compact raw solver also has the
   original graph and cameras. This comparison tests whether the whole
   architecture is necessary on this family.

The same custodian controlled sender inputs, release and opening.
Access restrictions, ordered Git commitments and replay document the
procedure. Independent custody and hardware attestation remain open.

## Registered result

The decision uses 32 fresh scenes of eight related paths. Two paths
completed in 248 of 256 cases, or 96.875%. Ties within 1e−8 receive
half credit for a single comparison. Missing predictions receive zero
credit, including on ties. Both answers must be strictly correct for
joint credit. The intervals use 50,000 whole-scene resamples with seed
167016. They describe variation under this sampling procedure.

| Method | Mixed / 256 | Mixed 95% interval | Ranking / 512 | Signs / 1,024 | Both / 234 |
|---|---:|---:|---:|---:|---:|
| Qwen J → MPNet | 111 | 36.72–50.00% | 245 | 530 | 0 |
| Attention cut | 124 | 47.07–49.61% | 248 | 475 | 0 |
| Next lane's message | 144 | 51.17–60.94% | 246 | 529 | 0 |
| Next lane's probe | 117 | 39.84–51.56% | 242 | 497 | 0 |
| Explicit endpoint → MPNet | 128 | 43.75–56.64% | 252 | 532 | 1 |
| Frozen linear J → dot | 161 | 57.42–68.75% | 321 | 673 | 92 |
| Frozen residual J → dot | 169 | 60.16–71.88% | 342 | 728 | 99 |
| Raw graph and cameras | 256 | 100–100% | 512 | 1,024 | 234 |
| Raw with middle operation disabled | 171 | 62.11–71.48% | 368 | 798 | 109 |

The disabled operation is exploratory. It replaces B alone while holding
the original intended outcome fixed. It leaves enough information to
beat a naive 50% reference, another reason to retain strong controls.

| Registered direction | Effect, percentage points | Paired 95% interval | Scenes + / − / tied | One-sided sign p |
|---|---:|---:|---:|---:|
| Against 50% | −6.64 | −13.28 to 0.00 | 9 / 17 / 6 | .96224 |
| Against cut | −5.08 | −11.72 to 1.56 | 12 / 17 / 3 | .86753 |
| Against wrong message | −12.89 | −21.48 to −4.30 | 6 / 19 / 7 | .99796 |
| Against wrong query | −2.34 | −10.94 to 6.64 | 12 / 13 / 7 | .65498 |

The threshold required 90% completion, 65% accuracy with lower bound
above 50%, gains of ten points with positive lower bounds, and four
p-values below .0125. Only completion passed. No reversal of orientation
or promotion of a control is allowed. The secondary criterion required
65% joint success with lower bound above 50% on at least 128 discordant
questions across 24 scenes and 70% single-sign accuracy. All 32 scenes
contributed. The actual rates were 0% joint and 51.76% single. The
bootstrap [0, 0] for zero observed successes does not bound the rate
on future scenes.

## Where the signal went

* The uncut final signed query states differed across worlds for all
  496 completed comparisons. Cutting attention made the query hashes
  and scores identical in all 512 comparisons, including placeholders.
* On the completed pairs the sum of squared half-differences divided
  by the sum of squared half-differences and squared half-sums was
  **0.06708%**. This describes energy in the scalar readout only.
  A large common term can mask a useful interaction. Here even the
  mixed contrast that cancels an additive common term failed.
* [Independent arithmetic](../tools/qwen35-small-probe/qtape/holo/paired/exact.py)
  reconstructed the two diagonal reflections, recovered the shuffled
  primary scores and treated the stored floating values as exact
  rationals. All registered point counts matched. The smallest true
  mixed magnitude was 0.000688297 and the smallest admitted predicted
  magnitude was 0.89757. No admitted mixed decision was a tie. This
  checks cancellation in the final arithmetic. It cannot certify real
  valued transformer activations.
* Direct-camera failure weakens any explanation confined to the
  alignment or missing dimensions. The data do not identify which
  MPNet layer, positional convention, camera or scalar functional
  caused the failure. The comparison uses a fixed readout and says
  nothing universal about MPNet or another downstream task.

## Separate precision check

A supplementary [50-byte control](../tools/qwen35-small-probe/qtape/holo/horizon/late.py)
was locked after launch and before opening. It uses the raw solver's
Q24 endpoints and the packing identity in [Horizon 168](HORIZON168.md).
Rounding each image introduces at most half a unit per coordinate.
Thus the mixed error is at most 2⁻²⁴ Σᵢ |uᵢ − vᵢ|, at most 2⁻²¹ for
unit probes. The checker verified rounding and the tighter inequality
on the actual binary values with rational arithmetic. The largest
observed error was 1.291e−7 and the largest bound 3.602e−7. Subtracting
each bound and the 1e−8 decision tolerance left at least 0.00068808.
All 256 raw signs were certified, including all 248 cases where both
actual tape endpoints matched. No missing neural response was filled.
The 50 bytes hold only the difference after obtaining both endpoints.
The graph and original cameras cost extra and individual absolute
answers generally require additional information.

## Provenance, resources and closure

The Git history records protocol 9b4f32a, implementation df898ab,
[precontact filesystem repair](../tools/qwen35-small-probe/qtape/holo/paired/DESIGN.md)
188ac9e, both seed commitments 5c4bf36, sender archive 48135d7,
late packets c5660dc, sealed predictions d4e224c and opening with
results 54236fd. The owner write was completed from its original
staged bytes on fuseblk. There was no redraw. The same custodian can
reconstruct every draw after opening. This panel is spent.

The latest verified AGS V16 source was 46728c4ff32d2736611d71b59f57926fb26c7c10.
The release verifier, four release checks and rebuilt guest hashes
matched the previously commissioned OP166 extension. The trial had
18 low-priority 128 MiB TCG boots, ten compatibility and eight for data.
Each data boot served four scenes with two loans each. All **64 loans**
closed and every tape digest returned. The sanitized host replay checked
the 73,728 reply words, complete returned bytes, guards and cleared
state. All 4,550 admissions were correct. The first differing operation
preserved every earlier prefix. Changing presentation retained decisions
and terminal J. The contact inherits [the OP166 fault boundary](CERTIFIED.md).
No new power-loss or corruption claim follows.

| CPU role | Elapsed seconds | Peak group bytes | Physical work |
|---|---:|---:|---|
| Guest and HOLO sender | 284.28 | 1,747,759,104 | 4,586 Qwen positions |
| MPNet including substitutes and cut | 1,017.92 | 462,036,992 | 3,072 signed probe pairs and 1,024 cuts |
| Camera → MPNet | 492.31 | 459,862,016 | 1,024 signed probe pairs |
| Direct heads | 0.48 | 22,683,648 | 512 J rows, reversed and independent checks |

Qwen performed 1,024 enrollments, 2,052 query encodings, 1,502 terminal
encodings and eight reference calls. Of the 4,578 nonreference calls
2,638 inputs were distinct. All 2,532 saved query calls occurred on
the five-table stream. A conventional cache matched 61,440 reply words
on that stream with 800 queries versus 1,288 for the guest. The Q14
witness alone completed all five sets of 256 paths without an incorrect
admission in offline replay. Live J matched independent integer replay
and differed from dense by at most 4.59e−8 per coordinate.

MPNet ran 8,192 singleton signed query positions and 1,024 singleton
camera positions through four blocks. It ran 5,120 signed continuations
of four positions each through eight more blocks. Independent recomputation
added 32 signed query and four camera prefix positions, 12 inverse solves
and 16 signed continuations. Maximum independent state error was
5.22e−15 and score error 1.36e−10. Both direct heads agreed with
independent evaluation within 2.23e−16 and preserved order under reversal.

The services ran without a network, with 6 GiB high, 8 GiB maximum,
zero swap and zero OOM events. The two five-worker MPNet services
overlapped. Partway through the run individual worker affinities were
distributed over all six CatCAS CPUs to reach isolated cores. This
changed scheduling only. Timings are unsuitable for a relative speed
claim. The direct predictors, Qwen interface, Dw and alignment stayed
fixed. No text, tokenizer, server, training or GPU was used.

Guest costs include an 8,192-byte loan, 16,384-byte tape, 16,384-byte
reserved snapshot, 9,304 bytes static leaf state and epoch/outer stack
frames of 1,120/144 bytes before callees. The HOLO transport moved
1,537,627,008 bytes. Guest serial input/output were 1,499,776/309,696
bytes excluding fixtures. The five retained NPZ archives occupy
11,050,644 bytes. Group peaks include runtime state. Receipts and
classical traces remain. Process exit discarded ordinary neural state
and allocators. No heap rollback, fresh-work ratio or unbounded
inference has been demonstrated.

## Offline replay

Run from the Neo3000 root. The first commands need Git history, Python
and NumPy only. They verify the existing opening without running models
or drawing new inputs. For the full leaf test point KB to the pinned
AGS knowability_bridge folder and TMPDIR to managed disk storage.

~~~bash
H=tools/qwen35-small-probe/qtape/holo
python3 -B "$H/paired/custody.py" verify
python3 -B "$H/paired/analyse.py"
python3 -B "$H/paired/exact.py"
python3 -B "$H/horizon/late.py"
gcc -std=c11 -Wall -Wextra -Werror -O1 -g -no-pie -fno-omit-frame-pointer \
  -fsanitize=address,undefined -fno-sanitize-recover=all \
  -I "$KB/v11_modular_core" "$H/certified/check.c" -o "$TMPDIR/interactive" -lcrypto
python3 -B "$H/paired/test_cross.py" "$TMPDIR/interactive" -v
python3 -B "$H/receiver/test_continuation.py"
python3 -B "$H/receiver/test_paired.py"
~~~
