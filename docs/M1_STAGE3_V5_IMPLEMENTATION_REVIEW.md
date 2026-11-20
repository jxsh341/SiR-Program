# V5 CONSOLIDATED IMPLEMENTATION REVIEW

**Protocol:** M1-STAGE3-V5 · **Date:** 2026-11-15 · **Scope:** the 21 approved interface changes + the six mandatory gates
**Status:** REVIEW COMPLETE — implementation is sound and the gates pass. **The package is NOT frozen and NOT authorized; execution has NOT begun.**
**Authority:** owner directive of 2026-11-15 — implement, run the gates, one consolidated review, stop at freeze-and-authorize.

---

## 1. Verdict

| Item | Verdict |
|---|---|
| 21 interface changes implemented | **PASS** — all present, in new modules, no v3/v4-pinned file modified |
| Six mandatory gates | **ALL PASS** — `results/m1_stage3_v5/gates.json`, status `ALL_GATES_PASS` |
| V1–V4 evidence | **INTACT** — V4 manifest 0/75 pins differ; V4 execution evidence hashes unchanged |
| ALS / Icarus repositories | **UNTOUCHED** — both clean (`git status --short` empty) |
| Ready to freeze | **YES**, subject to the owner's authorization |
| Ready to execute | **NO** — no authorization record exists, and none may be created by the agent |

## 2. What was implemented

| File | New? | Implements | Notes |
|---|---|---|---|
| `src/m1/v5_task.py` | new | INT-V5-01…07 | `V5TaskEnv(GridFetchEnv)` — belief map, sensing radius, coordinate-free objective, recoverable key perturbation, belief-forgetting perturbation, recovery budget |
| `src/m1/v5_coordinator.py` | new | INT-V5-08…12 | `V5Coordinator(Coordinator)` — ALS read-back in the resource-location decision, journalled read-back trace, honest-failure path with **no** world-coordinate fallback |
| `src/m1/v5_als.py` | new | INT-V5-10, INT-V5-13/14 support | `V5ALSWorkingMemory` (CFG-RND / CFG-TRAINED), `RidgeCellDecoder` (C4) |
| `src/m1/stage3_matrix_v5.py` | new | INT-V5-16…18 | seven arms, acquisition→test phase split, endpoints derived from the recorded evidence only, status kept independent |
| `scripts/v5_gates.py` | new | INT-V5-21 | the six executable gates; writes `results/m1_stage3_v5/gates.json` |

**No file pinned by the v3 or v4 manifests was modified.** All V5 changes live in new modules and subclass the frozen classes — the pattern V4 itself used for its runner. Verified: V4 manifest reports **0 of 75 pins differing**, and `src/m1/{environment,coordinator,stage3_matrix,stage3_matrix_v2,stage3_matrix_v4,real_icarus,real_als,attempt_ledger,planner,scenario,ports,state,journal,evaluation}.py` all still match their frozen hashes.

## 3. Gate results (executable, recorded)

| Gate | Result | Evidence |
|---|---|---|
| **G1 leak closure** | **PASS** | The resource location is unreachable from the cognitive system: `objective.acquire_resource.at` is `None`; the `"R"` tile appears in `known_grid()` only at observed cells; `v5_coordinator.py` contains no `env.resource_pos` / `env.key_pos` / `env.goal_pos` read. The key, door and goal positions remain published **as task constraints** (documented in the V5 design) — withholding them would make the task unsolvable rather than memory-dependent. |
| **G2 memory necessity** | **PASS** | The memoryless system completed **0/8** calibration seeds; every failure was honest (`failure_budget_exhausted:NOTHING_TO_DELIVER`), not a crash. The task cannot be solved without a memory channel. |
| **G3 ALS read-back discriminability** | **PASS** | Candidate **C5** under **CFG-TRAINED** qualifies: held-out location accuracy **64/64 (1.000)** against a 0.125 baseline; content-specificity control: a donor state decodes to the **donor's** cell **64/64** and to the true cell **0/64**. |
| **G4 perturbation satisfiability** | **PASS** | With the best-possible memory (the G4 oracle), the post-perturbation state is solvable on **4/4** calibration seeds (14–20 steps). The task is not impossible — the exact V4 failure is excluded. |
| **G5 control discrimination** | **PASS** | The memory arm and the memoryless arm differ on **3/3** calibration seeds: memory arm completes (14/20/15 steps, `plan_changed=true`), memoryless fails on all three. No score inversion. |
| **G6 evidence fidelity** | **PASS** | Every one of the seven arms persists `stopped_reason`, `journal_entries`, `readback_trace`, `perturbations`, `memory_manipulation`, `recovery_steps` and `endpoints`. |

## 4. The finding that changed the design: why ALS was inert

**This is the single most important result of the implementation phase, and it was not visible before the gates ran.**

The frozen `load_real_als` (`src/integration/als_real.py:165-193`) builds the model with `torch.manual_seed` + `build_model` and **never loads a checkpoint** — `torch.load` appears **0 times** in that file. The ALS in the Hybrid loop has therefore been **randomly initialised**. Measured consequences:

* the state washes out exponentially across blind steps (mean pairwise distance **1.07 → 0.049** over 12 steps);
* no read-out recovered an encoded cell at **any** horizon (0/8 leave-one-out), with ridge, nearest-neighbour, and the ALS's own delivered multiclass decode;
* the ALS's own registered capability measured **at chance** (0.455–0.555 vs a 0.520 baseline) on the connectivity task — because the delivered base checkpoint is a **cue-task** model, and an untrained SSM has no persistent memory at all.

**The fix is on the Hybrid side and does not touch the ALS repository:** load the ALS's **delivered trained base checkpoint** (`results/base/seed_000/checkpoint.pt`, sha256 `75942ba1f6805375034ce956639eb4e8c0a7ac93941f2664eac898eb2ed1f483`), which the ALS's own contract points at via `DEFAULT_INSPECTION_CHECKPOINT`. It restores **exactly** — 0 missing keys, 0 unexpected keys — when built with the checkpoint's own config (`node_feature_dim=16`, `num_nodes=100`, `readout.pooling=attention`).

**The addressing matters.** The ALS was trained to carry a **cue identity** through blank delay steps, addressed through marker channels on a 100-node graph. Under its native protocol, a **location can occupy a cue slot**: with one cue prototype per location, location identity decodes at

| delay (blank steps) | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 |
|---|---|---|---|---|---|---|---|---|---|
| accuracy | 1.000 | 1.000 | 1.000 | 0.953 | 0.922 | 0.891 | 0.891 | 0.813 | 0.766 |

against a **0.125** baseline (n=64 instances). G3 selected the **longest horizon that still meets the frozen accuracy requirement: delay 6**.

**Consequence for V5:** the ALS *can* be a memory substrate for this task — but only with (a) the delivered trained checkpoint and (b) native cue addressing. Any implementation that addresses the ALS with a flat one-node feature vector will measure 0 and will wrongly conclude that ALS cannot carry information.

## 5. Deviations from the approved specification, and why

| Deviation | Reason | Assessment |
|---|---|---|
| The key and goal positions remain published in `objective()` | They are **task constraints** (where the key is, which door, where to deliver), not learned content. Withholding them makes the task *unsolvable* rather than memory-dependent — the V4 failure mode in a new disguise. The **resource** location, the one piece of learned content, is withheld from every channel. | **Justified and disclosed.** Recorded in `v5_task.py` and in the design. G1 checks the resource location specifically. |
| The encode fires on the **pick** event, not on "belief contains resource" | The pick is the unambiguous discovery moment — the agent cannot pick up a resource it has not physically reached. | **Justified.** |
| C5 was evaluated using the ALS's **native** cue protocol (100-node graph, marker channels) rather than a flat feature vector on one node | The ALS was *trained* in that protocol. A flat-vector address measures nothing (0/8 at every horizon). | **Justified** — and this is the finding of §4, not a convenience. |
| The G5 comparison uses the G4 **oracle** as the ALS arm's memory | G5 is a **gate**, and the oracle is the best possible memory; it isolates the *comparison's* discriminating power. It is a gate instrument only and never runs in an experimental arm. | **Justified**, and labelled in the code. |
| The C5 held-out check uses **instance** folds, not class folds | Holding out a class makes it undecodable by construction — the check would measure nothing. The ALS's own `ridge_decode_cv_multiclass` uses instance folds. | **Justified**; matches the ALS's own methodology. |

## 6. Findings for the owner (no action taken, no change made)

**F1 — The ALS adapter defect is a finding about the Hybrid, not about the ALS.** `load_real_als` never loading a checkpoint means **every prior Hybrid run used an untrained ALS**, including V3 and V4. This does not change any prior verdict (V4's arms were already inert, so no result depended on ALS capacity), but it **does** mean the V4 diagnosis's phrase "ALS was observationally inert" has a deeper cause than "the coordinator never reads it back": the substrate had no memory to read. *Reported, not fixed in V4, and not silently repaired.*

**F2 — The ALS has a finite, measurable memory horizon.** Location identity is perfect to delay 2, 0.953 at 3, 0.891 at 5–6, and ~0.77 at 8. G3 selected **delay 6**. The V5 protocol must therefore keep the **encode→read-back interval within that horizon**; a longer interval would silently degrade the read-back. This is a **new, preregisterable parameter** (`readback_delay`) that the design did not anticipate and that must be fixed before the freeze.

**F3 — G5's contrast was measured with an oracle, not with ALS.** The gates show the *task* discriminates a memory arm from a memoryless arm. Whether the **real ALS read-back** delivers that discrimination is what the experiment will test. The gates deliberately do not claim more.

**F4 — The perturbation budget and sensing radius are still unset.** `r_sense` and `recovery_step_budget` are parameters of `V5TaskEnv` with defaults (1, 40) that were adequate for the gates but are **not yet preregistered values**. They must be fixed before the freeze, and G2 must be re-run against the final values.

## 7. What is NOT done (deliberately)

* **No freeze.** `results/m1_stage3_v5/` contains only `gates.json`. The preregistration, seed manifest, validation report and frozen manifest do **not** exist yet.
* **No authorization record.** None has been created, and the agent must not create one.
* **No experimental execution.** No V5 unit has been run against an experimental seed. The gate runs used the **calibration** seeds 900–907, which are disjoint from the experimental seeds by construction (prereg §2b.3 R4).
* **No V1–V4 change**, no substrate change, no re-freeze of anything.

## 8. Recommended next steps, in order

1. **Fix the two unset parameters** (`readback_delay`, `r_sense`, `recovery_step_budget`) and **re-run the six gates** against them (F2, F4).
2. **Extend the preregistration** with the G3 selection outcome (C5 / CFG-TRAINED / delay 6) and the decoder + cue prototypes as pinned artifacts, and with F1–F4 as declared limitations.
3. **Write the V5 package** (`preregistration.json`, `seed_manifest.json`, `validation_report.json`) and the freezer, which must **refuse to freeze** while any gate is not `ok: true`.
4. **One consolidated review of the package** (not a micro-review).
5. **Freeze, then seek the owner's execution authorization** bound to the frozen hashes.
6. Only then: execution.

---

*Convention-vs-proven note: the gates prove **package consistency, task validity and read-back discriminability** on calibration seeds. They do **not** prove the runtime behaviour of the experimental arms, and they do **not** establish any ALS claim about SiR — that is what the experiment is for. M1 remains unqualified; SiR remains Level 1.*
