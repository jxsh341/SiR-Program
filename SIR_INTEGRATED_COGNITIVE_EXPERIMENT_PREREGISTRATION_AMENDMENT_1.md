# AMENDMENT 1 — Integrated Cognitive Learning Experiment, preregistration

**Amendment ID:** `SIR-ICE-PREREG-AMEND-1`
**Status:** **APPROVED by the owner, 2026-11-26.** Frozen as a **successor** to the preregistration; the
preregistration itself is **not edited in place** and remains the frozen authority.

**Predecessor (unchanged, digest-verified):** `SIR_INTEGRATED_COGNITIVE_EXPERIMENT_PREREGISTRATION.md`
at commit `f733bad`, sha256 `716dfa9f24cb897929798ecd67df0d746ddd6ed862fe6e6256502d260a15fff3`.
**Proposal (unchanged):** `SIR_INTEGRATED_COGNITIVE_EXPERIMENT_PROPOSAL.md` at commit `705cc5e`.

**Revision history of this amendment.** A draft was circulated on 2026-11-26 (sha256
`6ac0457aae5fa969b8a8d16e82165fef2fad05cf79b6b5e85bbfdb4791552673`, commit `38728c4`) and was marked
PROPOSED. This final version incorporates the owner's approval and the owner's two conditions, and
**corrects one statement in the draft**: the draft asserted that the substrate's cue-only retrieval had
been "demonstrated after 15 no-stimulus trials". The artefacts show a finer truth, recorded in §3.

---

## 1. The approved decision

| item | decision |
|---|---|
| **G = 15 unstimulated Icarus trials (300 ms)** | **APPROVED** |
| G = 30 (600 ms) | rejected |
| preregistration amendment | approved in principle, subject to the two conditions — **both discharged in §4 and §5** |
| O1–O5 (the safe optimisation shortlist) | retained |
| O6 (the Icarus-side index-map hoist) | separate Icarus-owner assessment (`REQ-ICA-PERF-1`) |
| four-worker scheduler | recommended |
| Hybrid implementation | **not authorized** |
| experimental execution | **not authorized** |

**Owner's approval, 2026-11-26:** *"I approve G = 15 unstimulated Icarus trials (300 ms) as the
scientific design decision. I see no reason to extend it to 600 ms. The rationale is sound: 300 ms is
supported by the frozen E2-R retrieval evidence, while 600 ms would extend beyond the demonstrated
retrieval horizon. The interval also gives us a matched 300 ms interruption for ALS. Most importantly,
it tests retention across an interruption rather than merely demonstrating that a stored association still
exists."*

## 2. Why G = 15, and why not 12 or 30

| consideration | evidence | consequence for G |
|---|---|---|
| **The interruption is already a genuine one.** The preregistration places the process restart *inside* the gap: checkpoint, terminate, restore in a fresh process. The substrate's simulator is stateless per call (`simulate_lif` reinitialises `v`) | the substrate's stateless-per-call design; the preregistration's P3 | the transient activity pathway is **excluded by construction**; the retention measurement is specifically about **learned** state — the experiment's actual subject |
| **Inside the demonstrated weight-persistence horizon** | the frozen R1 blocks: the trial-keyed checkpoints for trials 15–30 (15 no-stimulus trials) are **bit-identical end-acquisition → end-retention in 12 of 12 blocks** (verified directly from the artefacts, §4) | G = 15 is the largest interval whose *state* persistence is demonstrated, not extrapolated |
| **The retrieval points are flat across the retention window** | the registered probe points (trials 0, 5, 10, 15, 20, 25) show the cue-alone response unchanged across the retention points; the authoritative figure is **76–89 Hz, flat across all points** | the acquired association stays retrievable through the silent window; the probe-to-probe variation is the substrate's own per-call RNG restart, which is documented |
| **On the frozen delay curve** | E2-R: performance 1.0000 at 100, 300 and 600 ms, with 600 ms a *lower bound*; 300 ms is also a zero-shot transfer target (0.9909 ± 0.0252) | the interval sits on the same axis as the frozen evidence, at a point that is both retrained and transferred |
| **G = 12 is under-powered** | it sits inside the interval the ALS's own recurrent memory already covers | more competitor opportunity, no stronger claim |
| **G = 30 exceeds the demonstrated envelope** | it is 30 no-stimulus trials: beyond the 15-trial weight-persistence evidence *and* beyond the last probed retrieval point | the retention claim would become an extrapolation in exchange for ≈1.8 h of wall time the science does not justify |
| **The cost is not decisive** | the measured marginal cost is **13.0 s per cell-seed per unit of G** | G = 12 → 18.6 h CPU; **G = 15 → 19.7 h CPU**; G = 30 → 24.9 h CPU — a spread of ≈1.8 h of wall time at 4 workers |

## 3. The parameter, defined precisely

| field | value |
|---|---|
| `retention_gap_trials` | **15** |
| **one unit of G** | **one unstimulated Icarus trial** on the `run-007` substrate at `trial_duration_ms = 20.0` — **20 ms of substrate time** |
| `retention_gap_ms_substrate` | **300** |
| what happens during the gap | no stimulus of any kind; the carrier population is not driven; **the process restart (checkpoint → terminate → restore in a fresh process) occurs inside the gap** |
| ALS blank steps across the gap | **configuration-derived**: `ceil(G × 20 ms ÷ als_dt)`; at the 50 ms ALS step = **6 steps**. The ALS/Icarus timing ratio is bound in the experiment configuration, not assumed here |
| invariance | **identical in all four cells, all 12 seeds and both restarts**; a configuration field, not a per-cell choice |
| binding | the value, the unit definition and the derived ALS-step count are written into the experiment configuration and **bound by digest in the execution authorization record** |

## 4. Condition 1 — the retrievability gate does not become an unauthorized experiment

**Requirement (owner):** the gate must use existing frozen evidence or a non-experimental preflight; it
must not introduce a new calibration trial, training run or experimental measurement; if existing
evidence cannot establish it, the issue comes back for a separate decision.

**Finding: existing frozen evidence establishes it. The gate therefore requires no execution of any kind
— no preflight, no calibration, no trial, no training run, no new measurement.** The gate has two parts,
both discharged without running anything:

### 4.1 Part A — documentary, discharged by frozen evidence (no execution)

Read directly from the Icarus repository's frozen artefacts (`fly-cognition` at `5a82c8f`), not from prose:

| evidence | what it shows | verification |
|---|---|---|
| `results/phase2/taskB_r1/ckpt_l1_*/weights_trial_0015..0030.npz` — 192 files across the 12 L1 blocks | the acquired weight state is **bit-identical at every one of the 15 no-stimulus retention trials** in **12 of 12 blocks** | computed from the files: **12/12 blocks** have a single distinct digest across trials 15–30 |
| `results/phase2/taskB_r1/ckpt_l1_*/history.jsonl` — 12 files | each block records **15 silent (no-stimulus) rows** (`total_spikes = 0`) and the registered probe points at trials **[0, 5, 10, 15, 20, 25]**, identical in every block; the GNG521-feed cue-alone probe rows read 60–86 Hz at the retention points, flat across them | computed from the files |
| `docs/TASK_B_CLOSEOUT.md` (sha256 `57198028a891dc64be057b8e1f51ec1a0c012603fc0aa27980e34030ef6293b0`) | the authoritative statement: **12/12 blocks RETAINED; cue-alone 76–89 Hz, flat across all points**; "spontaneous silence confirmed at weight level" | read in full |
| `docs/FLY_LEARN_001_DECISIONS.md` (sha256 `fff6cf0c1f24fbcd0074570547ed8c29afb2e3bd569cda7501d4e6ad3c33ee94`) | the trial-keyed checkpoint convention: `weights_trial_15` = end-of-acquisition; **16–30 = the 15 no-stimulus retention trials** | read in full |

**Evidence manifest:** 204 files (192 retention-window checkpoints + 12 block histories), listed as
`path  sha256` in sorted order; the manifest's own digest is
**`ce63d25f348ad7e0e1ed68a8e4c9b6addc49f8557e4b8f38f1e46bf0f251d6f1`**, and the manifest is bound in the
authorization record.

**What this establishes, stated at the limit it actually reaches:** the acquired state survives 15
unstimulated trials bit-identically ✓, and its retrieval was probed at the retention points up to trial 25
(≈ +9/+10 silent trials) and remained flat ✓. The **+15 retrieval is implied by the unchanged state**,
not directly probed in the frozen record — which is precisely why the gate has a second part (§4.2), and
why the run's own cue-only probe is the measurement of the retrieval rather than a preliminary check of it.

### 4.2 Part B — in-run state identity (no new trial, no calibration, no measurement)

**The gate:** the Icarus's weight-matrix hash **at the end of the gap** must equal the hash **at the end
of the acquisition phase**.

- Both hashes are already produced by the preregistered run — they are the participation receipts the
  preregistration already requires per phase (§8). The gate compares two numbers the run already records;
  it adds no trial, no stimulus, no probe and no measurement.
- **A mismatch is a stopping condition (S7, §7):** the learned state did not survive the gap, so the
  retention analysis is void and the failure is reported as an integrity failure — never explained away
  and never repaired by adjusting G.
- The gate's purpose is narrow and stated: it ensures that any change in the cue-only probe response is
  attributable to the *retrievability* of the learned state rather than to a corrupted, partially updated
  or silently rewritten substrate.

**No preflight is required, and none is authorized.** If the in-run state identity were to fail, the
prescribed action is to stop and report — not to re-measure, re-calibrate or adjust.

## 5. Condition 2 — exact authorization boundaries preserved

| requirement | how it is met |
|---|---|
| the amendment remains a **successor** to the frozen preregistration, never an in-place edit | the preregistration file is byte-identical to its committed state (`716dfa9f…` at `f733bad`) ✓; this amendment is a separate document with its own digest ✓; the draft's digest is recorded in the revision history ✓ |
| the amendment's **complete SHA-256** is recorded | in the authorization record's `bindings_resolved` (`SIR_INTEGRATED_COGNITIVE_EXPERIMENT_PREREGISTRATION_AMENDMENT_1.md`) ✓, together with the evidence manifest's digest (§4.1) ✓ |
| and **verified against the authorization binding** | the record is re-verified against the live files immediately after this amendment is written; the verification result is stated in the package's delivery report ✓ |
| **all execution permissions remain false** | all 17 flags in the authorization record remain `false`; the record carries no approver, no date and no grant text ✓ |

## 6. The reconciled execution envelope (G = 15)

**Units.** 12 seeds × 2 restarts × 4 cells = **96 cell-runs**; each cell-run is **1,800 acquisition
trials + 360 probe trials + 60·G gap trials**.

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

**Reconciliation.** One unit of G costs 13.01 s × 96 cell-runs = 1,249 s = 0.347 h of CPU, which at 4
workers with the stated 15% parallel-efficiency allowance is **≈0.100 h of wall time per unit of G**; the
G = 12 → G = 30 difference of 18 units is therefore **≈1.8 h**, exactly the difference between the two
previously quoted projections.

| workers | RAM (305 MiB each) | CPU | wall (G = 15) |
|---|---|---|---|
| 1 | 0.31 GiB | 19.7 h | 19.7 h |
| 2 | 0.60 GiB | 19.7 h | ≈10.6 h |
| **4** | **1.19 GiB** | 19.7 h | **≈5.7 h** |
| 6 | 1.79 GiB | 19.7 h | ≈4.1 h (RAM-guarded) |
| 8 | 2.38 GiB | 19.7 h | **rejected** on this host (2.5 GiB available) |

## 7. Stopping conditions added by this amendment

| id | condition | action |
|---|---|---|
| **S7** | **the learned state did not survive the gap** — the Icarus's weight-matrix hash at the end of the gap differs from the hash at the end of the acquisition phase | **STOP** the retention analysis (R1–R3); the failure is reported as an integrity failure; G is never adjusted to accommodate it |

## 8. Approval

| field | value |
|---|---|
| proposed by | the agent, 2026-11-26 (draft, `6ac0457a…`, commit `38728c4`) |
| owner decision | **APPROVED**, 2026-11-26, with two conditions, both discharged in §4 and §5 |
| approved at | **2026-11-26** |
| binding in the authorization record | `retention_gap_trials: 15`, `retention_gap_ms_substrate: 300`, the unit definition, this record's digest, and the §4.1 evidence manifest's digest |
| effect on permissions | **none** — all 17 execution permissions remain false; the Hybrid implementation and the experimental execution remain unauthorized |

**What this amendment does not change:** the conditions, phases, endpoints, thresholds, seed count, restart
count, statistical methods, exposure equivalence, controls, failure criteria and the interpretation map are
unchanged. No cell, phase, trial, endpoint, seed or repetition is added, removed or reduced. The ALS's
checkpoint restore, the pristine-restore control, the participation receipts and the channel-leverage bound
are untouched. The only addition is stopping condition **S7**, which is a *failure* condition and adds no
work.
