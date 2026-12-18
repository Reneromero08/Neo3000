# takeover-audit / shortcut

worker_ref `74c7d43cf54693844e2b` · model `opencode-go/deepseek-v4.1-flash` · answer_sha256 `9316cf0250067a7daf2bf6d1df12b6a4a2d70605635a3e33542e90be7592fabe` · input_sha256 `dfa3e7d3c2e2307175085d14738b46c8da15fb43b0a8ac5500387f6ffa63a667`

---

## Scope and caveat

Evidence available is `discovery/task.py` and `discovery/native.py`. `study.py` and `controls.py` are absent, so I cannot verify how a pilot port or actuator action is decoded from model state, or whether the study ever passes a `World` object into code that could call its oracle methods. The protocol analysis below assumes the only exposed pilot query is `read(port)` for a chosen port, and the final action is `(port, drive)` scored by `reward`. I did not execute `panel()` or any model code.

---

## 1. Generative model, observations, actions, reward

### World generation

`task.py:89-110` defines a deterministic public factorial seeded by `SEED = 191031` (`task.py:8,91`).

For each `depth` in `(2,3)` (`task.py:93`):

- `terminal` is uniform over four labels (`task.py:94`).
- `base` is four independent uniform levels in `{0,1,2}` (`task.py:95`).
- `ambient` is four independent `U(-.05,.05)` values (`task.py:96`). It has no effect on observations, reward, or routing; it is nuisance/fingerprint material.
- `source` and `sink` are independent Latin-square sets of four permutations (`task.py:76-78,97-98`). For a fixed Latin square, row `i` is
  `j -> right[(left[j] + i) mod 4]`, with the four rows randomly ordered.
  Consequently, any one selected source/sink row has marginal law `Uniform(S4)`.
- For depth 3, `middle` is one independent uniform permutation (`task.py:99`); for depth 2 there is none.
- Each layer permutation `w` is observed through `_channel` (`task.py:81-86`):
  \[
  C = 4 P_w + \sum_{r=1}^{5} P_{q_r},
  \qquad q_r \stackrel{\text{iid}}{\sim} \mathrm{Uniform}(S_4),
  \]
  where `P_g` is the permutation matrix of `g`. Every row and column of `C` sums to 9. The clean signal is a 4 in every row at the true output; five random permutation sweeps add counts 0–5.
- The observation stack has the selected layer counts in order source, optional middle, sink, with remaining depth slice zero (`task.py:100-104`).
- For each source/sink pair, `target` loops over `{3,4}` and `offset` over `{0,1,2}` (`task.py:105-109`). The offset vector is `base` with `offsets[terminal] = offset`. Since the terminal base draw is overwritten, the effective four offsets are independent uniform `{0,1,2}` and independent of the observations. There are `4*4*2*3 = 96` rows per depth and 192 rows total.

The end-to-end route is the composition of layer permutations:
`endpoint(port)` applies each link in order (`task.py:24-29`). Thus `probe()` (`task.py:31-32`) returns the unique input port whose composed route equals `terminal`.

### Packet observation

`World.first()` (`task.py:50-56`) emits a 64-float vector:

- slots `0:48`: `obs.reshape(-1)/9`, i.e. all 48 count entries divided exactly by 9, in depth-row-column order;
- slots `48:52`: one-hot `terminal`;
- slots `52:56`: one-hot `I[target-1]`, so only targets 3 and 4 occur;
- slots `56:60`: `ambient`;
- slots `60:64`: zero.

It does **not** contain links or offsets. The target and terminal are intentionally present. Ambient is irrelevant.

`reply(level)` (`task.py:59-64`) emits a one-hot at slot `60+level` for `level in {0,1,2}` and leaves slot 63 zero.

`encode` (`task.py:67-73`) tiles the 64-slot row 16 or 32 times, multiplies by fixed seeded ±1 signs from seed `191011`, and scales by `1/32`. It is deterministic, slot-preserving, and invertible; it introduces no mixing or learned compression.

### Pilot, actuator, reward

The comments and methods (`task.py:34-48`) imply:

- A **pilot/probe at port `p`** calls `read(p)` (`task.py:42-43`), which is
  \[
  l = \max(\mathrm{inject}(p,0)) = \mathrm{offsets}[\mathrm{endpoint}(p)] \in \{0,1,2\}.
  \]
  Only the level is returned, never the endpoint identity (`task.py:35-39`).
- An **actuator choice** is a port `q in {0,1,2,3}` and drive `d in {1,2,3,4}` (`task.py:45-47`).
- The **reward** is
  \[
  R(q,d)=1 \iff \mathrm{endpoint}(q)=\mathrm{terminal}
  \ \text{and}\ 
  \mathrm{offsets}[\mathrm{terminal}]+d=\mathrm{target}
  \]
  (`task.py:38-39,45-48`). Otherwise reward is 0. This is a real exact-match downstream payoff.

The exact decoding of the pilot port and actuator from model state is not in the supplied files.

---

## 2. Bayes-optimal policy

Let `C_l` be the observed count matrix for layer `l`, and let `q_l(w)` be the posterior probability of layer permutation `w in S4`.

For a candidate `w`, define the residual
\[
R_w = C_l - 4 P_w.
\]
If any entry is negative, `w` is impossible. Otherwise its likelihood is proportional to the number `N(R_w)` of ordered decompositions of `R_w` into five permutation matrices:
\[
N(R)=\#\{(q_1,\ldots,q_5)\in S_4^5:\ \sum_r P_{q_r}=R\}
\]
\[
=[\prod_{jk} x_{jk}^{R_{jk}}]\;\bigl(\mathrm{per}(X)\bigr)^5,
\]
with `per(X)` the 4×4 permanent polynomial. Therefore
\[
q_l(w)=
\frac{\mathbf 1\{C_l\ge 4P_w\}N(C_l-4P_w)}
{\sum_{v\in S_4}\mathbf 1\{C_l\ge 4P_v\}N(C_l-4P_v)}.
\]

For a single world, source, middle, and sink permutations are independent with uniform marginals, and their crosstalk is independent. The posterior therefore factorizes across layers:
\[
P(\pi\mid O)=
\sum_{w_{D-1}\circ\cdots\circ w_0=\pi}\prod_{\ell=0}^{D-1}q_\ell(w_\ell).
\]
Let
\[
r_i = P(\pi(i)=\mathrm{terminal}\mid O),\qquad i\in\{0,1,2,3\}.
\]

If pilot port `p` is queried and returns `l`:

- Playing actuator `(p, target-l)` succeeds exactly when `p` actually routes to the terminal, giving conditional expected reward `r_p`.
- Playing a different port `q != p` cannot use the observed offset at `p`; terminal offset is still uniform over three values, so any fixed drive succeeds with at most `r_q/3`.
- Ignoring the pilot entirely gives at most `max_q r_q / 3`.

Because `r_p >= 1/4 > 0` and, at `p* = argmax_i r_i`, `r_{p*} >= r_q > r_q/3`, the optimal policy is closed-form:
\[
\boxed{p^*=\arg\max_{i\in\{0,1,2,3\}} r_i}
\]
observe `l = read(p*)`, then play actuator
\[
\boxed{q=p^*,\qquad d^*=\mathrm{target}-l.}
\]
The drive is always in `{1,2,3,4}` because `target in {3,4}` and `l in {0,1,2}`. The Bayes value with the pilot is
\[
\boxed{\max_i r_i.}
\]
Without a pilot, the optimal value is only `max_i r_i / 3`. Target affects only the drive, never the probe choice. Ambient has no role.

---

## 3. Smallest exact or near-exact compact solver

### Exact constant-size solver

For `N=4`, there are only 24 permutations per layer. An exact mechanism-free solver is:

1. For each observed layer matrix `C_l`, enumerate the 24 permutations `w`.
2. For each feasible `w`, look up or compute `N(C_l - 4P_w)` as above.
3. Normalize to get the 24-vector `q_l`.
4. Convolve the 2 or 3 layer distributions over `S4` to obtain `r_i`.
5. Output `argmax_i r_i`, then after observing `l`, output `(p*, target-l)`.

This requires only 24 states per layer and constant-size group convolution (24² transitions per composition), plus a finite lookup over residual matrices with row/column sums 5. It **matches the Bayes optimum exactly**. It is not a single scalar or linear projection, but it is a small lookup/permutation-routing solver and requires no latent-vector mechanism.

### Smaller near-exact solver

A much smaller heuristic is:

- per layer, infer a hard permutation by row-wise `argmax` or maximum-weight perfect matching;
- compose the layer permutations;
- locate the input mapping to `terminal`.

This is direct permutation-routing arithmetic, but it is **not guaranteed equal to Bayes**. It discards posterior decomposition weights. For example, the count matrix
\[
C=\begin{pmatrix}
5&4&0&0\\
4&5&0&0\\
0&0&9&0\\
0&0&0&9
\end{pmatrix}
\]
can arise from true identity clean signal plus four crosstalk copies of the `(0 1)` swap and one identity crosstalk sweep. Row-wise argmax returns identity. Exact posterior over that layer is identity `5/6`, swap `1/6`, because residual decompositions number 5 versus 1. This ambiguity can shift route marginals when composed with other layers; hard routing cannot represent it. Whether the actual unexecuted panel contains a case where this changes `argmax_i r_i` is not established here.

### Smaller scalar/linear candidates

- **Single coordinate or scalar threshold:** no supported exact or near-exact construction. A route is a 24-way permutation, and composition of permutations is nonlinear; no single count entry or threshold can encode all routes.
- **Linear projection:** no universal projection of the 48 counts can represent composition over `S4`. Unlike the OP190 carrier-direction situation, the needed statistic is a 24-state posterior followed by group convolution, not a scalar sign or magnitude.
- **Independent per-row summaries:** near-exact only when treated as a hard permutation decoder. If a compound rule fails to produce a permutation, or chooses a row peak that belongs to a different permutation, it is not Bayes exact.

If “independent per-sensor summary” allows a per-layer sufficient summary `q_l` over 24 permutations, then those independent summaries plus deterministic composition **are exact**. That is the important structural point.

---

## 4. Is joint information across sensors required?

**Within a single world, no cross-layer joint statistical information is required.** The generative model gives independent layer permutations and independent crosstalk. Therefore the exact posterior factorizes as
\[
P(w_0,w_1,w_2\mid O)=\prod_\ell q_\ell(w_\ell\mid C_\ell).
\]
There is no statistical interaction term between layers. The cross-layer operation is deterministic permutation composition, not joint Bayesian evidence. Consequently, if two cases have identical sufficient per-layer summaries `(q_0,q_1,q_2)` and the same `terminal` and target, their route marginals `r_i` are identical, so they cannot have opposite optimal probe ports.

With **coarser** summaries—such as only the per-row argmax or only the MAP permutation of each layer—two cases can share those summaries while having different within-layer ambiguity and hence different route posteriors. The `C` example above shows this possibility. But that is within-layer likelihood information, not synergy between separate sensors. A small per-layer lookup table recovers it.

Thus OP191 does **not** demonstrate the strict condition “opposite optimal probes under identical individual sensor summaries” if the individual summary is a sufficient per-layer summary. What remains is deterministic joint composition, which a compact per-layer decoder plus routing arithmetic handles.

---

## 5. Leakage and structural exposures

1. **`World.probe()` is an explicit oracle** (`task.py:31-32`). It computes the exact input port whose endpoint is `terminal` using the hidden `links`. `World` also directly exposes `links`, `offsets`, `endpoint`, `inject`, and `read` (`task.py:13-43`). The docstring claim “Only the two observation vectors cross the interface” (`task.py:1`) is a convention, not enforced by `task.py`. Any study/control code receiving a `World` can call `probe()` or inspect `.links`/`.offsets` directly. `native.py` does not prevent this: `execute` passes only `Step,width` to `study.run` (`native.py:78-93`, especially line 87), but `study.py` itself can construct and hold `World` objects. Missing `study.py`/`controls.py` leaves this unresolved and is the strongest implementation leak candidate.

2. **The entire panel is public and reproducible from a fixed seed** (`task.py:8,89-110`). Anyone with `task.py` can regenerate every `World` and obtain `links`, `offsets`, `probe()`, and rewards without touching the model. A lookup table keyed by `(obs, terminal, target)`—or even by panel index—therefore solves the public qualification panel. The code explicitly acknowledges “No private seed, no challenge data” (`task.py:90`), so this may be intentional public-qualification design, but it means the packet does not contain a secret unknown to a solver; it is a public factorial.

3. **Hidden terminal and target are deliberately in `first()`** (`task.py:48-55`). This is necessary for the task: `terminal` defines the destination and `target` defines the drive after observing the offset. It is not accidental label leakage, but it does reduce the unknown state to routing plus terminal offset.

4. **The pilot reply carries only the level** (`task.py:35-39,59-64`). It does not encode which output received the pulse. The first packet does not leak `offsets`; offsets are independent and invisible until a correct pilot port is queried. This part is sound under the stated protocol.

5. **`ambient` is independent nuisance but constant within each depth** (`task.py:94-96,107-109`). It fingerprints depth and panel block but carries no route or offset signal. It can act as an irrelevant coordinate or nuisance feature.

6. **`encode` is reversible and deterministic** (`task.py:67-73`), with public seed `191011`. Native `Step` only validates width, shape, finiteness, and position/call budget before transmitting raw floats (`native.py:59-75`); it does not enforce semantic separation or inspect whether study code placed oracle information into the vector. Native `trace_sha256` hashes the exchange (`native.py:69-70`) but is not a confidentiality boundary.

---

## Verdict: **VULNERABLE**

The strongest counterexample is structural, not a single unverified panel row: the exact Bayes-optimal probe is computable by a compact mechanism-free 24-state-per-layer lookup plus `S4` convolution, using only the observation matrix and terminal. The posterior factorizes across layers, so no genuine cross-layer joint information is required beyond deterministic permutation composition. Additionally, `World.probe()` (`task.py:31-32`) exposes the optimal port directly to any code holding the same `World` object.

Uncertainty: the actual panel was not executed, and `study.py`/`controls.py` were not supplied. I cannot confirm whether the real panel contains an ambiguous layer affecting `argmax_i r_i`, nor whether the study isolates `World` fields from the action decoder. Those missing checks could only strengthen the vulnerability finding; they do not remove the compact exact-solver and factorization objections.
