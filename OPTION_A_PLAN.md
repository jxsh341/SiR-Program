# OPTION A — EXECUTION PLAN

**Decision:** 2026-11-06 — trial-granular integration. One ALS step ↔ one
Icarus trial. Requires **REQ-ALS-1 only**, and even that is not on the
critical path (see §2).

**Status:** the plumbing is built and verified against the REAL systems.
The experiment harness is the remaining work.

---

## 1. What is already done and verified

| artefact | what it is | verified |
|---|---|---|
| `src/integration/als_real.py` | the real ALS `GraphTemporalModel` behind the adapter's `ALSSubstrate` protocol | `tests/test_als_real.py` — 7 tests |
| `src/integration/icarus_real.py` | the real `FlySubstrate` behind the adapter's `IcarusSubstrate` protocol, trial-granular | `tests/test_icarus_real.py` — 9 tests |
| `prototypes/option_a_real_loop.py` | the full loop, real ALS ↔ real Icarus | `prototypes/results/option_a_real_loop.json` |

**Measured on the real systems:**

- Real Icarus: **40,290 neurons**, **0.279 s per trial** (20 ms trial).
- Real ALS consumes the Icarus's response through the reserved channel:
  logits move by **1.47** and the **prediction flips**, with the two graphs
  differing *only* in that channel.
- The Icarus's response **carries information**: sugar stimulus → 524
  spikes / 219 neurons; bitter stimulus → 660 spikes / 287 neurons.
- The three-rate reduction is measured, not assumed: the quantiser reports
  the requested drive, the delivered rate, and the within-population spread
  it discarded.

---

## 2. The one thing that needs a human: send REQ-ALS-1

**File:** `requirements/REQUIREMENTS_FOR_ALS_AGENT.md`

**Message to the ALS agent:** the Hybrid Integration Prototype needs a
documented, optional way for the ALS to consume an external continuous
activity signal — either a first-class `activity_features` field on
`GraphData`, or a documented metadata convention the encoder reads. The
current adapter delivers Icarus activity as `metadata['icarus_activity']`
and the ALS never reads `metadata`, so that channel is inert (measured: 0
of the adapter's codec parameters receive a gradient against the real ALS).

**It is not blocking.** Until it lands, the response is delivered through a
**reserved input channel** — one node-feature column the harness fills. The
ALS consumes it through its ordinary `input_proj`, so **no ALS change is
needed**, and the reserved channel is a legitimate feature-level fusion.

The upgrade path is mechanical: the harness writes the same per-node
activity vector, and the delivery route switches from a reserved column to
the documented port. The experiment code does not change.

---

## 3. The experiment to run next (E0)

**Question:** on the REAL ALS and the REAL Icarus, does the hybrid beat the
real ALS alone — against the majority-class baseline, with a CI?

**Design.**

| element | choice | why |
|---|---|---|
| substrate | real ALS (`run-007` equivalent: `artificial_cns`), real Icarus (`run-007` snapshot, 40,290 neurons) | no test doubles |
| task | two-class graph classification (sugar vs bitter) whose own features are **ambiguous** — the label is not recoverable from them | so the ALS alone is at baseline and any gain is attributable to the Icarus |
| Icarus stimulus | the real sugar / bitter GRN populations, at the measured drive | the Icarus does its real, validated computation |
| Icarus → ALS | the Icarus's spike counts, per node, via the anatomical correspondence (cue / sugar / bitter / MN9_L) | no pooling across unrelated neurons |
| ALS → Icarus | the ALS's per-node drive → three population rates (cue → slot 1, sugar → slot 2, bitter → slot 3) | the substrate's own three-slot limit; the reduction's cost is reported |
| evaluation | stratified train/val/test, checkpoint on validation, test once, seeds repeated, paired per-seed differences with a 95% CI | the protocol this programme already uses and audits itself against |
| baseline | the **majority-class rate of the exact test split**, never 0.5 | the rule this programme learned the hard way |

**Arms.**

| arm | Icarus channel | what it shows |
|---|---|---|
| `als_only` | absent | the real ALS alone — must be at baseline |
| `hybrid` | the Icarus's real response | the combined system |
| `hybrid_shuffled` | the response, shuffled across samples | **the decisive control** — separates "the Icarus carries information" from "an extra input channel helps" |
| `hybrid_zero` | the channel present but constant | separates "information" from "extra width" |

`hybrid_shuffled` is the arm that makes the result mean anything. Without
it, a gain could be an artefact of the extra input dimension.

**Cost.** 0.279 s per Icarus trial. Precompute the Icarus's response once
per sample (it does not depend on the ALS's weights in the cached design),
so the training loop costs nothing extra; a fully coupled variant
(re-running the Icarus every epoch) costs `samples × epochs × 0.279 s` and
is affordable at ~100 samples × 30 epochs ≈ 14 minutes per arm.

**Budget:** 4 arms × 5 seeds × 3 restarts, precomputed responses. The
Icarus cost is paid once: 100 samples × 0.279 s ≈ 28 s per arm-arm. The
ALS training is the dominant cost and is minutes, not hours.

---

## 4. Order of work

| step | work | exit criterion |
|---|---|---|
| 1 | **Forward REQ-ALS-1** | the ALS agent acknowledges the requirement |
| 2 | Build the E0 task generator: ambiguous graph features + the real sugar/bitter stimuli | the label is provably NOT recoverable from the ALS's own features (the identifiability gate) |
| 3 | Precompute the Icarus's responses for every sample | `prototypes/results/e0_icarus_responses.json` |
| 4 | Implement the 4 arms on the real ALS | one script, one flag per arm |
| 5 | Run the held-out protocol, 5 seeds × 3 restarts | a result file with per-seed values |
| 6 | **Verify the numbers mechanically** — extend `prototypes/verify_reconnaissance.py` | every quoted number matches the stored file |
| 7 | Report: the effect, its CI, the paired per-seed differences, and the scope limits | `HYBRID_ARCHITECTURE_REPORT.md` gains a real-substrate section |
| 8 | When REQ-ALS-1 lands: switch the delivery route from the reserved column to the documented port and re-run | the two routes agree, or the difference is explained |

---

## 5. What E0 will and will not show

**Will show:** whether the real ALS and the real Icarus, connected
trial-granular, produce a measurable improvement over the real ALS alone,
against the majority-class baseline, with a CI — and whether that
improvement survives the shuffled control.

**Will not show:**

- that the **memory-horizon mechanism** transfers. That mechanism needs
  REQ-ICA-1 (the substrate must be drivable in bins), because the
  reconnaissance measured that its state does not survive a bin boundary.
  Under Option A the Icarus's horizon exists *within* a trial but cannot
  be *addressed* mid-trial.
- that the integration is **bidirectional in a differentiable sense**. The
  Icarus is numpy/scipy; its response carries no autograd edge into the
  ALS. The ALS→Icarus direction is a three-scalar modulation.
- anything about the **real** reverse port, until REQ-ALS-1 lands.

**The null is a real result.** If `hybrid` does not beat `als_only`, or
does not beat `hybrid_shuffled`, then on real substrates the integration
does not help — and that must be reported as plainly as the Stage 21.7
positive.

---

## 6. Files to know

| file | role |
|---|---|
| `RECONNAISSANCE_REPORT.md` | the 11 reconnaissance deliverables; §6.2–6.4 are the blockers |
| `INTEGRATION_COMPATIBILITY_REGISTER.md` | PASS/FAIL per requirement, with evidence |
| `requirements/REQUIREMENTS_FOR_ALS_AGENT.md` | **send this** |
| `requirements/REQUIREMENTS_FOR_ICARUS_AGENT.md` | for later (Option B) |
| `src/integration/als_real.py` | the real ALS behind the protocol |
| `src/integration/icarus_real.py` | the real Icarus behind the protocol, trial-granular |
| `prototypes/option_a_real_loop.py` | the full loop, with the measured costs |
| `prototypes/verify_reconnaissance.py` | the number-checking harness to extend |
