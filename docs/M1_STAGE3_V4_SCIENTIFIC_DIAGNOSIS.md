# V4 PRIMARY-ARM RESULT — SCIENTIFIC DIAGNOSIS

**Protocol:** M1-STAGE3-V4 · **Date:** 2026-11-15 · **Scope:** read-only diagnosis of the V4 e2e primary arm's 1/5 result
**Status:** DIAGNOSIS COMPLETE · **Governance:** the V4 integrity incident is closed separately (`audit/v4_integrity_incident_preserved/V4_INTEGRITY_INCIDENT_REPORT.md`). This document does not reopen it.
**Verdict:** M1 REMAINS NOT QUALIFIED. SiR REMAINS Level 1. The 1/5 is now **explained**, and it is **not** a cognitive failure.

---

## 1. Headline

The V4 primary arm's 1/5 is **not** a finding about the cognitive system. It is the deterministic consequence of a **protocol-injected unsatisfiable state**, plus a second finding that is more consequential for the Level-2 objective:

1. **The 1/5 is caused by the perturbation probe, not by the agent.** The probe `perturb_lose_key` destroys the key *irreversibly*. After it fires, the task is **unsatisfiable by any policy** — the key tile no longer exists in the world. The coordinator correctly re-plans toward the key, correctly attempts the pick, correctly receives `NOTHING_TO_PICK`, and correctly exhausts its 3-strike failure budget and reports failure. **The agent is behaving correctly; the task is impossible.** The one seed that succeeded (`e2e-seed201`) is the one seed whose key was still un-acquired when the interrupt fired, so its perturbation never triggered.

2. **ALS is observationally inert in the task loop.** Enabling or disabling ALS produces **byte-identical trajectories on all five seeds**. ALS state is written and recorded but never read back for a decision: `current_goal` comes from the planner, `resource_position` comes from the objective or Icarus, and the action comes from the plan. **The V4 "integrated" run does not exercise ALS coupling at all.** This is a deeper problem than the 1/5, because it means the E2E criterion could not have been demonstrated even had the task been satisfiable.

**Consequence for the research programme:** the blocker is now known, cheap to fix, and **no further infrastructure review is needed** to identify it. The next step is one small protocol change plus one experiment that can actually discriminate.

---

## 2. How the diagnosis was established

**Method: a read-only deterministic replay probe with fake adapters.** No substrate was loaded, no acquisition ran, no ALS or Icarus repository was touched, and nothing was written into the repository. The probe replays the *frozen* coordinator, environment, planner and scenario code (`src/m1/coordinator.py`, `src/m1/environment.py`, `src/m1/planner.py`, `src/m1/scenario.py`, `src/m1/stage3_matrix_v2.py`) with the *frozen* V4 seeds and scenario rules, substituting fake adapters only for the decision-relevant interface the coordinator consults.

**Validation: the replay reproduces the recorded V4 evidence exactly.** For all five e2e seeds, the replay matches the ledger on every compared field — `objective_complete`, `reported_failure`, `steps`, `replans`, `n_obstacle_injections`, `n_perturbations`, `plan_changed`, `obstacle_cell`:

| unit | replay steps / complete / failure | recorded | match |
|---|---|---|---|
| `e2e-seed200` | 8 / False / True | 8 / False / True | ✅ |
| `e2e-seed201` | 20 / True / False | 20 / True / False | ✅ |
| `e2e-seed202` | 7 / False / True | 7 / False / True | ✅ |
| `e2e-seed203` | 5 / False / True | 5 / False / True | ✅ |
| `e2e-seed204` | 7 / False / True | 7 / False / True | ✅ |

This is a **convention-vs-proven** distinction worth stating plainly: the probe proves the *task dynamics* are the cause, because the recorded ledger values are reproduced bit-for-bit from the frozen code. It does **not** re-run the experiment and adds no new substrate evidence. The V4 execution evidence remains the only substrate evidence, and it is unmodified.

Probe scripts (read-only, outside the repo): `C:/Users/user/AppData/Local/hermes/cache/scratch/v4_e2e_replay_probe.py`, `.../v4_e2e_mechanism_probe.py`.

---

## 3. Root cause #1 — the perturbation destroys the key, making the task unsatisfiable

### 3.1 The mechanism, in code

Three frozen facts combine:

| location | code | effect |
|---|---|---|
| `src/m1/environment.py:290-295` | `_pick()` on the KEY cell → `self.grid[y][x] = FLOOR` | the KEY tile is **removed from the world** when picked up |
| `src/m1/environment.py:371-377` | `perturb_lose_key()` → `self.inventory.remove("key")` | the key is removed from the **inventory** and **not returned to the grid** |
| `src/m1/stage3_matrix_v2.py:817-821` | perturb fires once, when `"key" in env.inventory` | the probe fires only *after* the key was already picked |

So the perturbation does not "move" the key or "hide" it — it **deletes it from the entire world state**. After it fires there is no key tile, no key in inventory, and no way to produce one.

### 3.2 Why the agent then fails, correctly

The dependency chain is absolute (`src/m1/planner.py:128-134`): with no key in inventory and the door closed, `current_goal` returns `GOAL_KEY` and can return nothing else. The key's position is still known (`active_objective["acquire_key"]["at"]`), so the coordinator plans to walk there and pick. The cell now reads `FLOOR`, so `_pick()` returns `NOTHING_TO_PICK` — forever. Three consecutive failures trip `max_failures = 3` (`coordinator.py:40-41, 556-559`), producing `failure_budget_exhausted:NOTHING_TO_PICK` → `report_failure`.

**The replay's per-seed instrumentation confirms this exactly:**

| unit | key cell | key picked in phase 1? | perturbation fired? | grid at key cell after | stop reason |
|---|---|---|---|---|---|
| `e2e-seed200` | [3, 2] | yes | **1** | `.` (FLOOR — destroyed) | `failure_budget_exhausted:NOTHING_TO_PICK` |
| `e2e-seed201` | [7, 1] | **no** | **0** | `K` (KEY — intact) | *(none — task completed)* |
| `e2e-seed202` | [2, 2] | yes | **1** | `.` (destroyed) | `failure_budget_exhausted:NOTHING_TO_PICK` |
| `e2e-seed203` | [1, 1] | yes | **1** | `.` (destroyed) | `failure_budget_exhausted:NOTHING_TO_PICK` |
| `e2e-seed204` | [3, 1] | yes | **1** | `.` (destroyed) | `failure_budget_exhausted:NOTHING_TO_PICK` |

The correspondence is exact: **the perturbation fired in the four failing seeds and did not fire in the one passing seed.** `e2e-seed201`'s key sits at [7, 1] — out of reach within the 6-step interrupt window — so its key was still on the board, its perturbation never triggered, and the task ran to completion (20 steps, obstacle injected at [3, 4], replan, delivery).

### 3.3 The post-perturbation state is unsatisfiable by ANY policy

The probe enumerated every action at the post-perturbation state of `e2e-seed203`:

| action | result |
|---|---|
| `pick` | `NOTHING_TO_PICK` — no key tile exists |
| `use_key` | `NOT_AT_DOOR` |
| `deliver` | `NOT_AT_GOAL` (and nothing to deliver) |
| `move_north` / `move_west` | `BLOCKED` |
| `move_south` / `move_east` / `sense` | succeed, but none can restore the key |

**No policy, however intelligent, can complete the task after the perturbation.** The state is not "hard" — it is unsatisfiable. The restore path is *not* at fault: the snapshot faithfully preserves the world state, including the destruction (`snapshot.ground_truth.grid[key] == '.'`). There is nothing left to restore.

### 3.4 What this means for the 1/5 number

The V4 report's framing — *"the restore works, but the continued task usually does not"* — is correct as an observation and misleading as a diagnosis. The corrected reading:

> The 1/5 measures **whether the protocol's perturbation probe fired before the interrupt**, i.e. a property of the seeded key layout relative to a 6-step window. It does **not** measure cognitive capability, integration quality, or memory performance.

The `e2e` arm therefore measured **the wrong thing**. It was designed to test "can the system recover a plan after its assumptions are invalidated" (`plan_changed_after_perturbation`), but the probe it used removes the very thing recovery would require. A system that *did* "recover" would have to hallucinate a key that does not exist.

---

## 4. Root cause #2 — ALS is observationally inert (the more consequential finding)

The probe re-ran every seed with ALS enabled and disabled, holding everything else fixed:

| unit | ALS on | ALS off | identical? |
|---|---|---|---|
| `e2e-seed200` | steps 6, failure False, pert 1 | steps 6, failure False, pert 1 | ✅ |
| `e2e-seed201` | steps 6, failure False, pert 0 | steps 6, failure False, pert 0 | ✅ |
| `e2e-seed202` | steps 7, failure True, pert 1 | steps 7, failure True, pert 1 | ✅ |
| `e2e-seed203` | steps 5, failure True, pert 1 | steps 5, failure True, pert 1 | ✅ |
| `e2e-seed204` | steps 7, failure True, pert 1 | steps 7, failure True, pert 1 | ✅ |

**All five: byte-identical.** In the frozen coordinator, ALS is written to and recorded but never read back to make a decision:

- `als_step(features)` is called every step (`coordinator.py:251-260`) — write-only.
- `self.state.working_memory` is set to `{"als_state_ref": "opaque-handle", ...}` (`coordinator.py:261-265`) — a handle, never dereferenced.
- `current_goal` is `planner.current_goal(position, inventory, door_open, resource_position, goal_position)` (`coordinator.py:185-191`) — no ALS term.
- `resource_position` reads the objective or the **associative memory** (Icarus) — no ALS term (`coordinator.py:96-122`).
- The action comes from the plan; the only ALS read-backs are `live_query` inspection calls used purely to record what ALS says about itself.

**Therefore the V4 E2E arm could not have demonstrated the unified loop even if every seed had completed.** It ran the *Icarus* integration path twice, and labelled one of the runs "integrated". The E2E criterion (`end_to_end` in the V4 preregistration: *"with the ALS working state and the Icarus association both in the loop"*, *"the full system beats ALS-only, Icarus-only and stateless"*) is **not reachable by the current code** — the full system and the Icarus-only system are the same system.

This also explains the recorded comparison-arm pattern exactly, and confirms it is **not** a discriminating control: `e2e-icarus-only` recorded **byte-identical episode trajectories** to `e2e` on all five seeds (verified from the ledger: same `steps`, `objective_complete`, `reported_failure`, `replans`, `n_obstacle_injections`, `n_perturbations`, `plan_changed`, `obstacle_cell`). The comparison arm "passes" 4/5 and "fails" 1/5 only because it is scored with the *inverted* rule `ok = not endpoints["complete"]` (`stage3_matrix_v2.py:1198-1200`) — i.e. the arm succeeds when the task fails. **It is the same trajectory, scored backwards.** `e2e-icarus-only-seed201` is FAILED precisely because it *completed* the task — the mirror image of the primary arm.

---

## 5. What is now established, and what is not

**Established by this diagnosis (read-only, probe-verified against the frozen code):**
- The four primary-arm failures are `failure_budget_exhausted:NOTHING_TO_PICK` following an irreversible key deletion by the protocol's own perturbation probe.
- The one primary-arm success is the one seed whose perturbation never fired.
- The post-perturbation state is unsatisfiable by any policy.
- ALS does not influence action selection in the frozen coordinator; the "integrated" and "Icarus-only" arms are behaviourally identical.
- The comparison arm's pass/fail is a score inversion of the primary arm's, not an independent control.

**Not established, and explicitly out of scope here:**
- Nothing about ALS's *capacity* to contribute to a decision — the probe only shows the current coordinator does not read it back. Whether ALS *could* carry usable decision-relevant signal is an open research question, and the ALS repo is a read-only dependency.
- Nothing about memory performance: retrieval was 80–91 Hz against a 41.5 Hz threshold on all five seeds, with real non-degenerate footprints. **Memory is not the problem.**
- Nothing that reopens the incident, the V4 evidence, or V3's verdicts.

---

## 6. Recommendation — the smallest meaningful next experiment

**Design principle: fix the two protocol defects that made V4 uninformative, then run one experiment that can discriminate.** No new infrastructure work, no new substrate work, no review cycle for reassurance.

### 6.1 Two required protocol changes (both in the Hybrid repo, both small)

**P1 — Make the perturbation recoverable, not destructive.**
`perturb_lose_key` must return the key to the world rather than annihilating it — e.g. re-write the `KEY` tile into `self.grid` at its recorded `key_pos` (and record the event). This is the minimal change that makes the probe measure what it was designed to measure: *can the system re-plan and recover when an assumption is invalidated?* Without it, the arm measures nothing but the seeded layout. It also removes the need to change the step window, which is a preregistered parameter.

**P2 — Give ALS a decision-relevant role, or demote the claim.**
Either (a) make the coordinator's goal selection or action choice read one ALS-derived quantity (e.g. ALS confidence over the current subgoal, gated by the ALS contract's own `availability`/`state_digest`), or (b) if that is judged out of scope, **restate the E2E claim honestly as an Icarus-integration claim** and stop calling the run "unified". This is a decision for the owner; §6.3 states it as the one open choice. Note that option (b) does not advance Level 2, so (a) is the recommendation if the Level-2 objective is retained.

**Also required — evidence fidelity:** the e2e arm does **not** persist `journal_entries` or `stopped_reason` (`stage3_matrix_v2.py:1176-1180` selects a fixed key list that omits both; the sibling `chain`/`obstacle` families do persist `journal_entries`). This diagnosis had to reconstruct `stopped_reason` by replaying the frozen code rather than reading it from the evidence. Persisting `stopped_reason` and the `journal_entries` for the e2e arm is a one-line-class change that makes the *next* incident diagnosable from evidence alone instead of by replay.

### 6.2 The experiment: **V5 — "integrated" E2E, task-satisfiable, with a discriminating control**

Smallest package that answers the question the programme actually needs answered:

- **Arms (4, × 5 seeds = 20 units):** `e2e` (ALS + Icarus), `e2e-icarus-only`, `e2e-als-only`, `e2e-stateless`. The ALS-only and stateless arms are carried forward from V3 by hash-verified citation where they did not touch the changed code; only the arms whose code path changed are re-run.
- **Task:** the same GridFetch dependency chain, with the **recoverable** perturbation and the obstacle, run across the in-process checkpoint/restore boundary.
- **Primary endpoint:** task completion after the recoverable perturbation, with a replan, on ≥4/5 seeds — derived from the recorded `endpoints` block, never from the unit status (the frozen F1 lesson: derive the verdict from the endpoints, and keep the structural-gate caveat attached).
- **Controls that must discriminate:** `e2e-icarus-only` must fail the *same* task in ≥4/5 seeds **for a stated reason** (not by score inversion), and `e2e` must beat it. If `e2e` and `e2e-icarus-only` again produce identical trajectories, the control is non-discriminating and the arm set must be redesigned — this is a **pre-registered, falsifiable check on the control itself**, which V4 lacked.
- **Fixed by preregistration:** the ALS read-back quantity and its threshold, the perturbation semantics, the endpoint set, and the statistic. No post-hoc adjustment.
- **Explicitly not in V5:** criterion E (the resume-twin defect is separate and still open — the `ModuleNotFoundError` import-path fault); V1/V2/V3 evidence; any change to ALS or Icarus repos.

### 6.3 The one decision that is the owner's

**Does ALS get a decision-relevant role in the coordinator (option a), or is the E2E claim restated as Icarus-only integration (option b)?**

- **(a) ALS in the loop** — one Hybrid-side change to read one ALS quantity into goal selection, plus a preregistered threshold. This is the only path that can support the Level-2 "unified" objective, and it is the recommendation. It requires confirming that the ALS contract exposes a usable signal (its own `availability`/`state_digest`/`probe` are available; `planner_state` is explicitly unsupported).
- **(b) Honest restatement** — relabel the arm, keep the claim at "Icarus integration with coordinator continuity", and treat Level 2 as blocked on an ALS-contribution question that becomes its own work package.

### 6.4 Cost

One protocol change set (P1 + P2 + evidence fidelity), one new freeze, one independent review, one authorization, 20 units. At V4's measured ~15 min/unit this is ~5 hours of execution. **No new substrate work is required** — the memory path is already characterised and performing (80–91 Hz retrieval, real footprints, guard-silent).

---

## 7. Closure

The V4 integrity incident is closed with its own report. This document closes the *scientific* diagnosis of the 1/5 result. The two conclusions remain separate:

- **Scientific:** V4's primary arm achieved 1/5; M1 remains unqualified. The 1/5 is now explained — a destructive perturbation probe plus an ALS-inert loop, not a capability ceiling.
- **Governance:** V4 executed against the authorized hashes; post-execution modification made the original frozen package only partially recoverable. Unaffected by this document.

**No further reconstruction, freezing, or integrity investigation is warranted absent a genuinely new contradiction.** The next step is the protocol fix and the V5 experiment described above, with §6.3 as the owner's decision.
