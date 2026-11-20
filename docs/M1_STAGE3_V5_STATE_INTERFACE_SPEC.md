# V5 STATE AND INTERFACE CHANGES SPECIFICATION

**Protocol:** M1-STAGE3-V5 (proposed) · **Date:** 2026-11-15 · **Status:** SPECIFICATION ONLY — nothing here is implemented
**Parent design:** `docs/M1_STAGE3_V5_DESIGN.md`
**Authority:** owner directive of 2026-11-15 authorizes *writing* this specification. It does **not** authorize implementation, substrate modification, freezing, or execution.

---

## 0. Scope and the frozen-code rule

Everything below is expressed as **changes to be made**, against the current working tree at commit `ec136e1` plus the uncommitted R1 remediation (5 files, all matching their V4 pins — verified 2026-11-15).

**Rule F-1 (governing).** V5 introduces a **new protocol version** with its own package, freeze, review and authorization. It must not alter any V1–V4 evidence artifact. Under the protocol-version-upgrade rule, **any source change invalidates the freeze** — so V5's changes are made in the working tree *before* V5's freeze, and V5's freeze re-pins the changed files. V4's frozen package and its execution evidence remain **byte-identical and untouched**.

**Rule F-2 (file selection).** V5 must not modify files that V3's frozen manifest pins at the *pre-R1* bytes, because that would break the v3 freeze-check's intended fail-closed signal a second time. Concretely, V5's changes are placed in **new modules** wherever the frozen surface allows:

| Concern | Preferred placement | Rationale |
|---|---|---|
| V5 task/environment (leak closure, belief map, perturbations) | **new** `src/m1/v5_task.py` | `src/m1/environment.py` is v3- and v4-pinned; a new module avoids disturbing either manifest's intent. |
| V5 coordinator (ALS read-back in the decision path) | **new** `src/m1/v5_coordinator.py`, subclassing the frozen `Coordinator` | `src/m1/coordinator.py` is v3- and v4-pinned and currently hash-matches both. A subclass keeps the frozen base byte-identical. |
| V5 runner (arms, scoring, gates) | **new** `src/m1/stage3_matrix_v5.py`, importing the frozen v2/v4 machinery as V4's runner does | The V4 runner is the precedent: a new runner module importing frozen machinery, varying only the protocol. |
| V5 seed manifest / preregistration / manifest | **new** `results/m1_stage3_v5/` | Never overwrites `results/m1_stage3_v4/`. |
| V5 freezer | **new** `scripts/stage3_freeze_v5.py` | Mirrors `scripts/stage3_freeze_v4.py`; pins the V5 pin set, excludes the V5 execution authorization. |

**Rule F-3 (substrates).** No modification to `C:\Users\user\Artificial Learning System\artificial_cns` or `C:\Users\user\fly-cognition`. ALS and Icarus are read-only dependencies, as in every prior package.

**Rule F-4 (adapter surface).** V5 uses the ALS **only** through its existing public port methods — `als_step`, `inspect_state`, `probe`, `capture`, `restore`, `capture_live_snapshot`, `live_query`, `live_digest` — and the Icarus adapter only through its existing `present_cue`, `probe`, `acquire`, `retrieve_location`, `snapshot`, `restore`. If a required capability is absent from that surface, it is a **design gap to report**, not a licence to modify the substrate.

---

## 1. Environment interface changes (leak closure)

### 1.1 `V5TaskEnv` — new module `src/m1/v5_task.py`

A subclass of the frozen `GridFetchEnv` that changes **what the cognitive system can observe**, not the world's dynamics. The scorer's view (`ground_truth`, `state_hash`, `snapshot`) is inherited unchanged.

**INT-V5-01 — Belief map.**
```
known_grid() -> List[List[str]]
```
Replaces the inherited implementation (which returns the true grid minus undiscovered *obstacles*, and therefore exposes the `"R"` tile globally) with a **belief map**:

- static walls `#` and the door `D` are always visible (structural, and the door position is a published constraint);
- cells the agent has **visited** render their observed content;
- cells the agent has **sensed** within the observation radius render their observed content;
- all other cells render as unknown (a distinct symbol, e.g. `"?"`);
- the `"R"` (resource) and `"K"` (key) symbols appear **only** at cells the agent has actually observed.

**Invariant (checked by G1):** `known_grid()` contains the `"R"` symbol only at cells where the agent has a recorded observation. No other channel may contain it.

**INT-V5-02 — Sensing action with an observation radius.**
```
sense -> ActionResult
```
The inherited `sense` (`environment.py:262-264`) logs and returns no content. V5 gives it an **observation radius** `r_sense` (preregistered, integer ≥ 1): sensing reveals the contents of all cells within Chebyshev distance `r_sense` of the agent, writes them into the belief map, and returns the revealed neighbourhood in the action result. Sensing reveals **content**, never a resource coordinate for a cell the agent has not sensed.

**INT-V5-03 — Objective without coordinates.**
```
objective(reveal_resource_location: bool = True) -> Dict[str, Any]
```
Publishes dependency structure with `at`/`to` set to `None` for `acquire_key`, `acquire_resource` and `deliver`. The door position may remain published (a structural constraint, not learned content). The scorer's `ground_truth()` continues to carry the true coordinates — the cognitive system never reads it.

**INT-V5-04 — Interaction-visible discovery.**
`pick` continues to succeed only when the agent stands on a cell whose **true** content is the resource (as today). The outcome (`picked up the resource`) is the permitted discovery event that drives the ALS encode step. No pre-disclosure of the resource's cell.

**INT-V5-05 — P1-recoverable perturbation.**
```
perturb_lose_key() -> bool
```
Removes `"key"` from the inventory **and writes the `KEY` tile back into the world grid at the recorded `key_pos`**, then logs the perturbation. De-risked by the read-only probe (2026-11-15): the V4 primary arm goes 1/5 → 5/5 complete with this change, and the perturbation still fires in 4/5 seeds — genuine recovery, not a bypass.

**INT-V5-06 — P1-memory perturbation.**
```
perturb_forget_location() -> bool
```
After the resource has been acquired and encoded, invalidates the agent's **belief** about the resource cell (removes it from the belief map and from the objective's revealed state) **without changing the world**. The resource remains at its true cell and remains pickable; recovering it now requires either a memory read-back or re-sensing within the bounded recovery budget.

The two perturbations are **distinct events with distinct journal entries**, so the recorded evidence distinguishes "lost the key" from "forgot where the resource is".

**INT-V5-07 — Recovery budget.**
```
recovery_step_budget: int
```
An environment-level bound on steps available after the P1-memory perturbation, preregistered and frozen. The environment reports failure (`GOAL_UNREACHABLE:recovery_budget_exhausted`) when exceeded. Gate **G2** verifies a memoryless run cannot complete within this budget.

---

## 2. Coordinator interface changes (ALS read-back)

### 2.1 `V5Coordinator` — new module `src/m1/v5_coordinator.py`

Subclasses the frozen `Coordinator`. The frozen base class stays byte-identical.

**INT-V5-08 — Resource location resolution.**
```
resource_position -> Optional[Tuple[int, int]]
```
Overrides the inherited property (which prefers the objective's `acquire_resource.at`, then the associative memory). V5's resolution order is:

1. if the objective publishes a resource cell (only in arms where that is legitimate), use it;
2. else if the associative-memory channel is enabled for this arm, use its retrieval;
3. else if the ALS read-back is enabled and returns a value at or above the preregistered threshold, use the decoded cell;
4. else `None` → the coordinator proceeds honestly and the goal becomes `GOAL_RESOURCE` with an unknown position, yielding the preregistered honest-failure reason `GOAL_UNREACHABLE:resource_unknown`.

**Critical:** step 4 must **not** fall back to any world-derived coordinate. Falling back would silently re-introduce the leak and make every negative control pass.

**INT-V5-09 — ALS read-back.**
```
als_readback() -> Dict[str, Any]
```
The single read-back interface. It calls the ALS port's existing read-only methods and returns:

| Field | Source (existing ALS port method) | Meaning |
|---|---|---|
| `supported` | `live_query("availability")` | The ALS contract reports the session is live and queryable. |
| `value` | the preregistered read-back quantity (see §2.2) | The decoded quantity (e.g. a location score). |
| `margin` | derived | Distance from the preregistered threshold — recorded so the decision is auditable. |
| `state_digest` | `live_digest()` / `live_query("state_digest")` | Identity of the ALS state at read-back time; links the decision to a specific state. |
| `contract_version` | `live_query("summary")` | The ALS contract version in force. |

No `planner_state` query is used — the ALS contract explicitly reports it as unsupported (`real_als.py:52-77`), and V5 must not simulate it.

**INT-V5-10 — Read-back quantity and threshold (frozen).**
The read-back quantity, the feature encoding used at encode time, and the threshold are **fixed in the preregistration before any execution**. The candidate quantity characterised by the read-only probe is the **ALS state norm** (`inspect_state()["live_state"]["norm"]`), which is non-flat across seeds (per-seed sd 0.42–0.60, relative range 0.33–0.39, clear warm-up curve). Gate **G3** must confirm the chosen quantity separates the perturbation moment from baseline at the preregistered threshold. **The threshold is chosen from the G3 characterisation on a designated calibration seed set and then frozen — never from the experimental seeds.**

**INT-V5-11 — Decision journaling.**
Every read-back is recorded in the coordinator journal:
```
kind="als_readback", step, supported, value, margin, threshold, state_digest,
contract_version, decision="used"|"not_used", reason
```
and every action selected under a read-back records:
```
kind="action_selected", ..., readback_source="als", readback_digest=<state_digest>,
readback_margin=<margin>
```
This is what makes `memory_readback_used` verifiable from evidence rather than inferred.

**INT-V5-12 — No silent fallback.**
If the ALS read-back is unavailable or below threshold, the coordinator must record `decision="not_used"` with a reason and continue with the honest-unknown path. It must never substitute a world-derived coordinate. This is enforced by a unit test that asserts the returned position is `None` when the ALS is disabled *and* the objective does not publish it.

---

## 3. Memory-state manipulations (the controls)

These are **runner-side manipulations of the adapter state**, not branches in the decision code (design rule C3).

**INT-V5-13 — Blank at retrieval.**
At the moment immediately after the P1-memory perturbation and before the next decision, the ALS adapter's state is replaced by a blank state (`RealALSWorkingMemory.restore` with a state that carries no location content). The ALS remains *live* and the read-back still executes — it simply has nothing to return. Predicted: A3 fails, because the memory was encoded but is gone at the moment of use.

**INT-V5-14 — Shuffled state.**
At the same moment, the ALS state is replaced by the state captured from a **different seed's** run (matched on step index). The state is present, non-empty, live and structurally identical — only its *content* is wrong. Predicted: A4 fails or degrades, which rules out "any non-empty state suffices".

**INT-V5-15 — Disabled ALS.**
The ALS adapter is not constructed at all for the ALS-off arms (as V2/V3/V4 already do: `wm = factories["als"](seed=als_seed) if als_on else None`). The coordinator's ALS branch is then unreachable — again by construction, not by a flag.

---

## 4. Evidence schema changes

**INT-V5-16 — Persist the diagnostic fields for every arm.**
The inherited e2e outcome block (`stage3_matrix_v2.py:1176-1180`) selects a fixed key list that **omits** `stopped_reason` and `journal_entries`; the sibling chain/obstacle families do persist `journal_entries`. V5's outcome block for **every** arm must additionally include:

| Field | Source | Why |
|---|---|---|
| `stopped_reason` | `coord.summary()["stopped_reason"]` | Distinguishes `failure_budget_exhausted:NOTHING_TO_PICK` from every other failure. |
| `journal_entries` | `coord.journal.as_dicts()` | Makes a failure diagnosable from evidence alone instead of by replay (the V4 lesson). |
| `readback_trace` | the sequence of `als_readback` journal entries | The encode→retrieve→decide chain, auditable. |
| `perturbations` | list of `{kind, step, effect}` | Distinguishes P1-recoverable from P1-memory. |
| `memory_manipulation` | `none`/`blanked`/`shuffled`/`disabled` + applied step | Which control was applied and when. |
| `recovery_steps` | steps from P1-memory to completion or failure | The recovery-cost measure. |

Gate **G6** checks the presence of every field for every arm.

**INT-V5-17 — Verdict derivation from endpoints, never from status.**
The V5 verdict is derived from the recorded `endpoints` block. The unit status is an independent artifact and is never the basis of a criterion verdict (the frozen F1 lesson). The structural-gate caveat travels with the report.

---

## 5. Runner, package and protocol artifacts

**INT-V5-18 — `src/m1/stage3_matrix_v5.py`.** A new runner module that:
- builds its unit list from the V5 preregistration + seed manifest and asserts **exact equality** with the preregistered scope (the executability-probe discipline — hash matching proves identity, never executability);
- dispatches on the manifest record of its own protocol version and **rejects any V1–V4 authorization record**;
- refuses execution without an authorization record whose five hash bindings match, and refuses if the scope or pinned output directory does not match;
- **never creates an output directory on refusal**;
- runs the seven arms of §4.1 of the parent design with the frozen seed set;
- writes `execution/{attempts.jsonl,PLAN.json,units.json,stage3_results_v2.json}` and nothing else.

**INT-V5-19 — `results/m1_stage3_v5/` package.** `preregistration.json`, `seed_manifest.json`, `validation_report.json`, `FROZEN_PROTOCOL_MANIFEST.json`. `execution_authorized: false`. The package must record the carried-forward V3/V4 evidence **by hash-verified citation**, and must state explicitly what it cannot establish.

**INT-V5-20 — `scripts/stage3_freeze_v5.py`.** Mirrors the V4 freezer's discipline: derives the pin counts rather than hard-coding them, requires the V4 mismatch set to be **exactly** the authorized V5 change set, verifies V1–V4 execution evidence by hash against a recorded baseline, and **excludes the V5 execution authorization** from the pinned set (the V4 lesson: pinning the authorization breaks the freeze-check, because the authorization post-dates the freeze).

**INT-V5-21 — Gate executors.** Each gate in the parent design §5 is an executable check with a machine-readable result, run before the freeze:
`scripts/v5_gates.py` → `results/m1_stage3_v5/gates.json`, one entry per gate with `id`, `ok`, `detail`, and the evidence it rests on. **A failing gate is a blocking, reportable finding — never a waiver.**

---

## 6. Interfaces V5 must NOT touch

| Interface | Why frozen |
|---|---|
| `C:\Users\user\Artificial Learning System\artificial_cns\**` | Read-only ALS dependency (Rule F-3). |
| `C:\Users\user\fly-cognition\**` | Read-only Icarus dependency (Rule F-3). |
| `results/m1_stage3_v3/execution/**` | Immutable executed evidence. |
| `results/m1_stage3_v4/execution/**` | Immutable executed evidence — the incident's preserved record. |
| `results/m1_stage3_v4/{preregistration,seed_manifest,validation_report,FROZEN_PROTOCOL_MANIFEST}.json` | The V4 package identity, recorded in the incident report. The **seed manifest and frozen manifest are explicitly unrecoverable** and must never be reconstructed. |
| `src/m1/{environment,coordinator,stage3_matrix,stage3_matrix_v2,stage3_matrix_v4,real_icarus,real_als,attempt_ledger,planner,scenario,ports,state,journal,evaluation}.py` | v3- and v4-pinned; V5 subclasses rather than edits (Rule F-2). |
| `tests/test_m1_stage3_v3_preflight.py` | The two known pre-existing failures are **evidence that the v3 freeze still bites**; they must not be "fixed". |
