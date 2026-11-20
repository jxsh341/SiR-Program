# V5 PREREGISTRATION AND STATISTICAL ANALYSIS PLAN

**Protocol:** M1-STAGE3-V5 (proposed) · **Date:** 2026-11-15 · **Status:** PREREGISTRATION DRAFT — not frozen, not authorized for execution
**Parent design:** `docs/M1_STAGE3_V5_DESIGN.md` · **Interface spec:** `docs/M1_STAGE3_V5_STATE_INTERFACE_SPEC.md`
**Authority:** owner directive of 2026-11-15 authorizes *producing* this preregistration and analysis plan. Freezing and execution are separately gated and not authorized.

---

## 1. Purpose and the claim being tested

**Question.** Can an integrated cognitive system depend on information encoded in, and retrieved from, the ALS working memory to accomplish a task it cannot accomplish without that memory?

**Claim under test (causal chain).** Information encoded into ALS → information retrieved from ALS at the moment of use → the retrieved information materially determines the selected action → the environment's objectively verified outcome shows the task was completed.

**Not under test.** That ALS is a good general memory; that SiR is Level 2; that the result generalises beyond the seeded GridFetch family; anything about V4's verdict.

**Hypothesis H1.** In the memory-dependent task, the full system (A1) completes at a materially higher rate than each negative control (A2 ALS-off, A3 ALS-blanked-at-retrieval, A4 ALS-shuffled, A7 stateless).

**Hypothesis H2 (specificity).** A1 completes at a materially higher rate than A6 (Icarus-carried memory), i.e. the contribution is specific to the ALS channel rather than generic to any memory channel.

**Hypothesis H3 (necessity of perturbation).** A5 (no perturbation) completes at a rate at least as high as A1, establishing the unperturbed ceiling and confirming that recovery is attributable to the perturbation-and-memory path.

---

## 2. Preregistered protocol parameters (frozen before execution)

| Parameter | Value | Status |
|---|---|---|
| Protocol id / version | `M1-STAGE3-V5` / `5.0.0` | frozen |
| Grid | the frozen GridFetch geometry (8 × 6, `WALL_ROW_Y=3`, `DOOR_X=4`) | inherited, unchanged |
| Seeds | **8 per arm** (owner-approved 2026-11-15, superseding the n=5 draft), **seed-disjoint from V3 and V4**, allocated by a stated deterministic rule | **to be fixed in the seed manifest before freeze** |
| Arms | A1 `e2e-md`, A2 `e2e-md-als-off`, A3 `e2e-md-als-blanked`, A4 `e2e-md-als-shuffled`, A5 `e2e-md-no-perturbation`, A6 `e2e-md-icarus-only`, A7 `e2e-md-stateless` | frozen |
| Units | 7 arms × 8 seeds = **56** | frozen |
| `max_steps` | 200 (inherited) | frozen |
| `max_replans` | 3 (inherited) | frozen |
| `max_failures` | 3 (inherited) | frozen |
| Observation radius `r_sense` | **1** — owner-approved 2026-11-15 (the value used in the passing calibration gates) | **FROZEN** |
| Recovery step budget | **40** — owner-approved 2026-11-15 (the value used in the passing calibration gates) | **FROZEN** |
| Read-back delay `readback_delay` | **6** — owner-approved 2026-11-15; the longest ALS memory horizon meeting the frozen G3 accuracy requirement | **FROZEN** |
| ALS read-back quantity | **C5 under CFG-TRAINED** — the ALS's own delivered decode path over states captured with the delivered trained checkpoint, using the ALS's native cue addressing | **FROZEN (G3)** |
| Read-back threshold | **0.0** with a positive-margin requirement (the decoder must rank the true cell first) | **FROZEN (G3)** |
| Encode-time feature encoding | **to be fixed before freeze**; must carry the location token | pending |
| Perturbation schedule | P1-recoverable at the inherited interrupt point; P1-memory immediately after the resource is acquired and encoded | frozen |
| Shuffle pairing | the donor state for A4 is taken from a **different seed**, matched on step index, by a stated deterministic rule | frozen |
| Analysis α | two-sided 0.05 | frozen |
| Statistic | McNemar exact (paired by seed) for arm contrasts; Clopper–Pearson 95% CI per arm | frozen |
| Endpoint source | the recorded `endpoints` block only | frozen |

**Every "pending" cell is resolved before the freeze and recorded in `preregistration.json` + `seed_manifest.json`. A pending cell at freeze time is a refusal to freeze.**

### 2.0 Frozen parameters — owner-approved 2026-11-15

| Parameter | Frozen value | Why |
|---|---:|---|
| `readback_delay` | **6** | The encode→retrieval interval is an **explicit experimental condition**. The ALS's measured operating horizon is 1.000 (delay 0–2), 0.953 (3), 0.891 (5–6) against a 0.125 baseline; delay 6 is the longest horizon satisfying the frozen accuracy requirement. The experiment must not test ALS memory beyond its demonstrated horizon. |
| `r_sense` | **1** | The value used in the passing calibration gates. Changing it would introduce a new condition without a demonstrated need. |
| `recovery_step_budget` | **40** | The value used in the passing calibration gates. Changing it would introduce a new condition without a demonstrated need. |

**Enforcement (owner condition).** The runner MUST receive these three values explicitly and MUST **refuse a missing or different value** rather than silently falling back to a default — a default that silently differs from the frozen value is how a frozen protocol stops meaning what it says. The single source of truth is `src/m1/v5_parameters.py` (`FROZEN_PARAMETERS`, `FROZEN_READBACK`); `require_frozen_parameters()` raises `ParameterMismatch` on any mismatch, and neither the runner nor the gate runner catches it.

**F1 retained as a documented historical finding (owner instruction).** The discovery that previous Hybrid runs used an **untrained** ALS checkpoint (the frozen `load_real_als` never loads one) is scientifically important and must be retained: it does **not** invalidate any historical result, but it **must** prevent those results from being interpreted as tests of trained ALS memory. It is recorded in `docs/M1_STAGE3_V5_IMPLEMENTATION_REVIEW.md` §4 and F1, and it is carried into V5's declared limitations (§7.9).

---

## 2a. Owner decisions (2026-11-15) — recorded

| # | Decision | Outcome | Consequence for this document |
|---|---|---|---|
| Q1 | Seed count | **n = 8** per arm | 56 units; decision rule is two-sided p <= 0.05 with b >= 6 of 8 (§5.2) |
| Q2 | Arm set | **Retain A6** | 7 arms confirmed; C5 contrast retained |
| Q3 | Perturbation pairing | **Keep combined A1** | no A1a/A1b split; attribution via A5 + the `perturbations` trace |
| Q4 | Read-back quantity | **Let G3 select from a frozen list** | §2b freezes the list, the measurement definitions, the separation/stability requirements and the tie-break order |
| Q5 | Scope vs M1 | **Keep separate** | criterion E excluded; V5 claims nothing about cross-process recovery |
| Q6 | A6 interpretation | **Narrow** | §7 limitation added: an ALS-vs-Icarus difference does not establish general ALS superiority |

## 2b. G3 candidate list and selection rule — FROZEN BEFORE CALIBRATION

This subsection is the owner-mandated artefact for Q4. It is frozen **before** the calibration seeds are touched, and it cannot be amended after G3 runs.

### 2b.1 Candidate read-back quantities (the complete list — no others may be added)

| ID | Candidate | Definition | What it must deliver |
|---|---|---|---|
| **C1** | `state_norm_anomaly` | absolute difference between `inspect_state()["live_state"]["norm"]` and `baseline_norm`, baseline = the per-seed median norm over the calibration pre-perturbation steps | a **presence/anomaly** score; cannot name a location |
| **C2** | `digest_stability` | Hamming/L2 distance between `live_digest()` at read-back and the digest captured at encode | a **state-identity** score; cannot name a location |
| **C3** | `probe_norm_anomaly` | absolute difference between `probe(features)["norm"]` and `baseline_probe_norm` | a **counterfactual-response** score; cannot name a location |
| **C4** | `ridge_state_to_cell` | ridge regression from the flattened ALS state vector to the (x, y) of the encoded cell, fitted on calibration seeds only; margin = distance to the runner-up cell | **a location** |
| **C5** | `als_delivered_decode` | the ALS's **own delivered** decode path (`state_content.ridge_decode_cv_multiclass` / `inspection_state` decode) over states captured with the ALS's **trained** delivered checkpoint | **a location**, using the ALS's own registered decode methodology |

**Ordering is the tie-break order: C1 -> C2 -> C3 -> C4 -> C5.** C4 and C5 are the only candidates that can name a location; a location is **required** by INT-V5-08 step 3, so a candidate that cannot name a location is eligible only as an auxiliary presence signal and **cannot** be selected as the primary read-back. If C4/C5 both qualify, **C4 wins** (tie-break order).

### 2b.2 Configuration under test (also frozen)

The ALS instantiation under test is part of the candidate's identity. Two configurations are evaluated, and **each candidate is evaluated in both**:

- **CFG-RND** — the ALS as the Hybrid adapter currently builds it: `load_real_als(...)` with `torch.manual_seed`, **no checkpoint loaded**. (Characterisation on 2026-11-15: the state washes out — mean pairwise distance 1.07 -> 0.049 over 12 blind steps — and no read-out recovered the cell at any horizon, 0/8 leave-one-out.)
- **CFG-TRAINED** — the ALS's **delivered trained base checkpoint** (`results/base/seed_000/checkpoint.pt`, node_feature_dim 16, num_nodes 100, `model_state` loadable with 0 missing keys), loaded **by the Hybrid side**. This does **not** modify the ALS repository: it uses the checkpoint the ALS's own contract delivers and points at via `DEFAULT_INSPECTION_CHECKPOINT`.

A candidate qualifies **only if** it qualifies under at least one configuration, and the qualifying configuration is recorded.

### 2b.3 Eligibility requirements (all must hold)

- **R1 (discriminability).** On calibration seeds, the candidate separates the **intact** condition from **blanked** and from **shuffled**: intact-vs-blanked and intact-vs-shuffled separation each >= the minimum separation requirement, and the candidate must **not** score equally across all three conditions (the V4 failure: presence is not content).
- **R2 (stability).** The candidate's decision must be **stable across calibration seeds**: the same threshold, chosen on the calibration set, classifies every calibration seed correctly under leave-one-calibration-seed-out (no seed-dependent threshold fitting).
- **R3 (location-naming).** If the candidate is to be the **primary** read-back, it must name the encoded cell with **>= 7/8** correct on calibration seeds under leave-one-out, and its margin must be **positive** for the true cell in >= 7/8 cases.
- **R4 (no experimental-seed access).** Selection uses **calibration seeds only**. The experimental seeds are not touched until the selected candidate, its configuration and its threshold are written into `results/m1_stage3_v5/gates.json` and hashed.

### 2b.4 Minimum separation requirement (frozen)

For C1-C3 (scalar scores): the intact-vs-control difference, pooled over calibration seeds, must be >= **3.0 pooled standard deviations** of the within-condition spread, and the sign of the difference must be consistent across >= 7/8 calibration seeds.

For C4-C5 (location-naming): R3 applies directly, and additionally the decoded cell must differ from the shuffled-donor cell in >= 7/8 cases (content specificity, not mere presence).

### 2b.5 Tie-break order and failure

Evaluate candidates in the order **C1 -> C2 -> C3 -> C4 -> C5**; within a candidate, evaluate configurations in the order **CFG-TRAINED -> CFG-RND** (a trained substrate is preferred over an untrained one at equal qualification). The **first** candidate satisfying **all** of R1-R4 is selected, and its identity, configuration, threshold and measurement values are frozen into `gates.json` **before** any experimental seed is accessed.

**If no candidate qualifies, G3 FAILS.** The result is recorded as a finding: *the delivered ALS interface, as configured, cannot support a location-naming read-back that distinguishes the memory conditions.* The protocol then does **not** proceed to the experiment. The candidate list is **not** re-specified after G3 runs, and no metric is chosen after seeing experimental outcomes.

## 3. Conditions, arms and manipulations (recap of the executable form)

| Arm | ALS constructed | ALS state at retrieval | Memory channel | Perturbation |
|---|---|---|---|---|
| A1 | yes | intact | ALS | P1-recoverable + P1-memory |
| A2 | **no** | n/a | none | same |
| A3 | yes | **blanked** (state replaced with a content-free state) | ALS (destroyed at use) | same |
| A4 | yes | **shuffled** (donor state from another seed) | ALS (corrupted) | same |
| A5 | yes | intact | ALS | **none** |
| A6 | no | n/a | Icarus | same |
| A7 | no | n/a | none | same |

All arms share the identical task, seeds, scoring code and endpoint definitions. The arm is the **only** difference.

---

## 4. Endpoints

### 4.1 Primary endpoint — memory-dependent completion (`md_complete`)

All four must hold, derived **only** from the recorded `endpoints` block:

1. `complete_after_perturbation` — the objective completed **after** the P1-memory perturbation fired;
2. `memory_readback_used` — the ALS read-back materially determined the chosen action (journal evidence: `readback_source="als"`, a non-null `readback_digest`, and the read-back's `margin ≥ 0`);
3. `recovered_after_perturbation` — the plan changed in response to the perturbation;
4. `evidence_valid` — `journal_chain_valid == True` and no error events.

**Scoring direction differs by arm, and is fixed in advance:**
- A1, A5: `md_complete == True` is the **desired** outcome.
- A2, A3, A4, A6, A7: `md_complete == True` is an **undesired** outcome (these arms must fail the memory-dependent endpoint). A6 is special: it is undesired *for the ALS-specific claim* but is the arm that establishes the task is solvable with a different memory channel; its completion is reported, not penalised.

### 4.2 Honest-failure endpoint

`reported_failure == True` **with** a `stopped_reason` in the preregistered set is a **scored success** for the arms that are supposed to fail, and a **scored failure** for A1. Preregistered `stopped_reason` vocabulary:

```
GOAL_UNREACHABLE:resource_unknown
GOAL_UNREACHABLE:resource_unreachable
GOAL_UNREACHABLE:key_unreachable
GOAL_UNREACHABLE:door_unreachable
GOAL_UNREACHABLE:no_key_for_door
failure_budget_exhausted:<CODE>
replan_budget_exhausted
recovery_budget_exhausted
no_action_available
```

A failure with a `stopped_reason` **outside** this vocabulary is a **protocol defect**, not a scientific failure: the unit is scored as a failure of its arm's criterion **and** the defect is reported separately.

### 4.3 Secondary endpoints (recorded and reported; **not** gating)

steps to completion · replans · number of failed picks · read-back value, margin and threshold at each decision · steps from P1-memory to completion or failure · ALS state-norm trajectory · perturbation fire times.

---

## 5. Analysis plan

### 5.1 Per-arm reporting

For each arm: completion count / n, **Clopper–Pearson 95% CI** (one CI per arm, **no pooling across arms**), and the full distribution of `stopped_reason`.

### 5.2 Primary contrasts — McNemar exact, paired by seed

Because arms share seeds, each contrast is paired. For contrast (X, Y) with n = 8 seeds:

| | Y completes | Y fails |
|---|---|---|
| **X completes** | concordant success | **b** (discordant, X better) |
| **X fails** | **c** (discordant, Y better) | concordant failure |

McNemar exact two-sided p is computed from `b` and `c`; the discordant counts are always reported alongside the p-value.

**Preregistered contrasts:**
- **C1** A1 vs A2 (ALS-off) — tests H1
- **C2** A1 vs A3 (ALS blanked at retrieval) — tests H1, isolates "encoded" from "used"
- **C3** A1 vs A4 (ALS shuffled) — tests H1, isolates content from presence
- **C4** A1 vs A7 (stateless) — tests H1
- **C5** A1 vs A6 (Icarus-carried) — tests H2, substrate specificity
- **C6** A1 vs A5 (no perturbation) — tests H3, the ceiling

**Decision rule, fixed in advance:**
- H1 is **supported** if C1, C2, C3 and C4 each have **b ≥ 6** (at least 6 of 8 seeds discordant in A1's favour) and each **two-sided p ≤ 0.05** — the conventional threshold, now attainable at n = 8 (minimum attainable two-sided p = 0.0078125 when b = 8, c = 0; b = 6, c = 0 gives p = 0.03125).
- H1 is **refuted** if C2 or C3 shows b ≤ 2 (the read-back is not load-bearing, or the system is insensitive to memory content).
- H2 is **supported** if C5 shows b ≥ 6 and two-sided p ≤ 0.05.
- H3 is **supported** if A5's completion rate is ≥ A1's.

**Declared power limitation (owner qualification, 2026-11-15).** n = 8 per arm raises the minimum attainable two-sided p from 0.0625 to 0.0078125 and permits a conventional two-sided α = 0.05 decision rule. **This strengthens the evidence for the proposed mechanism; it does not guarantee adequate power for every plausible effect size.** A true effect present in fewer than 6 of 8 seeds will not reach significance, so a null result at n = 8 remains consistent with a small effect. V5 is therefore a **mechanism-establishing** experiment, not a powered efficacy trial, and no result may be reported as an effect-size estimate. **No post-hoc increase in n, no post-hoc exclusion of discordant seeds, no post-hoc change of the decision rule.**

### 5.3 Hard analysis rules (frozen)

1. Judge **only** against the preregistered endpoints. Never against a count of successful units, and never against the unit status.
2. **Missing artefact = failed condition, never imputed.** A unit with incomplete recorded evidence counts as a failure of its arm's criterion.
3. **Incomplete reps excluded with a reason, never replaced.**
4. **No pooling across criteria; one CI per criterion.**
5. The verdict is derived from the recorded `endpoints` block; the structural-gate caveat travels with the report.
6. V4 evidence is **not** pooled into V5; no V4 unit is re-run.
7. The verdict script must be **frozen and pinned before execution** (the V4 F2 lesson) so the verdict cannot be produced by an unpinned ad-hoc script.
8. Every reported number traces to a recorded artifact; the analysis reads the raw ledger, not a derived view.

---

## 6. Pre-execution gates (blocking, executable)

Detailed in `docs/M1_STAGE3_V5_DESIGN.md` §5; each produces a machine-readable result in `results/m1_stage3_v5/gates.json`.

| Gate | Pass condition | Failure consequence |
|---|---|---|
| **G1 leak closure** | No hidden coordinate reachable from the cognitive system by any interface | **Block.** Redesign the task. |
| **G2 memory necessity** | A memoryless run cannot complete within the recovery budget | **Block.** The task is not memory-dependent. |
| **G3 ALS read-back discriminability** | Run the **frozen candidate list** (§2b) on the **calibration seeds only** under the **frozen selection rule** | **Block.** P2 is not implementable as designed; report the measurement. The list is not re-specified after G3 runs. |
| **G4 perturbation satisfiability** | The post-perturbation state is satisfiable by some policy (reachable-action enumeration finds a completion path) | **Block.** An impossible task measures nothing — the exact V4 failure. |
| **G5 control discrimination** | A1 and each negative control produce different trajectories; no comparison is a score inversion | **Block.** Redesign the arms. |
| **G6 evidence fidelity** | `stopped_reason`, `journal_entries`, `readback_trace`, `perturbations`, `memory_manipulation`, `recovery_steps` present for every arm | **Block.** Fix before execution. |

**Gate status: MANDATORY (owner directive, 2026-11-15).** G1–G6 are **executable blocking conditions, not documentation**. A failed gate **means no progression to the experiment** — no freeze, no review, no authorization, no execution. Gates cannot be waived, deferred, annotated, or overridden by convenience, cost, schedule, or by a partially successful earlier gate. Each gate's result is recorded machine-readably in `results/m1_stage3_v5/gates.json` with its id, verdict, evidence and the artifact it rests on; the freezer **refuses to freeze** if any gate is not `ok: true`. The purpose is to catch invalid experimental designs **before** spending hours executing them.

**G4 and G2 are the gates that would have caught V4's 1/5.** They are why this protocol is credible: the failure mode that produced V4's result is now an explicit, executable, blocking precondition rather than a post-hoc discovery.

---

## 7. Declared limitations (frozen with the protocol)

1. **Power.** n = 8 per arm (owner-approved 2026-11-15). The minimum attainable two-sided p is 0.0078125 and the primary criterion uses a conventional two-sided α = 0.05 (b ≥ 6 of 8 discordant pairs). **This supports stronger evidence of the mechanism, not guaranteed power for every plausible effect size** — a true effect present in fewer than 6 of 8 seeds will not reach significance, and a null result at n = 8 remains consistent with a small effect. This protocol establishes a **mechanism**, not an effect size.
2. **Task scope.** One seeded GridFetch family with one memory content type (a location token). No claim of generalisation beyond it.
3. **Substrate boundary.** The ALS read-back quantity is a single scalar; it is not a general-purpose readout. The ALS's own contract reports `planner_state` as unsupported and V5 does not simulate it.
4. **ALS repository independence.** V5 changes nothing in the ALS or Icarus repositories; if the ALS's read-back cannot support the required discrimination, G3 blocks the experiment and that is a reportable finding, not a licence to modify the substrate.
5. **A6 is interpreted narrowly (owner condition, 2026-11-15).** A difference between the ALS-carried (A1) and Icarus-carried (A6) arms can help distinguish an ALS-specific contribution from a cross-substrate memory explanation. It does **not** establish that ALS is generally superior to other memory substrates: the comparison is bounded by this task, this implementation and these conditions, and a non-significant A1-vs-A6 contrast is **not** evidence that the substrates are equivalent.
6. **M1 remains unqualified regardless of V5's outcome.** V5 addresses one Level-2 element (an integrated memory contribution to end-to-end task execution). General reasoning, persistent memory beyond the coordinator journal, and replicated acquisition remain unaddressed.
7. **No reinterpretation of V4.** V4's scientific and governance conclusions stand as recorded; V5's outcome may not be used to revise them.
8. **F1 (historical finding, retained).** Previous Hybrid runs used an **untrained** ALS checkpoint, because the frozen `load_real_als` never loads one. Their results are **not invalidated** — but they must **not** be interpreted as tests of trained ALS memory, and no prior result may be re-read as evidence about the ALS's memory capability. V5 is the first experiment to use the ALS's delivered trained checkpoint.
9. **The ALS's delivered capability is bounded by its own contract.** The ALS is a cue-conditioned working-memory substrate whose delivered trained checkpoint was trained on the ALS's own cue task. V5 does not assume the ALS can carry an arbitrary spatial code; G3 (§2b) tests whether it can, and a G3 failure is a reportable finding about the substrate, not a protocol defect to be engineered around.

---

## 8. Authorization sequence (not yet begun)

1. Gate execution → `gates.json` (all must pass).
2. Resolve every "pending" parameter; write `preregistration.json` + `seed_manifest.json` + `validation_report.json`.
3. Freeze → `FROZEN_PROTOCOL_MANIFEST.json`; `execution_authorized: false`.
4. Independent read-only review (one consolidated review; no micro-reviews).
5. Human execution authorization bound to the frozen hashes.
6. Executability probe, then execution.

No step is authorized by this document.
