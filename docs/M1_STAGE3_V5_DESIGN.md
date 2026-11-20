# V5 DESIGN — MEMORY-DEPENDENT TASK, CAUSAL ALS CONTRIBUTION

**Protocol:** M1-STAGE3-V5 (proposed) · **Date:** 2026-11-15 · **Status:** DESIGN ONLY — not implemented, not frozen, not authorized for execution
**Authority:** owner directive of 2026-11-15 ("Commit to (a)… Make memory necessary, make its contribution measurable, and make failure informative"). This document defines the architecture, task design, conditions, controls and acceptance criteria. It does **not** authorize implementation, substrate modification, freezing, or execution.

**Relation to V4:** V4 remains closed and immutable. V5 is a **new protocol version**, not a continuation. V4's frozen package and its execution evidence are untouched by this design.

---

## 1. Why V5 exists

V4's primary arm scored 1/5. The scientific diagnosis (`docs/M1_STAGE3_V4_SCIENTIFIC_DIAGNOSIS.md`, independently re-verified 2026-11-15) established two root causes:

1. **The perturbation destroyed the key irrecoverably** (`environment.py:371-377` removes the key from inventory and never returns the KEY tile to the world; `_pick()` at `environment.py:290-292` had already erased the tile). The post-perturbation state is **unsatisfiable by any policy** — enumerated reachable actions give `pick → NOTHING_TO_PICK` forever. The agent was behaving correctly on an impossible task.
2. **ALS was observationally inert** — enabling/disabling ALS produced byte-identical trajectories on all five seeds. The "integrated" arm ran the Icarus path twice.

Root cause 2 is the deeper problem and it is **not** a coordinator-code defect. It is a **task-design** defect: the environment leaks the very information ALS is supposed to preserve.

### 1.1 The leakage (verified against the current source, 2026-11-15)

| Channel | Location | What it leaks |
|---|---|---|
| `objective()` | `environment.py:223-234` | Always publishes `acquire_key.at` (the key's cell), `open_door.at`, and `deliver.to` (the goal cell). Only `acquire_resource.at` is nulled by `reveal_resource_location=False`. |
| `known_grid()` | `environment.py:362-368` | Returns the **full** grid with only undiscovered *obstacles* masked. The `RESOURCE` tile (`"R"`, `environment.py:204`) is therefore visible in the planner's map at all times — including before the resource is ever encountered. |
| `resource_position` | `coordinator.py:95-122` | Falls back to the objective's `acquire_resource.at` first; only then to the associative memory. With `reveal=False` the objective value is `None`, so this path is honest — but the **planner's grid argument** (`coordinator.py:399`) still carries `"R"`. |
| `env.snapshot()` / `restore()` | `environment.py:415-440` | Round-trips `key_pos`, `resource_pos`, `goal_pos` and the full grid. This is the *scorer's* view and must stay, but it must not be reachable from the cognitive system. |

Consequence: a coordinator with **no working memory at all** can solve the task by reading `"R"` out of `known_grid()`. The V4 `e2e` arm therefore could not fail for lack of memory, and could not succeed *because* of memory. **The arm had no power to detect an ALS contribution even if one existed.**

This is why P2 must not be implemented as "put an ALS read-back into goal selection" (the superseded option (b) in the V4 diagnosis §6.3). Under the current task, an ALS gate would be a decorative threshold on a signal the system does not need. Option (a) is correct — but it is only meaningful **after** the leak is closed.

### 1.2 The probe that de-risks this design (read-only, scratch, no repo writes)

A read-only replay probe (`scratch/v5_design_probe.py`, run 2026-11-15) replayed the frozen V4 coordinator/environment/planner with the frozen V4 seeds under one change — `perturb_lose_key` returns the KEY tile to the world:

```
                         recorded V4        with recoverable perturbation
e2e-seed200              False/True   ->    True/False   (16 steps)
e2e-seed201              True/False  ->    True/False   (20 steps)
e2e-seed202              False/True   ->    True/False   (13 steps)
e2e-seed203              False/True   ->    True/False   (14 steps)
e2e-seed204              False/True   ->    True/False   (14 steps)
RECORDED V4 primary arm : 1/5 complete
WITH P1 (recoverable)   : 5/5 complete
```

The perturbation still fires in 4/5 seeds (`n_perturbations=1`), so this is **genuine recovery, not a bypass**: the agent loses the key, must re-plan to re-acquire it, and completes. It confirms the diagnosis's causal claim and confirms that a recoverable perturbation yields a **discriminating** task (0/5 → 5/5 across the intervention).

The same probe characterised the delivered ALS read-back on the exact feature streams the coordinator produces. The ALS state norm is **not flat** — per seed, `mean ≈ 5.78–6.15`, `sd = 0.42–0.60`, relative range 0.33–0.39, with a clear warm-up curve (first step ≈ 4.0–4.4, plateau ≈ 5.9–6.4). A preregisterable threshold therefore **exists in principle**. This is a necessary condition, not a sufficient one: §6 specifies the gate that must still be passed.

---

## 2. Design principle

> **Make memory necessary; then make its contribution measurable; then make failure informative.**

The task must be such that:
1. The system **discovers** a resource location through permitted interaction.
2. It **encodes** that information into ALS.
3. A perturbation **invalidates its immediate situation** and requires recovery.
4. It must **retrieve** the previously learned information.
5. It must **use** that information to select a valid action.
6. It must **complete** the task.

And the decisive property:

> **Remembering must change what the system can successfully do, not merely produce a different internal state.**

This is the "convention-vs-proven" boundary for V5: a non-flat ALS state is *not* evidence of memory function. Only a **causal** chain — encode → retrieve → decision → objectively verified outcome — is.

---

## 3. Task design (V5-MD — "Memory-Dependent GridFetch")

### 3.1 Environment changes (the leak closure)

**E1 — Objective publishes goals and constraints, not coordinates.**
`objective()` must not publish `acquire_key.at`, `acquire_resource.at`, or `deliver.to` as coordinates. It publishes the *dependency structure* only:

```json
{"kind": "resource_acquisition",
 "acquire_key": {"id": "key", "at": null},
 "open_door":  {"id": "door", "at": null, "key": "key"},
 "acquire_resource": {"id": "resource", "at": null},
 "deliver": {"item": "resource", "to": null}}
```

The door position is structural (a wall feature) and may remain published as a constraint — it is not the learned content. The key, resource and goal **cells** are withheld.

**E2 — The map is a belief, not the world.**
`known_grid()` currently returns the true grid minus undiscovered obstacles, so `"R"` is visible everywhere. V5 replaces it with a **belief map** built from what the agent has legitimately observed: static walls, the door, the goal *only once observed*, and cells visited/sensed. Undiscovered resource and key tiles render as unknown.

**E3 — Discovery is by permitted interaction.**
The agent may learn a cell's contents by *standing on it* (`pick` succeeds) or by an explicit sensing action. `sense` currently only logs (`environment.py:262-264`) and returns no content — V5 gives it an observation radius, so the agent can perceive its local neighbourhood without receiving global ground truth. The agent must physically travel to discover the resource.

**E4 — Ground truth stays with the scorer.**
`ground_truth()`, `state_hash()`, `snapshot()` and `restore()` retain the full world for **scoring and checkpointing only**. They must not be reachable from the coordinator's decision path. The checkpoint's `env` block is a *scoring* artifact; the restored cognitive system reads its belief state, not the scorer's map.

**E5 — No indirect channels.**
Resource/key/goal cells must not appear in planner inputs (`grid=`), in `debug metadata`, in `scenario` configuration, in the objective, or in any seed/scenario payload delivered to the cognitive system. A preflight check enumerates every interface that crosses the environment→coordinator boundary and asserts none carries a hidden coordinate.

### 3.2 What memory must carry

A single **location token** (the resource's cell), encoded in ALS's own feature space and recovered by the same ALS's read-back path. The system must be able to answer, after the perturbation:

> "Where is the resource?"

with the answer unavailable from the current observation, the belief map, the objective, or the planner inputs. **If the answer is available from any other channel, the arm is not memory-dependent and the protocol refuses to run** (§5, G4).

### 3.3 The perturbation (P1 — recoverable, and memory-relevant)

Two distinct perturbations, both **preregistered and seeded**:

- **P1-recoverable (primary):** the key is removed from the inventory **and the KEY tile is returned to the world at its recorded position**. The task remains satisfiable; recovery requires re-planning. *De-risked above: 0/5 → 5/5.*
- **P1-memory (the V5-specific perturbation):** after the agent has acquired the resource and encoded its location, the agent's *belief map is invalidated* for the resource cell (as if it had forgotten where it was) while the world is unchanged. Recovery now **requires** the memory read-back — re-sensing would take many steps and the recovery budget is bounded (§4.4), so brute-force re-discovery is not a viable substitute.

The second is the perturbation that makes V5's question sharp: it separates "the agent recovered" from "the agent remembered".

### 3.4 What the coordinator changes

**C1 — ALS read-back into the decision path.** The coordinator consults the ALS's read-back for the resource location at the point where it decides `GOAL_RESOURCE` and selects the target cell. The read-back quantity and its threshold are **frozen in the preregistration before any execution**.

**C2 — No read-back, no guess.** If the ALS read-back is unavailable, out of contract, or below threshold, the coordinator must **not** fall back to a leaked coordinate. It reports failure honestly (`GOAL_UNREACHABLE:resource_unknown`), which is the correct behaviour and is a scored endpoint, not a crash.

**C3 — Memory availability is a switch, not a code path.** Whether the ALS memory is *present*, *blanked at retrieval*, or *shuffled* is controlled by the condition, not by branching inside the decision code.

---

## 4. Conditions and controls

### 4.1 The arm set

All arms run the **same** task, the **same** seeds, the **same** perturbation schedule and the **same** scoring function. The only differences are the manipulations below.

| # | Arm | ALS | Memory at retrieval | Perturbation | Purpose |
|---|---|---|---|---|---|
| A1 | `e2e-md` (primary) | on | intact | P1-recoverable + P1-memory | Full system. Must complete. |
| A2 | `e2e-md-als-off` | **off** | n/a | same | **Negative control.** Without ALS there is no memory channel → must fail the memory-dependent endpoint. |
| A3 | `e2e-md-als-blanked` | on, state **blanked at retrieval** | **destroyed** | same | **Necessity control.** Memory was encoded but is gone at the moment of use → must fail. Distinguishes "encoding happened" from "memory was used". |
| A4 | `e2e-md-als-shuffled` | on, state **replaced by another seed's state** | **corrupted** | same | **Specificity control.** Memory is present and non-empty but contains the wrong content → must fail or degrade. Rules out "any non-empty state suffices". |
| A5 | `e2e-md-no-perturbation` | on | intact | **none** | **Task-validity control.** Establishes the unperturbed ceiling and confirms the perturbation is *necessary* for the recovery claim. A control, **not** evidence of recovery. |
| A6 | `e2e-md-icarus-only` | off, Icarus on | Icarus intact | same | **Cross-substrate control.** Icarus carries the location instead. Tests whether the effect is specific to ALS or generic to "any memory channel". |
| A7 | `e2e-md-stateless` | off | none | same | **Floor control.** No memory at all → must fail. |

A2/A3/A4/A7 are the owner's required negative controls. A5 is the owner's "perturbation removed" control. A6 is added because a cross-substrate control is what separates a *scientific* ALS claim from a *generic memory* claim.

### 4.2 Scoring (frozen before execution)

**Primary endpoint — memory-dependent completion.** All of:
1. `objective_complete == True` **after** the P1-memory perturbation (i.e. the perturbation fired before completion);
2. `memory_readback_used == True` — the ALS read-back materially determined the chosen action (recorded in the journal with the read-back value, the threshold, and the resulting action);
3. `recovered_after_perturbation == True` — the plan changed in response to the perturbation;
4. `journal_chain_valid == True`, `no_error_events == True`.

Derived **only** from the recorded `endpoints` block, never from the unit status (the frozen F1 lesson). The unit status remains an independent artifact.

**Secondary endpoints (recorded, reported, not gating):** steps to completion, replans, read-back value and margin over threshold, time from perturbation to recovery, number of failed picks, and ALS state-norm trajectory.

**Honest-failure endpoint:** `reported_failure == True` with `stopped_reason` in the preregistered set is a **scored success** for the negative controls (they are *supposed* to fail) and a **scored failure** for A1. Failure must be informative: every failure carries a preregistered `stopped_reason`.

### 4.3 Statistics (frozen before execution)

- **Primary:** per-arm completion proportion with **Clopper–Pearson 95% CI**, computed per arm, **no pooling across arms**.
- **Discrimination:** A1 vs each of A2/A3/A4/A7 — the arms are **paired by seed**, so the comparison is **McNemar's exact test** on discordant pairs (two-sided α = 0.05), reported with the discordant counts. A1 vs A6 likewise (specificity of substrate).
- **Missing artefact = failed condition, never imputed.** A unit whose recorded evidence is incomplete counts as a failure of its arm's criterion.
- **Incomplete reps excluded with a reason, never replaced.**
- **No pooling across criteria; one CI per criterion.**
- **n = 8 seeds per arm** (owner-approved 2026-11-15), seed-disjoint from V3/V4, giving 7 arms × 8 = **56 units**. At n = 8 the minimum attainable two-sided McNemar p is **0.0078125**, so the conventional two-sided α = 0.05 threshold applies (b ≥ 6 of 8 discordant pairs). **This strengthens evidence of the mechanism; it does not guarantee power for every plausible effect size** — an effect present in fewer than 6 of 8 seeds will not reach significance, so a null result remains consistent with a small effect. V5 is a *mechanism-establishing* experiment, not a powered efficacy trial.
- **V4 evidence is not pooled into V5** and V5 does not re-run any V4 unit.

### 4.4 Recovery budget

After the P1-memory perturbation, the number of steps available to recover is **bounded and preregistered** (`recovery_step_budget`). It is set so that exhaustive re-sensing of the reachable region **exceeds** the budget — otherwise memory would not be necessary and the arm would not be memory-dependent. The bound is computed from the environment's geometry and frozen in the preregistration. G4 (§5) verifies it.

---

## 5. Gates before the experiment may be built (executable, not documentary)

These are **pre-implementation gates**, each with an executable check. A gate that fails stops the work and produces a written finding — it does not get waived.

| Gate | Check | Pass condition | If it fails |
|---|---|---|---|
| **G1 — Leak closure** | Static + dynamic audit of every environment→coordinator interface | No hidden coordinate reachable from the cognitive system; the `resource_position` path resolves only via memory or honest failure | Stop; redesign the task. Do not proceed with a leaky task. |
| **G2 — Memory necessity** | Replay the task with **no** memory channel, using the full recovery budget | Memoryless run **cannot** complete within the budget | Stop; the task is not memory-dependent, so it cannot test memory. |
| **G3 — ALS signal usability** | Characterise the ALS read-back on the frozen seeds; measure separation between the perturbation moment and baseline | A preregistered threshold exists with the required separation (threshold fixed **before** the run) | Stop; ALS cannot carry the signal and P2 is not implementable as designed. Report the measurement. |
| **G4 — Perturbation satisfiability** | Replay with P1-recoverable **and** P1-memory | Post-perturbation state is **satisfiable by some policy** (enumerate reachable actions; at least one completion path exists) | Stop; a task that is impossible measures nothing — the exact V4 failure. |
| **G5 — Control discrimination** | Replay A1 vs A2/A3/A4 | The arms produce **different** trajectories; the comparison is not a score inversion | Stop; redesign the arms. (V4's inverted control is the precedent to avoid.) |
| **G6 — Evidence fidelity** | Inspect the recorded outcome schema | `stopped_reason` and `journal_entries` are persisted for **every** arm | Fix before execution; an undiagnosable failure is a failed condition. |

**Frozen parameters (owner-approved 2026-11-15):** `readback_delay = 6`, `r_sense = 1`, `recovery_step_budget = 40`. The runner refuses a missing or different value rather than silently defaulting; the single source of truth is `src/m1/v5_parameters.py`.

**Gate status: MANDATORY (owner directive, 2026-11-15).** G1–G6 are executable blocking conditions, not documentation that can be waived when an experiment becomes inconvenient. **A failed gate means no progression to the experiment** — no freeze, no review, no authorization, no execution. The freezer refuses to freeze while any gate is not `ok: true`; each gate's result is recorded machine-readably with its evidence.

**G4 and G2 are the gates that would have caught V4's 1/5.** They are the reason V5's design is credible: the failure mode that produced V4's result is now an explicit, executable, blocking precondition.

---

## 6. Causal chain (the claim V5 must earn)

V5's claim is a **causal chain**, and every link must be independently verifiable in the recorded evidence:

```
   encode                     retrieve                  decide                  outcome
ALS als_step  ──────►  ALS state ──────►  read-back  ──────►  action  ──────►  verified
(features incl.            (state norm,    (value vs              (target cell)     world state
 the location)              digest,         preregistered
                            availability)   threshold)
     │                            │              │                    │               │
  journal entry              journal entry  journal entry        journal entry    scorer
  (value, step)              (digest, step)  (value, margin,      (op, params,     (ground truth,
                                             decision taken)       step)            outcome)
```

**The preregistration must state, in advance:** the ALS read-back quantity, the threshold, the feature encoding used at encode time, the endpoint set, and the statistic. A claim that "the ALS contributed" requires: the read-back was used, the decision changed because of it, and the world state confirms the outcome.

**Falsifiable predictions, preregistered:**

| Prediction | Arm | Expected | If not observed |
|---|---|---|---|
| P1 | A1 | completes ≥4/5 | Memory is not sufficient → the mechanism is wrong; report. |
| P2 | A2, A7 | fails ≥4/5 | Memory is not necessary → the task leaks; report and re-audit (G1/G2). |
| P3 | A3 | fails ≥4/5 | The read-back is not load-bearing at retrieval → the causal chain is broken. |
| P4 | A4 | fails or degrades ≥1 seed | The system is insensitive to memory *content* → it is responding to state presence, not memory. |
| P5 | A5 | completes (ceiling established) | The unperturbed task is not solvable → a task-construction defect. |
| P6 | A1 vs A6 | differ | The effect is generic memory, not ALS-specific → restate the claim. |

---

## 7. What V5 does NOT claim

- V5 does **not** qualify M1. M1's criteria A–D rest on the immutable v2 evidence; criterion E (the resume-twin defect, `ModuleNotFoundError: No module named 'fly'`) remains **open and separate**; E2E is re-opened only under V5's own protocol.
- V5 does **not** achieve SiR Level 2 on its own. Level 2 additionally requires general reasoning, persistent memory beyond the coordinator journal, and replicated acquisition beyond the single characterised configuration (`docs/SIR_RESEARCH_DOSSIER_ROADMAP.md` §2, `docs/M1_STAGE3_POST_EXECUTION_DECISION_TREE.md` Branch 5). V5 targets **one** of those: an integrated memory contribution to end-to-end task execution.
- V5 does **not** modify or re-run V1–V4 evidence, and does **not** modify the ALS or Icarus repositories.
- V5 does **not** claim that a passing A1 generalises beyond the seeded GridFetch family.
- **No result in V5 may be used to reinterpret V4's 1/5.** V4's scientific and governance conclusions stand as recorded.

---

## 8. Relationship to the closed V4 incident

The V4 integrity incident is closed with its own report (`audit/v4_integrity_incident_preserved/V4_INTEGRITY_INCIDENT_REPORT.md`). V5 is a new package and will get its own freeze, independent review and authorization. **V5 does not modify, re-freeze or re-execute V4**, and V4's package identity remains exactly as recorded — the partially unrecoverable seed manifest and frozen manifest stay **explicitly unrecoverable** and are never reconstructed.
