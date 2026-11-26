# SiR — Integrated Cognitive Learning Experiment: IMPLEMENTATION REPORT

**Grant:** `SIR-INTEGRATED-COGNITIVE-IMPLEMENTATION-01` (owner, 2026-11-26), baseline HEAD `fa8df6f`.
**Scope:** the three coordinated Hybrid changes. **The experimental execution, the training and the
calibration probes remain UNAUTHORIZED** — no experimental condition was executed, no training run was
performed, no calibration probe was run, and no new experimental measurement was taken.

---

## 1. The three changes and their tests

### 1. The Icarus learning-control and state pass-through (`src/integration/icarus_real.py`)

Thin delegations to the **substrate's own** documented contracts (`fly/api.py` v1.1.0). The rule, the
eligibility window, the clip and the acquisition protocol remain the substrate's — nothing is overridden.

| method | substrate contract |
|---|---|
| `arm_learning` / `disarm_learning` / `learning_enabled` | the substrate's `LearningController` |
| `acquire` | the substrate's acquisition contract (returns its own association id, footprint hash, weight hash) |
| `present_cue` | the substrate's retrieval contract (cue alone, no drive, no plasticity) |
| `erase` | the substrate's rank-targeted erasure contract |
| `save_checkpoint` / `load_checkpoint` | the substrate's documented checkpoint format |
| `weight_hash` / `edge_count` / `pristine_weight_hash` / `association_ids` | the state identity of record |

**The probe path cannot learn:** the shim's `learn` flag is kept in step with the substrate's armed
state, and `learn=False` explicitly **disarms** the controller.

### 2. The ALS checkpoint and restore pass-through (`src/integration/als_real.py`)

The ALS already ships a **verified** resumable execution state (`save_execution_state` /
`resume_execution_state`, carrying the model, the optimiser and the RNG states). The pass-through makes
it reachable from the Hybrid and adds the state identity the receipts need. **It re-implements nothing:
the payload is the ALS's own.** Added: `attach_optimiser`, `parameter_hash` (SHA-256 over the parameter
vector in a fixed name order), `optimiser_step_count`, `save_checkpoint`, `load_checkpoint`.

### 3. The experiment harness (`prototypes/sir_ice_harness.py`, `sir_ice_scheduler.py`, `sir_ice_worker.py`, `verify_sir_ice.py`)

The apparatus, composed from the **existing** integration architecture: the existing adapter
(`ALSICarusAdapter`) and its `ActivityEncoder`, the existing real-substrate shims, the existing test
doubles, the existing held-out protocol and the existing `verify_e0.py`-style number-verification
pattern. **No new codebase, evidence framework, journal layer, state-management layer or abstraction.**

| element | what it does |
|---|---|
| `ExperimentConfig` | the preregistration's parameters as **frozen constants**, with `config_digest()` — the digest the authorization record binds |
| `ExposureLedger` | what each cell experienced; the cross-cell comparison is an **exact equality**, checked before any result is read (S1) |
| `ParticipationReceipts` | per substrate: the Icarus's weight hash, pristine hash, edge count, total spikes and readout; the ALS's parameter hash, optimiser steps and loss trajectory; the channel's requested drive, delivered rate and discarded spread |
| the four phases | P1 acquisition (15 episodes/sequence), P2 cue-only probe (2/sequence), P3 interruption (checkpoint → **fresh process** → identical probe), P4 changed contingency (15 fresh episodes + probe) |
| the retention gap | **G = 15** unstimulated trials (300 ms), inside the gap, with the S7 state-identity gate |
| the endpoints | L1–L5, R1–R3 (R1 is storage and is never evidence of memory), A1–A5, and `I = (C3−C1) − (C2−C0)` |
| the controls | shuffled response, random channel, stateless substrate, pristine restore, ideal drive, misaligned drive — each wired to the substrate's own contract where it has one |
| the stopping conditions | S1 unequal exposure, S2 missing substrate contribution, S3 failed restoration, S4 integrity problems, S5 degenerate response, S6 gate failure, **S7 the learned state did not survive the gap** |
| the scheduler | 4 workers, one thread each, the 96-unit queue in the approved order, the predetermined restart rule (restart from scratch in a fresh process, max 2, partial directories quarantined and never reused) |
| the verifier | fail-closed: the configuration, the authorization record, the external repositories, the exposure ledger, the receipts and the S7 integrity |

### The tests

| suite | count | what it establishes |
|---|---|---|
| `tests/test_sir_ice_harness.py` | 21 | the frozen configuration matches the preregistration; the cells are the 2×2; the task stream is identical across cells and deterministic in the seed; the split moves whole sequences; S1/S2/S3/S7 fire exactly when they should; the interaction is the standard 2×2; R1 is not memory; the four cells are isolated **in their own learned state**; the protocol completes and records the exposure; the queue is the 96 units in the approved order; the scheduler pins one thread per worker |
| `tests/test_sir_ice_pass_throughs.py` | 9 | the learning controller is reachable and disarmed by default; **a disarmed probe leaves the weight hash unchanged**; the edge count is constant; acquisition, retrieval and erasure are reachable; the substrate's checkpoint round trip restores the hash; the ALS's parameter hash changes iff a parameter changes; the ALS's checkpoint restores the parameters and carries the optimiser; **the harness drives both real pass-throughs** |
| the existing suites | 18 | `test_icarus_real.py` and `test_als_real.py` remain green — the pass-throughs changed no existing behaviour |

**30 new tests, all passing; 48 with the existing substrate suites.**

## 2. The evidence that the harness exercises both real substrate pass-throughs

`test_the_harness_drives_both_real_pass_throughs` loads the **real** ALS and the **real** Icarus
through the new `RealSubstrateDriver`, and establishes that: the learning control is reachable and
disarmed; **one disarmed trial leaves the Icarus's weight hash unchanged** (the probe path cannot
learn); the ALS's checkpoint/restore round trip returns the same parameter hash; and the receipts carry
the state identity of both substrates.

It is a **wiring check, not an experimental condition**: no cell is evaluated, no endpoint is computed,
no learning is enabled, and no training or calibration probe is performed. The P3 restoration on the
real substrate is a **fresh process** — the worker spawns a subprocess that loads the substrate's own
checkpoint and the ALS's own resumable state and reports the restored identity.

## 3. Condition isolation and the preregistered exposure

- **Isolation.** Each cell-run is its own process with its own substrate instances and its own output
  directory; no unit shares mutable state with another. The test `test_the_four_cells_are_isolated_in_their_learning_state`
  shows the ALS's learned state differs between C0 and C1, the Icarus's between C0 and C2, and both are
  present in C3.
- **Exposure.** Every cell receives the identical task stream — the same sequences in the same order, the
  same stimuli and drives, the same outcome labels, the same episode and probe counts, the same split,
  the same seeds, the same scorer and the same thresholds. The only difference is which learning
  mechanisms may act. The `ExposureLedger` **records** this per cell and the cross-cell comparison is an
  exact equality (S1), checked before any result is read.
- **The label.** The task's own outcome label reaches the ALS in the cells where ALS learning is on and
  **never reaches the Icarus** in any cell; the Icarus learns only from the co-occurrence of cue and
  drive. There is no external answer key anywhere in the experiment.
- **The frozen parameters.** G = 15 (300 ms), the 60 sequences, the 24/12/24 split, the 15 episodes,
  the 2 probes, 12 seeds × 2 restarts, the 0.10 minimum effect, the 10-of-12 rule, the five-contrast
  family and α = 0.05 are all in `ExperimentConfig` and all are asserted by the tests and by the freeze
  checker.

## 4. The frozen implementation manifest and the exact digests

`results/sir_ice_implementation_freeze/FREEZE_MANIFEST.json` — written by
`scripts/sir_ice_implementation_freeze_check.py --write`, verified by `--check`.

| artefact | sha256 |
|---|---|
| `results/sir_ice_implementation_freeze/FREEZE_MANIFEST.json` | *(the manifest's own digest is printed by the checker and recorded in the commit)* |
| `src/integration/icarus_real.py` | the pass-through |
| `src/integration/als_real.py` | the pass-through |
| `prototypes/sir_ice_harness.py` | the harness |
| `prototypes/sir_ice_scheduler.py` | the scheduler |
| `prototypes/sir_ice_worker.py` | the one-cell-run worker |
| `prototypes/verify_sir_ice.py` | the fail-closed verifier |
| `tests/test_sir_ice_harness.py` | the harness tests |
| `tests/test_sir_ice_pass_throughs.py` | the pass-through tests |
| the preregistration, the amendment, the proposal, the performance assessment | the design authority |

**Configuration digest (what an execution authorization would bind):**
`681ec4b9975100b6bc8e75178c6155d9be0ddc4c4344953e9f71e6d9c0a82efa`

## 5. The consolidated implementation review

One review, run by `scripts/sir_ice_implementation_freeze_check.py --check`, which fails closed:

1. the twelve frozen artefacts are byte-identical;
2. the live configuration's G, its gap in milliseconds and its config digest equal the frozen ones;
3. the authorization record carries **no** execution permission and no grant text;
4. the ALS and Icarus repositories are untouched;
5. the four test suites pass;
6. the fail-closed integrity verifier passes.

## 6. Unresolved issues

1. **The control arms are outside the preregistered cost envelope.** The stateless and pristine-restore
   controls need a *different substrate state*, so they cannot be probe blocks inside a cell-run: they
   are additional cell-runs. The scheduler plans **96 + 144 = 240 units**, where the preregistered
   envelope counted 96 (19.67 h of CPU, ≈5.7 h at 4 workers). **The envelope must be restated before
   any execution grant.**
2. **The `pristine_restore` control's distinct behaviour is not yet implemented.** The mode is queued and
   the harness restores the *learned* checkpoint; restoring an **unlearned** checkpoint through the same
   path (the control that distinguishes "a file came back" from "the function came back") is specified
   in the preregistration and must be wired before execution.
3. **The ALS's validation-based checkpoint selection is not implemented.** The harness evaluates the
   held-out (test) split once ✓, but it does not yet select the ALS's checkpoint on the validation split
   as the preregistered held-out protocol requires. This is a preregistered requirement and is not
   satisfied by the current harness.
4. **The ALS's update loop is the harness's own minimal CE update**, not the ALS's own `Trainer`
   (which owns the curriculum). The ALS's demonstrated training path should be confirmed as
   acceptable, or the harness should call the ALS's trainer.
5. **The A5 erasure uses amount = 1.0** (a full rank-targeted erasure). The preregistration fixes the
   *split* (sequence parity) but not the amount; the amount is a choice to be confirmed.
6. **The doubles' erasure is a stand-in** (the eligibility trace is cleared). The real driver calls the
   substrate's own `erase()` ✓ — the mechanism whose competence the Icarus has actually demonstrated.
7. **Four pre-existing test failures** in `tests/test_m1_stage3_v3_preflight.py`,
   `tests/test_m1_v6_analysis.py` and `tests/test_m1_v6_execution_readiness.py`. They fail **identically
   with and without this milestone's changes** (verified by stashing them), are unrelated to SIR-ICE, and
   were not touched.
8. **The implementation's location differs from the preregistration's wording.** The preregistration
   named `src/integration/icarus_real.py` and `src/integration/als_real.py` for the pass-throughs — that
   is where they are ✓ — and named "one new harness module" for the harness; the harness is four modules
   (harness, scheduler, worker, verifier) because the scheduler, the per-unit worker and the
   fail-closed verifier are separately testable artefacts. No architectural abstraction was added.

## 7. What is NOT established

- **No experimental result exists.** No cell, no condition, no endpoint and no interaction has been
  measured. The harness has been exercised against the test doubles and against the real substrates'
  contracts, never against an experimental condition.
- **The four-gate mechanism's behaviour is unknown.** Nothing here speaks to whether the integrated
  system learns, retains or adapts; the implementation only makes the question answerable.
- **No production, inference-semantics, ALS or Icarus behaviour was changed.** The ALS's and Icarus's
  repositories are untouched at `b9c6d3d` and `5a82c8f`.
- **The execution remains unauthorized.** The next step is a separate execution grant bound to the exact
  post-implementation digests, after the envelope is restated (item 1) and items 2–3 are closed.
