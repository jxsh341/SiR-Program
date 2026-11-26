# SiR — Integrated Cognitive Learning Experiment: PREREGISTRATION

**Status:** FROZEN PREREGISTRATION, UNGRANTED. It authorizes nothing. Execution requires a separate,
explicit owner grant bound to the exact verified digests in the accompanying authorization record.

**Design authority:** `SIR_INTEGRATED_COGNITIVE_EXPERIMENT_PROPOSAL.md` at commit `705cc5e`
(sha256 `11da14222af26cbc42827a450bb42a6983ef1e4571b604b1ca63112ab2aacd19`). This document freezes
that proposal's design; where it resolves a number the proposal left open, the resolution is marked
**[RESOLVED HERE]** and justified from frozen evidence or from an explicit preregistered rule — never
from a result of this experiment.

**Prepared:** 2026-11-26 · **Authorising record:**
`authorization/ungranted/sir_integrated_cognitive_experiment_execution_2026-11-26.json` (ungranted; every
execution permission false). It is filed under `authorization/ungranted/` because it grants no authority: the
safeguard sentinel counts *grants* in `authorization/`, and an ungranted request is not a grant.

**Scope exclusions honoured in preparing this package:** no harness implementation, no calibration probe,
no execution of any condition, no training or learning run, no production change, no modification to ALS
or Icarus, no change to frozen SLIC experiments, no implementation of SC-1 or SC-2, and no authorization
flag set true.

---

## 1. Frozen research question and hypotheses

**Question.** Does the combined operation of ALS and Icarus produce learned, retained and adaptive
behaviour that cannot be adequately explained by either substrate operating independently?

**H1 (integrated effect).** On the frozen task, C3 outperforms the stronger single-substrate condition
by more than the sum of the individual contributions, measured as `I = C3 − C1 − C2 + C0`.

**H2 (mechanism).** The interaction arises because the substrates hold complementary learned state: the
ALS's learned state determines *what is driven*, the Icarus's learned association determines *what the
driven network does with it*. The multiplicative Hebbian rule (`η·x·y`) predicts a supra-additive
effect when the drive is aligned with a previously associated cue. **This is a prediction, and the
alignment probe (§5.3) tests it; a positive `I` alone does not establish it.**

**H3 (attribution).** Each substrate's behavioural effect is mediated by its own learned state, and
removing that state removes the effect (§8).

**H4 (retention and adaptation are different capabilities).** ALS is competent at reversal, Icarus is
not (its reversal is a traced negative result) but is competent at selective erasure. The phase-4
pattern is therefore expected to be asymmetric, and that expectation is **a prediction, not a pass
criterion**.

**Falsifiers.** H1 is falsified if `I`'s 95% CI spans 0 and the effect is below the minimum effect.
H2 is falsified if `I > 0` while the alignment probe is flat. H3 is falsified if a substrate's learned
state can be removed without changing its behavioural effect. H4 is falsified if the phase-4 pattern
does not partition as predicted.

## 2. Frozen design

### 2.1 The four conditions (2 × 2 in whether each substrate's learning mechanism may act)

| cell | ALS learning | Icarus learning | isolates |
|---|---|---|---|
| **C0** | off — readout frozen at initialisation | off — learning controller disarmed, pristine weights | the untrained loop (floor) |
| **C1** | **on** — outcome-supervised updates | off | the ALS's learned state alone |
| **C2** | off | **on** — Hebbian acquisition on the cue pathway | the Icarus's learned association alone |
| **C3** | **on** | **on** | the joint contribution and the interaction |

Both substrates are always present and always exercised, so the behavioural outcome is defined in every
cell. The only difference between cells is which learning mechanisms may act.

### 2.2 The task and its phases

Cue–outcome conditioning on the real sugar/bitter GRN populations, with the anatomical correspondence
(cue / sugar / bitter / MN9_L), the E0-proven channel, the E2-A probe route and the ALS's existing graph
task family. No new benchmark is introduced.

| phase | content |
|---|---|
| **P1 acquisition** | 15 acquisition episodes per sequence. Each presents a cue population and an outcome drive as co-occurring stimuli; the ALS receives the outcome label and updates its weights (its demonstrated supervised mechanism); the Icarus receives the co-occurrence on its plastic cue pathway (its demonstrated Hebbian mechanism) |
| **P2 cue-only probe** | 2 probe trials per sequence: the cue population stimulated **without** the outcome drive (the condition under which Icarus retrieval is demonstrated), plus a matched control cue. Read at an **unstimulated** step, with no carrier-population activity in the gap |
| **P3 episode-boundary interruption** | at an episode boundary: checkpoint both substrates, terminate the process, restore in a **fresh process**, then repeat the identical probe. **Mid-episode interruption is not supported by either substrate and is never claimed** (segmented stepping is not spike-equivalent) |
| **P4 changed contingency** | the outcome label for one cue flips, so the previously rewarded mapping is no longer correct; 15 fresh episodes per sequence follow under the new contingency. The ALS relearns; the Icarus's association is **left in place** (its reversal is a known negative) and is **explicitly erased in a preregistered half of the sequences** (sequence-index parity), which is a within-cell secondary contrast (§3.4) |

### 2.3 Frozen parameters

| parameter | value | justification |
|---|---|---|
| sequences per seed | **60** | E2-A's population size; E2-R's larger test split is adopted below |
| sequence-level split | **24 train / 12 validation / 24 test** | the test split (24) exceeds E2-A's (14) and E2-R's own lesson that a small test split concealed a degenerate predictor |
| acquisition episodes per sequence per phase | **15** | the Icarus's characterised acquisition regime (15 acquisition trials); exceeding it is not preregistered |
| probe trials per sequence | **2** (cue + matched control) | one cue and one control per sequence, per phase |
| seeds | **12** | the sign test's floor `2/2^n` and Holm over the family of five require `n ≥ ceil(log2(2·5/0.05)) = 8`; 12 matches E2-R's count |
| restarts per seed | **2** (fresh process, same seed) | the programme's established protocol |
| phases per run | **4** | P1–P4 as above |
| cells per run set | **4** (C0–C3) plus the control arms of §5 | — |
| primary endpoint | **probe accuracy** in [0,1]: the fraction of probe trials on which the system's response selects the currently-correct cue | a bounded, single-unit outcome comparable across cells; the frozen E2-A/E2-R results are on the same quantity |
| baseline | **the majority-class rate of the exact test split**, never 0.5 | the programme's standing rule |
| minimum effect (any primary contrast) | **0.10 absolute** in probe accuracy | ≈ 30% of the frozen E2-A stateful − stateless gap (+0.3286 ± 0.1611) and above the seed-level spread of that effect (±0.16); **not** set from any cell of this experiment |
| seeds above baseline for a capability claim | **≥ 10 of 12** | the frozen precedent (E2-R: the stateful arm 12/12, every control 0/12; E0: 5/5) |
| ALS starting checkpoint | the ALS's **base** checkpoint for the seed; **the pre-trained `checkpoint_reversed.pt` must never be used** | a pre-trained reversed checkpoint would make P4 look like retrieval instead of relearning |
| Icarus substrate | the `run-007` snapshot, bound by `fly-cognition/data/checksums/run-007_raw_sha256.json` | the snapshot used by the frozen E0/E1/E2 experiments |

## 3. Frozen endpoints

### 3.1 Learning (per cell, per seed)

| id | endpoint | pass criterion |
|---|---|---|
| **L1** | probe accuracy after P1 − probe accuracy before P1 (same probe set) | ≥ 0.10 and the cell is ≥ 10/12 seeds above baseline |
| **L2** | ALS learned-state identifier: SHA-256 of the parameter vector before/after P1 + optimiser step count | step count > 0 **and** the hash changed |
| **L3** | Icarus learned-state identifier: weight-matrix hash before/after P1 + edge count | the hash changed **and** the edge count is **unchanged** (plasticity never creates edges) |
| **L4** | causal attribution: the substrate's learned state is removed (Icarus: `erase()`; ALS: restore the pre-P1 parameters) and the probe repeated | the behavioural effect falls below the 0.10 minimum effect after removal |
| **L5** | non-learning control: the same probe in the cell where that substrate's learning is off | L1 exceeds it by ≥ 0.10 |

**Learning is asserted only when L1, L2/L3, L4 and L5 all hold.** A weight delta without a behavioural
effect is memorisation without use; a behavioural effect without an identified state is reported as
unattributed.

### 3.2 Retention (three measurements, kept separate)

| id | endpoint | pass criterion |
|---|---|---|
| **R1** | state restoration: the checkpoint was written, its hash verified, and the restore completed in a fresh process without error | the restore completes and the hash verifies. **R1 alone is storage, never evidence of memory** |
| **R2** | memory availability: the Icarus's weight hash and the ALS's parameter hash equal their pre-interruption values, and the Icarus's post-restore cue-only response is separable from a pristine substrate's | the hashes match and the response is separable |
| **R3** | **functional behavioural retention**: probe accuracy after restore vs. before the interruption, against the pristine-restore control (identical restore path, unlearned checkpoint) | the post-restore accuracy does not fall more than 0.10 below the pre-interruption value **and** exceeds the pristine-restore control by ≥ 0.10 |

The ALS's contribution to R3 is **weight-level** by construction (its recurrent state is reset per
episode and is not restored), so R3 tests learned weights, not working memory.

### 3.3 Adaptation

| id | endpoint | pass criterion |
|---|---|---|
| **A1** | probe accuracy after P4's fresh experience − probe accuracy before the change | ≥ 0.10 |
| **A2** | obsolete persistence: the residual preference for the previously rewarded mapping, using ALS's existing `residual_preference_old_mapping` on the probe set | A1's criterion **and** A2 below its pre-change value |
| **A3** | relearning cost: episodes to criterion, using ALS's existing `trials_to_criterion` | reported, no threshold |
| **A4** | attribution: the ALS's parameter-hash delta and optimiser steps; the Icarus's weight-hash delta and edge count | at least one substrate's state changed. A behavioural change with no state change in either substrate is reported as **input-driven**, not adaptation |
| **A5** | the erasure sub-contrast (within C2 and C3): erased vs. non-erased half of the sequences | reported with a 95% CI; the minimum effect for a claim is 0.10 |

### 3.4 Joint contribution

Per seed, with cell scores `s0, s1, s2, s3` from the primary endpoint: `C1 − C0`, `C2 − C0`, `C3 − C1`,
`C3 − C2`, and **`I = (C3 − C1) − (C2 − C0) = C3 − C1 − C2 + C0`**.

**Pass criteria for the interaction:** the 95% CI of the paired per-seed differences excludes 0, the
Holm-corrected p over the family of five is < 0.05, the point estimate is ≥ 0.10, and the alignment
probe (§5.3) is positive. **A positive `I` without a positive alignment probe is reported as generic
complementarity, not as H2's mechanism.**

### 3.5 Secondary (mechanism) endpoints — reported, no pass/fail threshold

The ALS's logit contrast on the probe set; the Icarus's readout-population rate and its cue-vs-control
difference; the channel's requested drive, delivered rate and discarded within-population spread; the
per-class split of the primary endpoint in every cell.

## 4. The interaction measure: interpretation limits (frozen)

`I` is the standard 2 × 2 additive interaction, computed **per seed** on a continuous-in-probability
bounded endpoint, with cells that differ in exactly one binary factor each and share every other
element of the protocol.

1. `I > 0` is an **additive departure**, not "synergy". Complementarity — one substrate supplying
   information the other cannot obtain — also produces `I > 0`; the alignment probe is what separates
   the task's proposed mechanism from generic complementarity.
2. The interaction's variance is the sum of four arms' variances, so its interval is the widest in the
   family; the seed count is chosen for it.
3. `I` is meaningful only if the cells are genuinely comparable, which is why the exposure-equivalence
   check (§5.1) precedes the analysis.
4. **A positive interaction alone does not prove unified cognition.** It shows that, on this task, with
   this substrate pair and these controls, the joint condition behaves differently from the sum of the
   singles. It establishes no generality, planning, reasoning or autonomy, and it is not SiR Level 2.

## 5. Controls (frozen)

### 5.1 Exposure equivalence

An **exposure ledger** records per cell and seed: episodes presented, labels supplied, drives
delivered, acquisition trials run, probe trials run, and each substrate's weight-hash and optimiser-step
counts. The ledger is compared across cells **before any result is read**. The tolerance is **exact
equality** of episodes, labels, drives, probe trials and evaluation split; a difference is a stopping
condition (§9.1), not a correction.

### 5.2 The control set

| confound | control |
|---|---|
| random or innate response | **C0** as the floor; the majority-class rate of the exact test split; a constant-predictor check on the per-class split |
| previous state contamination | a fresh ALS initialisation and a pristine Icarus snapshot per seed, with the pristine weight hash asserted and the starting checkpoint's provenance recorded |
| unequal training exposure | the exposure ledger (§5.1) |
| unequal information access | the outcome label never reaches the Icarus in any cell; the ALS's label use is identical across cells; the channel's content is identical in all cells and only the learned states differ |
| substrate execution without contribution | the participation receipts (§8) plus the **shuffled-response** and **random-channel** controls established in E0/E2 |
| coordinator producing the result independently | the ALS-only cell C1; the stateless analogue of the substrate's state (reset before the probe); the channel-leverage bound (§5.3) |
| restoration reproducing a state without restoring functional influence | the pristine-restore control in R3 |
| behavioural change from altered inputs rather than learning | the probe input is byte-identical before and after each phase; only the learned state differs, asserted per probe |
| a trained ALS exploiting small residual signals | every identifiability gate probes a **trained** ALS, on the **same population and split** the arms use |

### 5.3 The channel-leverage bound and the alignment probe

- **Channel-leverage bound.** Replace the ALS's drive with the *ideal* drive for the probe (the drive
  that maximises the substrate's readout for that cue), everything else identical. This is the upper
  bound of what the ALS's learned drive could achieve, and it is what makes a null `C3 − C1`
  attributable rather than ambiguous: if the ideal drive yields little more than C3, the ALS's learning
  is already near-optimal; if it yields much more, the coarse three-rate channel is the limiting factor.
  Run in C1 and C3, with identical exposure.
- **Alignment probe.** Route the cue's drive to the *other* population while holding the learned state
  fixed. Under the multiplicative Hebbian rule the aligned condition must exceed the misaligned one.

## 6. Sample size, repetitions, analysis and failure criteria

### 6.1 Statistical analysis (frozen)

Stratified train/validation/test split at sequence level; checkpoint selection on validation; the test
split evaluated **once**; seeds repeated; **paired** per-seed differences with 95% confidence intervals;
the majority-class rate of the exact test split as the baseline; per-class reporting on every cell; the
identifiability gate measured on the same population and split the arms use; every quoted number
verified mechanically against the stored result file.

Primary test: **Wilcoxon signed-rank (exact)** on the paired per-seed differences. Cross-check: the
**sign test** (weaker assumption), reported alongside; if the two disagree in direction or significance,
the result is reported as unresolved. Family-wise: **Holm** correction over the five primary contrasts
(`C1−C0`, `C2−C0`, `C3−C1`, `C3−C2`, `I`). The sign test's attainable floor at n=12 (`2/2¹² =
0.000488`) is stated in every report. The symmetry assumption is *checked*; when every difference is
identical the distribution is a point mass and the check is reported as **degenerate, not failed**.
Per-seed values are printed beside every aggregate.

### 6.2 Independence of repetitions

A **seed** fixes the ALS's initialisation, the task-stream generation seed, the Icarus's acquisition
seed and the evaluation split. A **restart** re-runs the same seed in a fresh process with a different
restart order. **Training epochs over a cached substrate response are not repetitions**: the cached
response already contains the acquired state, so the independent unit is the (seed, sequence) pair. The
report states the number of seeds, sequences, episodes and training epochs separately.

### 6.3 Failure criteria (frozen before execution)

A run set is **invalid** (a design error, no scientific result) if: the exposure ledger differs across
cells; any identifiability gate fails; any participation receipt is missing; the pristine-restore
control behaves like the learned restore; or the substrate's response is degenerate (an all-zero readout
or a constant prediction).

A run set is a **valid result**, including a null, if: `C3` is indistinguishable from max(`C1`,`C2`) with
`I`'s CI spanning 0 (**no integration advantage on this task**); `C2 = C0` with a clean Icarus receipt
(**learned but not behaviourally relevant**); `C1 = C0` with a clean ALS receipt (**the ALS's learning did
not change behaviour at this scale**); learning is present but R3 fails (**retention failure**); P4 is
indistinguishable from P2 (**adaptation failure — the obsolete association persists**); or the advantage
is explained by exposure or information access (**design invalid**).

**No criterion, threshold, arm, endpoint or seed count is changed after any result is read.** An
amendment is permitted only before the first cell is executed, is recorded in writing with its
rationale, and requires a fresh grant.

### 6.4 Cost envelope [RESOLVED HERE]

Measured substrate cost: **0.279 s per trial** on the 40,290-neuron `run-007` substrate. The frozen
design requires per cell-seed `(15 acquisition + 2 probe + 2 re-probe + 15 changed-contingency + 2 probe)
× 60 sequences = **2,160 substrate trials** ≈ **603 s**, hence
**57,853 s ≈ 16.1 h** sequential for the 96 cell-runs (12 seeds × 2 restarts × 4
cells), ≈ **8.0 h** at two concurrent jobs, plus ALS training and scoring. **If the measured cost exceeds this envelope, the execution stops and the owner
decides; the design is never silently shortened.**

## 7. The three specified implementation changes (not implemented here)

| # | change | where | why indispensable | test that guards it |
|---|---|---|---|---|
| **1** | **Experiment harness** — the four-condition, four-phase protocol with the exposure ledger, participation receipts, interruption, and an independent scorer | new module in Hybrid, composing the existing adapter, shims, quantiser, correspondence, held-out protocol and verifier pattern | the phases *are* the experiment; no existing script runs acquire→probe→interrupt→adapt across matched conditions | existing integration contract tests (30) and real-substrate tests (9 + 9) unchanged and green; new tests for the ledger, receipts, pristine-restore control, identical-probe assertion and the unavailable-substrate refusal |
| **2** | **Icarus learning-control pass-through** — `LearningController` arm/disarm, `acquire`, `present_cue`, `erase`, `save_checkpoint` | `src/integration/icarus_real.py` (Hybrid's own shim over `fly/api.py` v1.1.0) | the substrate's acquisition/erasure/checkpoint APIs exist but are unreachable from Hybrid, so the Icarus's learned state cannot be created or identified | probe path leaves the weight hash unchanged when disarmed; `acquire` changes the hash and `erase` restores it toward pristine; existing real-substrate tests unchanged |
| **3** | **ALS checkpoint/restore pass-through** — model, optimiser, config and **RNG state** save/restore across a process boundary | `src/integration/als_real.py` (Hybrid's own shim over the ALS's checkpoint utilities) | Phase 3 is an interruption; without a save/restore path there is no interruption, only a pause | a restore in a fresh process reproduces the pre-interruption probe response bit-identically; existing ALS-shim tests (9) unchanged |

**Not requested and not to be implemented:** a first-class ALS activity port (the E0-proven reserved
column suffices; adoption is the ALS agent's decision), per-neuron drive or per-timestep spike outputs
(trial granularity suffices), any new journal, state layer, evidence framework or codebase, and any
change to ALS, Icarus or frozen SLIC evidence.

**Authorisation ordering (frozen):** a separate **implementation grant** authorises changes 1–3; the
completed implementation is then frozen and reviewed; **only then** may an execution grant be issued
against the post-implementation digests. The execution grant may not authorise implementation.

## 8. Evidence required that each substrate's learned state reaches and influences the coordinator

For each substrate, all four steps are required; a failure at any step means the substrate's
contribution is **not demonstrated** for that run set, and the cause is reported rather than patched.

| step | ALS | Icarus |
|---|---|---|
| **(a) the state exists** | parameter hash changed across P1; optimiser step count > 0 (L2) | weight hash changed across P1; edge count unchanged (L3) |
| **(b) the state is reached by the coordinator** | the ALS's post-training per-node features differ from C0's on the same probe, **and** the drive it emits differs (the drive-change receipt), **and** the Icarus's response to that drive differs accordingly | the Icarus's post-acquisition cue-only response differs from the pristine substrate's response for the same cue (the association is carried in the response that reaches the channel), **and** the delivered channel content changes accordingly |
| **(c) the state influences the decision** | `C1 − C0` ≥ 0.10 with the CI excluding 0 | `C2 − C0` ≥ 0.10 with the CI excluding 0 |
| **(d) the influence is causal in that state** | restoring the pre-P1 parameters removes the effect (L4) | `erase()` removes the effect (L4) |

**For the combination:** the delivered channel must carry the *learned* content, not merely a wider
input — the shuffled-response and random-channel controls must sit at baseline — and the interaction's
pass criteria of §3.4 must hold, including the alignment probe.

**Receipts recorded per run, per substrate:** the Icarus's weight hash, edge count, total spikes and the
per-node response for the cued, driven and readout populations; the ALS's parameter hash, optimiser step
count and loss trajectory; the channel's requested drive, delivered rate and discarded within-population
spread; the substrate's pristine weight hash before acquisition.

## 9. Explicit stopping conditions

| id | condition | action |
|---|---|---|
| **S1** | **unequal exposure** — the ledger differs across cells in any seed | **STOP** the run set. Void; report the difference; no result |
| **S2** | **missing substrate contribution** — a cell claiming learning shows no state change, or a required receipt is absent | **STOP** that cell's analysis; report "learned but unused" vs "did not learn" separately |
| **S3** | **failed restoration** — the pristine-restore control behaves like the learned restore, or a restore hash does not verify | **STOP** the retention analysis (R1–R3); the integrity failure is reported |
| **S4** | **integrity problems** — the fail-closed verifier fails; the ALS or Icarus repository is dirty or off its recorded commit; a bound digest differs; a preregistered threshold or seed count differs from this document | **STOP** immediately; no run is reported as a result |
| **S5** | **degenerate substrate response** — an all-zero readout, a constant prediction, or a non-degenerate-activity assertion that fails | **STOP** the affected run; the harness's activity assertion is a prerequisite, not a report section |
| **S6** | **gate failure** — the identifiability gate fails on the evaluation population the arms use | **STOP** before the cells are run: the experiment is confounded, not negative |

## 10. Machine-readable parameters (frozen)

```json
{
  "schema": "sir-icarus-integrated-cognitive-experiment-prereg-v1",
  "design_authority": {"file": "SIR_INTEGRATED_COGNITIVE_EXPERIMENT_PROPOSAL.md",
                       "commit": "705cc5e",
                       "sha256": "11da14222af26cbc42827a450bb42a6983ef1e4571b604b1ca63112ab2aacd19"},
  "primary_endpoint": "probe_accuracy",
  "baseline_rule": "majority_class_rate_of_the_exact_test_split",
  "minimum_effect_absolute": 0.10,
  "seeds_above_baseline_required": 10,
  "seeds": 12, "restarts": 2,
  "sequences_per_seed": 60,
  "split": {"train": 24, "validation": 12, "test": 24},
  "episodes_per_sequence_per_phase": 15,
  "probe_trials_per_sequence": 2,
  "cells": ["C0", "C1", "C2", "C3"],
  "phases": ["P1_acquisition", "P2_cue_only_probe", "P3_episode_boundary_interruption",
             "P4_changed_contingency"],
  "primary_contrasts": ["C1-C0", "C2-C0", "C3-C1", "C3-C2", "I=C3-C1-C2+C0"],
  "interaction_definition": "I = (C3 - C1) - (C2 - C0)",
  "tests": {"primary": "wilcoxon_signed_rank_exact", "cross_check": "sign_test",
            "family_wise": "holm", "family_size": 5, "alpha": 0.05,
            "sign_test_floor_at_12_seeds": 0.000488},
  "endpoint_thresholds": {
    "L1_learning": 0.10, "L4_causal_removal_below": 0.10,
    "R3_retention_max_drop": 0.10, "R3_retention_vs_pristine": 0.10,
    "A1_adaptation": 0.10, "A5_erasure_contrast": 0.10},
  "erasure_subcontrast": "sequence_index_parity_within_C2_and_C3",
  "interruption_boundary": "episode",
  "cost_envelope": {"substrate_trials_per_cell_seed": 2160,
                    "seconds_per_trial_measured": 0.279,
                    "seconds_per_cell_seed": 603,
                    "hours_sequential": 16.1, "hours_at_two_concurrent_jobs": 8.0},
  "stopping_conditions": ["S1_unequal_exposure", "S2_missing_substrate_contribution",
                           "S3_failed_restoration", "S4_integrity_problems",
                           "S5_degenerate_substrate_response", "S6_gate_failure"],
  "authorisation_state": "UNGRANTED"
}
```

## 11. What this preregistration does and does not do

It freezes the design, the endpoints, the thresholds, the controls, the failure criteria and the stopping
conditions **before** any result exists. It does not claim that the experiment will be run, that it will
succeed, or that a positive result establishes Level 2. It does not authorise implementation, execution,
training, calibration, production changes, modifications to ALS or Icarus, or any change to frozen SLIC
evidence. It does not implement SC-1 or SC-2.

**Amendment policy.** Any change to this document before the first cell is executed must be recorded in
writing with its rationale, be frozen with a new digest, and be covered by a fresh grant. After the
first cell is executed, no amendment is permitted; the executed design is reported as executed.
