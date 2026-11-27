# SiR — Integrated Cognitive Learning Experiment: READINESS REPORT

**Grant:** `SIR-INTEGRATED-COGNITIVE-EXECUTION-CONDITIONAL-01` — the owner's *Conditional Autonomous
Execution Directive* (2026-11-26). This is the ONE authoritative readiness report; no further review
cycles were created.

**Status:** readiness corrections complete · consolidated review **PASS** · execution gate **24/24 PASS** ·
execution **authorized and launched**.

---

## 1. The six readiness corrections

### 1. The ALS's OWN training mechanism — RESOLVED

The implementation milestone's harness performed the ALS's supervised update with a hand-written minimal
cross-entropy step. Read against the ALS repository's own code, that step was **not** the ALS's
demonstrated supervised mechanism. It differed in five consequential ways:

| # | the ALS's mechanism | the milestone's minimal step |
|---|---|---|
| 1 | **cadence** — the ALS's `Trainer` is an episodic BPTT loop: `sequence_length` env steps unrolled, losses accumulated, **one optimiser step per episode** | one optimiser step per **trial** |
| 2 | **loss** — `artificial_system.training.losses.classification_loss`, which tolerates a fully masked step (`IGNORE_INDEX = -100`) and returns zero | raw `F.cross_entropy`, which raises on a masked target |
| 3 | **gradient clipping** — the ALS's own configs carry `grad_clip: 1.0` and its Trainer applies it | none |
| 4 | **recurrent state** — a **fresh** state per episode (`model.initial_state(batch_size)`); the preregistration's §3.2 says so explicitly | one state carried through the whole run |
| 5 | **model mode** — the ALS's Trainer sets `model.train()` / `model.eval()` | never touched |

Matching the loss function would have measured a **new** training implementation rather than the ALS
substrate. The correction uses the ALS's **own** classes, unmodified and imported:

* `artificial_system.training.trainer.Trainer` — the ALS's loop;
* `artificial_system.training.losses.classification_loss` — the ALS's loss;
* `artificial_system.environment.base.Environment` — the ALS's environment ABC;
* the ALS's own `configs/base.yaml` training values (`batch_size`, `sequence_length`, `learning_rate`,
  `grad_clip: 1.0`).

A Hybrid-side adapter (`prototypes/sir_ice_learner.py`) implements the ALS's ABC over the harness's own
task stream, so the ALS's Trainer drives the experiment unchanged. The ALS's training **episode** is one
sequence's acquisition episodes — the preregistered acquisition episode — so the recurrent state is
reset per sequence and the optimiser steps once per sequence. The receipts name the mechanism that ran.

### 2. The pristine-restore control — WIRED through the SAME path

R3 compares the post-restore behaviour against "the pristine-restore control (identical restore path,
unlearned checkpoint)". The unlearned checkpoint is now written **before any learning**, through the
**same** `checkpoint()` writer, and restored through the **same** `restore()` path as the learned
restore — the only difference is the checkpoint's *content*. The fresh-process restore remains R1's
evidence. The control's probe block is recorded (`probes_after_pristine_restore`) and R3 is computed
against it.

### 3. Validation-based checkpoint selection — IMPLEMENTED, test split isolated

The ALS's checkpoint is selected on the **validation** split; the **test** split is never consulted for
selection. Three mechanisms enforce it:

* the selection probes only the validation sequences (`split_used: "validation"`, `test_evaluated: false`);
* the ALS's **weight updates** are bound to the **train** split (`train_als=train_split`), so the test
  sequences' labels are never used for training — the label is still *delivered* in every cell, so the
  information access is identical;
* the validation probes are substrate operations, so they are **counted** in the exposure ledger and run
  in **every** cell — otherwise the ledger would differ across cells (S1).

### 4. A5's erasure amount — FROZEN at 1.0

The substrate's own `erase()` contract defines `amount ∈ [0,1]` as `cycles = round(25 × amount)`. The
Icarus repository's frozen erasure validation (PHASE_7P4: "c1 selective erasure: aloneA mn9 == 0 at
cycle 25") pins the substrate's demonstrated **complete** erasure at 25 cycles, i.e. `amount = 1.0`.
Verified on the real `run-007` substrate: `cycles 25`, `f_meas 1.0`, `post_alone_hz 0.0`, and the weight
hash changes. The amount is frozen in `ExperimentConfig.erasure_amount`, bound by the config digest, and
identical in every arm that erases (C2 and C3, the cells the preregistration scopes A5 to). The parity
allocation is over the **probed** sequences, so the contrast always has two equal halves, and the
parity rule itself is unchanged. This does **not** change the preregistered manipulation: the
preregistration fixes the parity allocation and the 0.10 threshold, and leaves the amount as an
implementation constant of the substrate's own contract.

### 5. The revised 240-run cost envelope — RECALCULATED

The 96 primary runs and the 144 control runs are separated, each estimated from the **measured**
per-trial costs of 2026-11-26 (not multiplied by a factor):

| | primary (96) | control (144) | total (240) |
|---|---|---|---|
| CPU hours | 12.98 | 30.56 | **43.53** |
| 4 workers, expected wall | — | — | **12.80 h** |
| 4 workers, conservative wall | — | — | **16.04 h** |
| memory at 4 workers | — | — | **1.19 GiB** (fits: 2.31 GiB available) |

The control runs cost **more** than the primary runs (the Icarus learns in every control arm), which is
why a flat 2.5× multiplier was wrong. The preregistered 16.1 h envelope covered only the 96 primary
runs at 0.279 s/trial with no gap term, no armed-trial Hebbian cost and no control arms.

### 6. One consolidated readiness review — PASS

`scripts/sir_ice_readiness_review.py --check` → **39/39 checks pass**. It verifies the six corrections
above, the ALS's per-seed base checkpoint, that the endpoints are *computed* (not merely defined), that
the test split is isolated from the ALS's training, the frozen design parameters, the unchanged
preregistration and amendment digests, the grant's scope, both external repositories, and the test
suites.

## 2. O1–O5 — completed, with equivalence evidence

| opt | what was done | evidence |
|---|---|---|
| **O1** | the substrate snapshot, populations, correspondence and the ALS are loaded **once per worker** and reused across the cell-runs that worker executes, with the substrate restored and the ALS re-initialised between runs | `results/sir_ice_optimisations/O1_O2_EQUIVALENCE.json`: a reused worker's second cell-run has the **same** Icarus weight hash and ALS parameter hash as a freshly loaded worker's (`identical: true`) |
| **O2** | one compute thread per worker (`OMP/MKL/OPENBLAS/NUMEXPR_NUM_THREADS = 1`, torch threads 1) | the same artefact: **bit-identical** spike counts and weight hashes at one thread versus the default thread count |
| **O3** | the evidence is written incrementally and the completion marker **last**, so a partial directory is never mistaken for a complete cell-run | the scheduler quarantines a partial directory and never reuses it |
| **O4** | the scheduler executes the units concurrently, each in its **own process** | the scheduler's own execution path was exercised end to end (grant check, concurrency, isolation, restart rule) |
| **O5** | the quantiser's per-population column indices are precomputed once in the constructor | the delivered rates and the spread report are bit-identical; the Icarus suite (9 tests) stays green |

**O6 was NOT implemented.** It changes the Icarus's own code and remains a separate Icarus-owner
assessment (`REQ-ICA-PERF-1`).

## 3. Three further defects found and corrected

These were found while completing the corrections, and each would have invalidated the experiment:

1. **The task's contingency was not implemented.** The task stream drew the outcome **independently of
   the cue** and gave the ALS a **constant** label (the rewarded cue's index), while the probe scored
   the ALS's decision against a *different* quantity. Under that wiring the primary endpoint was pinned
   at chance before any measurement: the training label and the probe's expected answer were not the
   same quantity. The correction makes the outcome follow the cue and the probe's expected class the
   cue's outcome class — the same quantity the ALS is trained on.
2. **The endpoints were defined but never computed.** `learning_endpoint`, `retention_endpoint`,
   `adaptation_endpoint` and the A5 erasure contrast existed but no cell-run called them. They are now
   computed and carried by every cell-run.
3. **The ALS trained on the test-split sequences.** The ALS's weight updates are now bound to the train
   split; the validation split selects the checkpoint; the test split is evaluated once.

## 4. The ALS's per-seed BASE checkpoint — the preregistration's binding, RESOLVED

The preregistration binds "the ALS's **base** checkpoint for the seed; **the pre-trained
`checkpoint_reversed.pt` must never be used**" — a pre-trained reversed checkpoint would make P4 look
like retrieval instead of relearning.

The ALS repository holds base checkpoints for **two** seeds only, and with an architecture the harness's
ALS did not use (hidden 64 / 16 features / attention pooling). The resolution:

* the harness's ALS now uses the ALS's **base architecture**, so the base checkpoints load **strictly**
  (a mismatch is an error, never a partial load);
* the **twelve** per-seed base checkpoints were produced with the ALS repository's **own** base
  curriculum (`scripts/train.py` → `run_training_only`, the ALS's own config, the ALS's own code,
  unmodified), 109 s per seed, and written into the **Hybrid's** results area — so the ALS repository is
  **read, never written**, and remains clean at `b9c6d3d`;
* all twelve load strictly, each with a distinct parameter hash, and the **reversed** checkpoint is
  never a candidate (the loader raises if it is).

## 5. The consolidated review's verdict — PASS

Every item of the directive's Section 2 was checked, with the real substrate drivers for the claims
about actual substrate behaviour:

| requirement | verdict | evidence |
|---|---|---|
| all four conditions correctly implemented | PASS | C0–C3 present in the execution manifest; each cell's arms and receipts verified |
| all four phases correctly implemented | PASS | P1–P4 present; the rehearsal's ledger shows 1800 acquisition trials (15 × 60 × 2), G = 15, 192 test probes |
| both real substrates participate through their real drivers | PASS | the rehearsal ran on the real `run-007` substrate with the ALS's base checkpoint; the substrate's own `acquire()`/`erase()` contracts were exercised |
| learning controls work correctly | PASS | the Icarus's learning controller is armed/disarmed per cell; the substrate's own erasure changes the weight hash |
| ALS validation selection is independent of the test split | PASS | `split_used: "validation"`, `test_evaluated_for_selection: false`; the ALS's updates are bound to the train split |
| pristine restoration uses an unlearned checkpoint | PASS | written before learning, restored through the same path |
| learned-state isolation between cells | PASS | each cell-run is its own process with its own substrate and ALS; the four cells' ALS hashes differ where learning occurred |
| exposure equivalence is exact | PASS | the ledger's exposure key is compared exactly; the validation probes are counted so the key matches |
| G = 15 preserved | PASS | 15 trials / 300 ms, bound by the config digest |
| S7 state-identity checking enforced | PASS | a drift between the post-acquisition and post-gap identities stops the run; the test arms the drift on the gap itself |
| A5 erasure fixed and consistent | PASS | amount 1.0 frozen; the real rehearsal measured 12 erased and 12 intact sequences |
| the 240-unit execution manifest is complete | PASS | 96 primary + 144 control = 240 |
| statistics and stopping conditions match the preregistration | PASS | the analyser implements the exact Wilcoxon, the sign test, Holm over the family of five, bootstrap CIs, the majority-class baseline of the exact test split, per-class reporting, and the symmetry check (degenerate ≠ failed) |
| evidence sufficient to reconstruct the results | PASS | each cell-run carries its ledger, receipts, all probe rows with their expected classes, the state identities at four points, the checkpoints, the selection history and the endpoints |
| failure recovery follows the frozen restart policy | PASS | a failed unit is restarted from scratch in a fresh process, at most twice, its partial directory quarantined and never reused; a failed unit is never dropped from the denominator |
| no prohibited production or frozen-substrate change | PASS | both repositories clean at their recorded commits; no SLIC artefact touched; no production or inference-semantics change |

## 6. The execution gate — 24/24 PASS

The gate was run against the **committed** state, with every digest verified against the live files:

```
[PASS] the consolidated readiness review passes          [PASS] all required tests pass
[PASS] the final package verifies against the live files  [PASS] the safeguard sentinel passes
[PASS] the implementation freeze check passes             [PASS] the V6 freeze passes
[PASS] the integrity verifier passes                      [PASS] the R5 corrected-execution freeze passes
[PASS] the execution manifest holds exactly 240 cell-runs  [PASS] the R5 Stage A / B1 freezes pass
[PASS] all four conditions are present                    [PASS] the R4 final freeze passes
[PASS] all four phases are present                        [PASS] the R3 freeze passes
[PASS] G = 15 is preserved                                [PASS] the authorization binds the live package's digests
[PASS] the preregistration's parameters are unchanged     [PASS] every authorization binding is resolved
[PASS] the preregistration and the amendment are unchanged [PASS] the ALS's 12 per-seed base checkpoints are bound
[PASS] the ALS and Icarus repositories are untouched       [PASS] the working tree is clean
[PASS] the scheduler passes its memory guard
```

## 7. Limits and honest caveats

* The rehearsal's **C0** and **C3** cells were executed before the run set; they are rehearsal
  artefacts under `results/sir_ice_rehearsal/` and are **not** part of the 240-unit run set's evidence.
* The control arms cost more than the primary runs, so the wall-time estimate is dominated by the
  controls; the estimate uses the measured per-trial costs and a 15 % parallel-efficiency allowance, and
  the conservative figure (16.04 h) carries a 25 % measurement margin and doubled ALS-training estimate.
* The ALS's base checkpoints were produced by the ALS repository's own base curriculum; they are the
  ALS's own artefacts, read into the Hybrid, and the ALS repository was not modified.
* The interaction's interpretation limits are the preregistration's: a positive `I` is an additive
  departure, not synergy, and the alignment probe is what separates the proposed mechanism from generic
  complementarity.
