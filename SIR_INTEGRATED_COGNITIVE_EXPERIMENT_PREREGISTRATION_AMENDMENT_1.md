# AMENDMENT 1 — SLIC-R5-independent: Integrated Cognitive Learning Experiment, preregistration

**Amendment ID:** `SIR-ICE-PREREG-AMEND-1`
**Status:** **PROPOSED — awaiting the owner's explicit approval.** The preregistration at commit
`f733bad` (sha256 `716dfa9f24cb897929798ecd67df0d746ddd6ed862fe6e6256502d260a15fff3`) is **not edited**;
this record names the amendment, per the programme's standing rule that a digest-bound specification is
never edited in place.

**Subject:** the preregistered retention interval `G`, which the performance assessment surfaced as
unspecified and uncosted, and the resulting execution envelope.

---

## 1. The decision

**G = 15** — fifteen unstimulated substrate trials, i.e. **300 ms of substrate time**.

**G = 12** (240 ms) is rejected as an under-powered interval: it sits inside the interval the ALS's own
recurrent memory already covers, so it maximises the competitor's opportunity without buying a stronger
retention claim.

**G = 30** (600 ms) is rejected because it exceeds the substrate's demonstrated **cue-only retrieval**
horizon by 2×. The Icarus's learned association has been shown to persist **hash-identically over 30
no-stimulus trials**, and its cue-only retrieval has been demonstrated over **15** no-stimulus trials.
Choosing 30 would make the *retrieval* claim — the thing the endpoint measures — an extrapolation beyond
its demonstrated envelope, in exchange for ≈1.8 h of wall time that the scientific argument does not
justify.

## 2. Why 15 is the right interval, on the measured evidence

| consideration | evidence | consequence for G |
|---|---|---|
| **The interruption is already a genuine one.** The preregistration places the process restart *inside* the gap: checkpoint, terminate, restore in a fresh process. The substrate's simulator is stateless per call (`simulate_lif` reinitialises `v`), so the transient activity pathway is **excluded by construction** | the substrate's stateless-per-call design; the preregistration's P3 | the retention measurement is specifically about **learned** state — the experiment's actual subject — and G is not the only thing making it an interruption |
| **Inside the demonstrated retrieval horizon** | the Icarus's learned association: cue-only retrieval demonstrated after **15 no-stimulus trials**; hash identity over 30 | G = 15 is the **largest** interval whose retrieval is demonstrated, not extrapolated |
| **On the frozen delay curve** | E2-R: performance 1.0000 at 100, 300 and 600 ms, with 600 ms a *lower bound*; 300 ms is also a zero-shot transfer target (0.9909 ± 0.0252) | the claim sits on the same axis as the frozen evidence, at a point that is both retrained and transferred |
| **The transient is not the carrier** | the substrate's sugar signature dies within ~750 ms; its bitter signature is self-sustaining | with the restart inside the gap, neither is the carrier of the retained information — so the substrate's transient horizon does **not** bound G |
| **The ALS's own memory is the competitor, and it is measured rather than assumed** | the ALS's raw logit-level dependence decays geometrically (0.108 at 4 blank steps, 0.027 at 8, 0.0068 at 16); E2-B showed a *trained* ALS still recovered the label at 0.7429 from a 0.013 raw dependence | the ALS's blank-step count at G = 15 is configuration-derived (6 steps at the 50 ms ALS step ⇒ ≈0.05 interpolated raw dependence); **a trained ALS may still exploit it**, which is exactly what the C1 cell measures, and why the factorial — not the gap length — carries the attribution |
| **The cost is not decisive** | the measured marginal cost is **13.0 s per cell-seed per unit of G** (60 gap trials × 0.2169 s) | G = 12 → 18.6 h CPU; **G = 15 → 19.7 h CPU**; G = 30 → 24.9 h CPU. The spread is ≈1.8 h of wall time at 4 workers for an extrapolation the evidence does not support |

## 3. The parameter, defined precisely

| field | value |
|---|---|
| `retention_gap_trials` | **15** |
| **one unit of G** | **one unstimulated Icarus trial** on the `run-007` substrate at `trial_duration_ms = 20.0` — i.e. **20 ms of substrate time** |
| `retention_gap_ms_substrate` | **300** |
| what happens during the gap | no stimulus of any kind; the carrier population is not driven; **the process restart (checkpoint → terminate → restore in a fresh process) occurs inside the gap** |
| ALS blank steps across the gap | **configuration-derived**: `ceil(G × 20 ms ÷ als_dt)`; at the 50 ms ALS step = **6 steps**. The ALS/Icarus timing ratio is bound in the experiment configuration, not assumed here |
| invariance | **identical in all four cells, all 12 seeds and both restarts**; it is a configuration field, not a per-cell choice |
| admissibility gate | before any cell runs, the substrate's learned association must still be retrievable after G silent trials on the reference substrate (the substrate's own retention evidence covers 15 trials). **If the gate fails, the run set does not start**; reducing G is an amendment requiring the owner's approval, never a silent adjustment |
| binding | the value, the unit definition and the derived ALS-step count are written into the experiment configuration and **bound by digest in the execution authorization record** |

## 4. The reconciled cost calculation (one consistent set of figures)

**Units.** 12 seeds × 2 restarts × 4 cells = **96 cell-runs**; each cell-run is **1,800 acquisition
trials + 360 probe trials + 60·G gap trials** = 2,160 + 60·G trials.

**Measured per-trial costs** (bounded probes of the existing paths, 2026-11-26): stimulated trial
0.1139 s · unstimulated gap trial 0.2169 s · learning-path matrix rebuild 0.307 s (C2/C3 only) ·
ALS training ≈20 s per cell-run (estimate).

| component | formula | seconds |
|---|---|---|
| baseline, C0/C1 | 1,800 × 0.1139 + 360 × 0.1139 + 20 (ALS) | **265.9** |
| baseline, C2/C3 | 1,800 × (0.1139 + 0.307) + 360 × 0.1139 + 20 (ALS) | **818.5** |
| gap, per cell-run | 60·G × 0.2169 | **13.01·G** |
| **whole run set, baseline** | 48 × 265.9 + 48 × 818.5 | **52,051 s = 14.46 h** |
| **whole run set, gap** | 96 × 13.01·G | **1,249·G s = 0.347·G h** |
| **whole run set at G = 15** | 14.46 + 5.21 | **19.67 h CPU** |

**Reconciliation of the marginal cost (the owner's item 3).** One unit of G costs 13.01 s × 96 cell-runs
= **1,249 s = 0.347 h of CPU**, which at 4 workers with the stated 15% parallel-efficiency allowance is
**≈0.10 h of wall time per unit of G**. The G = 12 → G = 30 difference is 18 units ⇒ **18 × 0.10 h =
≈1.8 h of wall time**, which is exactly the gap between the two previously quoted projections (≈5.4 h and
≈7.2 h). The two figures now reconcile arithmetically against the 13-second marginal cost.

**Restated execution envelope at G = 15.**

| workers | RAM (305 MiB each) | CPU | wall (G=15) |
|---|---|---|---|
| 1 | 0.31 GiB | 19.7 h | 19.7 h |
| 2 | 0.60 GiB | 19.7 h | ≈10.6 h |
| **4** | **1.19 GiB** | 19.7 h | **≈5.7 h** |
| 6 | 1.79 GiB | 19.7 h | ≈4.1 h (RAM-guarded) |
| 8 | 2.38 GiB | 19.7 h | **rejected** on this host (2.5 GiB available) |

## 5. What this amendment does not change

The conditions, phases, endpoints, thresholds, seed count, restart count, statistical methods, exposure
equivalence, controls, failure criteria, stopping conditions and the interpretation map are **unchanged**.
No cell, phase, trial, endpoint, seed or repetition is added, removed or reduced. The ALS's checkpoint
restore, the pristine-restore control, the participation receipts and the channel-leverage bound are
untouched.

## 6. Approval

| field | value |
|---|---|
| proposed by | the agent, 2026-11-26 |
| owner decision | *(pending)* |
| approved at | *(pending)* |
| binding in the authorization record | `retention_gap_trials: 15`, `retention_gap_ms_substrate: 300`, plus this record's digest |
| effect if not approved | the authorization record keeps `retention_gap_trials: null` and the execution grant remains impossible |

**Execution remains unauthorized.** This amendment changes no authorization flag.
