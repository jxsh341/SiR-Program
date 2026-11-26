# REQUIREMENT TO THE ICARUS OWNER — narrowly scoped performance assessment (O6)

**Request ID:** `REQ-ICA-PERF-1`
**Status:** REQUEST — nothing is implemented, proposed or authorized in the Icarus repository by this
document. The Hybrid side does not modify Icarus and does not bundle this into the Hybrid change set.
**From:** the Hybrid integration environment (`C:\Users\user\SIR program`), 2026-11-26.
**To:** the owner of `fly-cognition` (`C:\Users\user\fly-cognition`).

## 1. Why this request exists

A Hybrid experiment (`SIR_INTEGRATED_COGNITIVE_EXPERIMENT_PROPOSAL.md`, preregistration at
`f733bad`) will execute roughly 96 cell-runs, each running about 1,800 learning-armed substrate trials.
A bounded performance probe of the existing code on 2026-11-26 measured the learning-armed trial at
**0.421 s**, of which **0.307 s is `HebbianRule.apply()`** — the function that folds accumulated deltas
into the weight matrix and is called on every learning-armed trial from `FlySubstrate.run_trial`.

Inside `apply()`, the matrix's COO copy costs 0.006 s, and the construction of the
`{(row, col): index}` map over all **336,245** edges costs **0.330 s in isolation** — the dominant term.
The matrix's *structure* does not change during an acquisition block (plasticity never creates or removes
edges; `HebbianRule.apply` explicitly skips positions absent from the COO index), so the map is rebuilt
identically on every trial.

**The proposal, in one sentence:** compute the edge-position map **once per acquisition block** and reuse
it across the trials of that block, rather than rebuilding it per trial.

**Why it is not simply done by the Hybrid side:** the function lives in the Icarus repository
(`fly/plasticity.py`), and the standing constraint is that the Hybrid never modifies Icarus. It is
therefore put to the Icarus owner as a **separate substrate decision** — deliberately *not* bundled into
the Hybrid implementation milestone, so that a substrate change cannot slip into an integration change.

## 2. Scope (narrow)

**In scope:** the construction and reuse of the edge-position index map inside `HebbianRule.apply()`
(or an equivalent mechanism owned by the Icarus repository).

**Explicitly out of scope, and not to be proposed under this request:** any change to the learning rule,
the update order, the eligibility window, the semantics, the clip, `w_max`, the RNG, the stimulation
schedule, the matrix dtype, the trial structure, the checkpoint format, the observation schema, or the
API version. No batching, no float32, no reduced sampling, no behavioural change of any kind.

## 3. The five equivalence questions the owner asked to be answered

1. **Identical weight updates.** For the same acquisition sequence, the resulting weight matrix must be
   **bit-identical** to the current implementation's — compared by the substrate's own
   `weight_matrix_hash` and, additionally, by a full element-wise comparison of the CSR data arrays.
   Equality of a hash alone is insufficient: the arrays must match exactly.
2. **Identical edge indexing.** The map must resolve every edge to the same position, including the
   stored-zero edges that `V_SIGNED`/`V_CLIP` potentiation depends on, and the "edge vanished from this
   matrix version" case must still be handled as it is today (the delta is dropped). The
   `eliminate_zeros()`-free behaviour and the preservation of stored zeros must be unchanged.
3. **Identical learning-state transitions.** The sequence of `_pending` deltas, their application order,
   the clipping result, the stability guard's behaviour, and the `trial_index` progression must be
   unchanged. The guard's thresholds and its firing behaviour must be identical.
4. **Identical checkpoint/restore behaviour.** `save_checkpoint` / `load_checkpoint` must round-trip
   identically, including the weight hash, the `LearningController` state, the `_pending` accumulator, and
   the tamper-detection path. A restored substrate must continue from the same point as today.
5. **No change to learning order or exposure.** The number of trials, their order, their stimuli, their
   durations and their seeds must be untouched. No trial may be reordered, merged, skipped or shortened.

## 4. The evidence the owner should require before considering authorisation

| # | check | acceptance |
|---|---|---|
| E1 | a multi-trial acquisition block (the regime the experiment uses, ≥15 trials) run on the `run-007` substrate with the current code and with the proposed change | **bit-identical** weight matrix (full array comparison, not only the hash) and bit-identical cue-only responses |
| E2 | the Icarus test suite at the change's commit | **all green**, with no test weakened, skipped or relaxed |
| E3 | the substrate's own claim audit | unchanged and clean, as it is at the current commit |
| E4 | the retention and erasure evidence (R1 hash identity, the erasure floors, the oracle leak checks) | unchanged, re-run and re-verified at the change's commit |
| E5 | a checkpoint round trip across the change | identical hashes and identical post-restore behaviour |
| E6 | a performance re-measurement of the same probe | the learning-armed trial cost falls by the expected amount, and the **disarmed** trial cost is unchanged |

**A null or an inconclusive E1 is a negative answer.** If the arrays are not bit-identical, the change is
**not** behaviour-preserving and must not be proposed as a performance optimisation; the experiment then
runs with the current implementation.

## 5. What follows, depending on the outcome

- **Equivalence established (E1–E6 pass):** the owner may propose the change as a **separate substrate
  optimisation**, with its own authorisation. It would then be frozen and bound by digest like any other
  artefact, and the Hybrid experiment would run against the frozen substrate. It would **not** be
  bundled into the Hybrid implementation milestone, and the Hybrid side would not adopt it informally.
- **Equivalence not established:** the optimisation is dropped. The experiment proceeds with the current
  implementation, and the performance is carried by the scheduler alone (four concurrent workers, ≈5.7 h
  of wall time at G = 15), which is sufficient.

## 6. Measurement the request is based on

| quantity | measured value (2026-11-26, this host) |
|---|---|
| `HebbianRule.apply(matrix).tocsr()` | **0.307 s** per call |
| the `{(row, col): index}` map over 336,245 edges, in isolation | **0.330 s** |
| the COO copy | 0.006 s |
| a stimulated trial, learning disarmed | 0.114 s mean (n=5) |
| an unstimulated trial | 0.217 s mean (n=3) |
| the matrix | 40,290 × 40,290, 336,245 stored edges, float64 |
| the projected saving if adopted | ≈0.307 s × 1,800 trials × 48 armed cell-runs ≈ **7.4 h of CPU** |

The probe scripts are in the agent's scratch directory; the Icarus owner is welcome to re-measure them
rather than trust these figures.
