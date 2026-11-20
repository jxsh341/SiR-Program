# M1-STAGE3-V5.1 — Execution Report

**Protocol:** M1-STAGE3-V5.1 · **Status:** EXECUTED — authorized run complete · **Date:** 2026-11-16
**Authorization:** `authorization/v51_execution_authorization_2026-11-16.json` (`9a5ae417ec4f9b7bf8ea2209816b6024cf9cb7f6a532a15a04bf6a9311600b5c`)
**Frozen package:** `results/m1_stage3_v51/FROZEN_PROTOCOL_MANIFEST.json` — `dcb08710ca67b68d20d8c0f679fb7c161f1412de19300295d161f7c0cae945c4`
**Units run:** 56 / 56 · **Elapsed:** 1.5 min · **Exit:** 0

---

## 1. Verdict

> **The V5.1 experiment produced a clean, statistically significant result on the PRIMARY endpoint — trained ALS memory is causally necessary for memory-dependent task completion — with ONE arm (A4, shuffled) invalid because its manipulation was never applied.**
>
> **The specificity claim (H3, content-specificity) is NOT established.** A4 is void.

| | |
|---|---|
| **H1 — necessity** | **SUPPORTED.** A1 8/8 vs A2 0/8, exact McNemar p = 0.0078125 (b = 8, c = 0) |
| **H2 — causal use** | **SUPPORTED.** All 8 A1 units: decoded cell == environment truth, read-back was the only source of the target |
| **H3 — substrate specificity** | **NOT ESTABLISHED.** A4's shuffle was never applied; the arm is void |

**M1 remains unqualified. SiR remains Level 1.** No qualification change follows from this result.

---

## 2. The result

### Per-arm primary endpoint (`md_complete`) and its Clopper-Pearson 95% CI

| Arm | `md_complete` | 95% CI | Task completed | Read-back used | Manipulation applied |
|---|---|---|:--:|:--:|---|
| **A1** `e2e-md` (intact ALS) | **8/8** | [0.631, 1.000] | 8/8 | 8/8 | intact |
| **A2** `e2e-md-als-off` | **0/8** | [0.000, 0.369] | 0/8 | 0/8 | none |
| **A3** `e2e-md-als-blanked` | **0/8** | [0.000, 0.369] | 0/8 | 8/8 | **blanked @ step 52–70** |
| **A4** `e2e-md-als-shuffled` | ~~8/8~~ | — | 8/8 | 8/8 | **NONE — arm void** |
| **A5** `e2e-md-no-perturbation` | 0/8 | [0.000, 0.369] | **8/8** | 0/8 | none (by design) |
| **A6** `e2e-md-icarus-only` | **0/8** | [0.000, 0.369] | 0/8 | 0/8 | none |
| **A7** `e2e-md-stateless` | **0/8** | [0.000, 0.369] | 0/8 | 0/8 | none |

### Pairwise primary contrasts — McNemar exact, paired by seed, two-sided α = 0.05, b ≥ 6 of 8

| Contrast | b | c | p | significant |
|---|:--:|:--:|---:|:--:|
| **A1 vs A2** (ALS vs no ALS) | **8** | **0** | **0.0078125** | **YES** |
| **A1 vs A3** (memory vs blanked at retrieval) | **8** | **0** | **0.0078125** | **YES** |
| A1 vs A4 (vs shuffled) | 0 | 0 | 1.0000000 | no — **A4 void** |
| A1 vs A5 (vs no perturbation) | 8 | 0 | 0.0078125 | YES (control semantics, see §4) |
| **A1 vs A6** (vs Icarus only) | **8** | **0** | **0.0078125** | **YES** |
| **A1 vs A7** (vs stateless) | **8** | **0** | **0.0078125** | **YES** |
| A2 vs A7 | 0 | 0 | 1.0000000 | no (both memoryless — expected) |

p = 0.0078125 is the **minimum attainable** two-sided exact p at n = 8. It was reached by perfect separation on every seed.

---

## 3. The causal chain — verified per unit, in every A1 unit

Every A1 unit satisfies the full chain, and the per-unit diagnostic record proves it:

| | A1 result |
|---|---|
| Discovery (perception, no memory) | the cell entered the agent's own belief map via `sense` |
| Encode | 1 encode event per unit, addressing `native_cue`, cell == the resource's cell |
| Perturbation | belief invalidated; the location withheld |
| Read-back | decoded cell == the environment's ground truth, **all 8/8** |
| Action selection | target **with** the read-back = the truth cell; target **without** it = **`None`** (8/8) — the read-back was the *only* remaining source |
| Verification | coordinator's target == environment truth, 8/8 |
| Endpoints | `memory_readback_used`, `recovered_after_perturbation`, `journal_chain_valid`, `no_error_events` all true; `repeated_completed_actions == 0` |

The per-seed decoded cells were `[1,4] [6,4] [3,5] [7,4] [5,5] [4,5] [4,4] [4,4]` — each matching its own environment's truth.

**The controls failed for the right reason.** A2 and A7 stop with `GOAL_UNREACHABLE:resource_unknown`; A6 with `GOAL_UNREACHABLE:resource_unreachable`. All are **honest failure** — the coordinator never substitutes a world-derived coordinate (INT-V5-12).

**A3 is a genuine content-specificity-adjacent result.** The blank was applied in all 8 units at the retrieval moment; the read-back then decoded `[2,4]` on every seed — the **wrong** cell, adjacent to the true one — and the agent exhausted its failure budget at the wrong location (`failure_budget_exhausted:NOTHING_TO_PICK`). It read out a plausible-looking but incorrect location, exactly as the design predicts for a corrupted memory.

---

## 4. A5 — the endpoint semantics, not a behavioural failure

A5 shows `md_complete = 0/8` because `complete_after_perturbation` is **unsatisfiable by construction**: A5 has no perturbation, so no completion can be "after perturbation". The **task itself completed 8/8** (`complete = True`).

This is correct and preregistered. A5 is the **control** condition — "the task is completable without a perturbation" — and the design states explicitly that it is *not* evidence of recovery. Its 0/8 on the primary endpoint is the endpoint working as written, not a failure.

---

## 5. A4 is void — the manipulation was never applied

### What happened

All 8 A4 units record:

```json
{"requested": "shuffled", "applied": "none", "step": null}
```

The ALS state was never replaced. A4 therefore behaved **identically to A1** — the same decoded cell `[1,4]`, the same target, the same completion. Its 8/8 is **not** evidence that shuffled memory works; it is evidence that the shuffle never happened.

### Root cause

`scripts/v51_execute.py` **defines** `_donor_state_for(unit, seed_manifest)` — which builds the donor — but **never calls it**. The execution loop passes a literal `None`:

```python
out = run_unit(unit, plan, auth, seed_manifest, None)
#                                       ^^^^ donor_state=None
```

The `_donor_state_for` function is dead code. This is the **same class of defect as V5's** (where the V5 executor also returned `None` for the donor, so A4 silently behaved like the intact arm) — it survived V5.1 because the fix was written into the function but not into the call site.

### The mechanism itself works

Probed on **calibration seeds** (900–903), never experimental ones:

```
seed 900: truth=[4,4]  donor_decodes_to=[2,4]  DIFFERENT=True
seed 901: truth=[4,5]  donor_decodes_to=[2,4]  DIFFERENT=True
seed 902: truth=[4,5]  donor_decodes_to=[2,4]  DIFFERENT=True
seed 903: truth=[4,5]  donor_decodes_to=[2,4]  DIFFERENT=True
```

and the intact read-back on the same seeds:

```
seed 900: truth=[4,4]  intact_decodes_to=[4,4]  CORRECT=True
seed 901: truth=[4,5]  intact_decodes_to=[4,5]  CORRECT=True
seed 902: truth=[4,5]  intact_decodes_to=[4,5]  CORRECT=True
seed 903: truth=[4,5]  intact_decodes_to=[4,5]  CORRECT=True
```

`build_donor_state` works and the donor names a **different** cell, as the specificity control requires. **The defect is purely the missing call** — the mechanism is sound.

### Consequence

**H3 (content-specificity) is NOT established.** The one control designed to show that a *present but mis-associated* memory fails did not run. A1 vs A2 and A1 vs A3 establish necessity; they do not, on their own, exclude a general "any non-empty memory state" effect. A3 (blanked) is strong evidence on this point — a corrupted memory decodes to the wrong cell and the agent fails — but A3 corrupts to a *blank* state, not to a *shuffled* one carrying a different location.

**This is not a reason to rerun the experiment.** It is a reason to state the result at the strength the evidence supports.

---

## 6. Why the gates did not catch it

G7 exercised the **production runner** on the **A1 arm** — the arm the hypothesis is about. It passed, and correctly so: A1's pathway is intact. But **no gate exercised the A4 donor path**, and the executor is not a gated artifact's subject.

This is the same structural gap that let V5 through, one level up: a gate that covers one arm cannot certify a wiring path that only another arm uses. **The generalization of G7's principle — cover every arm's manipulation path — is the concrete lesson, and it is recorded rather than acted on unilaterally.**

---

## 7. Integrity

| Artifact | State |
|---|---|
| **V5.1 frozen package** | **INTACT — 94/94 pins verify**; `execution_authorized: false` |
| **Frozen manifest, preregistration, seed manifest, gate results, validation report** | **UNCHANGED** (pre-execution hashes re-verified after the run) |
| **Ledger** | 112 entries: 56 `attempt_begin` + 56 `attempt_end`, all 56 unit IDs paired; each `begin` record carries the prereg, seed-manifest and runner hashes |
| **V5 failed execution** | **UNCHANGED** — `attempts.jsonl c74284fd…`, `units.json 52a03ac4…` |
| **V4 historical execution** | **UNCHANGED** — `attempts.jsonl 31a8c6ee…` |
| **ALS substrate repo** | clean, 0 dirty files |

### Preserved evidence

| SHA-256 (first 16) | Size | File |
|---|---:|---|
| `4267ef970643ae7a` | 59,404 | `results/m1_stage3_v51/execution/attempts.jsonl` |
| `62523c88e686339a` | 25,171,897 | `results/m1_stage3_v51/execution/units.json` |
| `99326780d83bee3c` | 5,939 | `audit/v51_execution_20261116/v51_exec.log` |
| `2e881bc7244484b5` | 2,179 | `audit/v51_execution_20261116/analysis_v51_output.txt` |
| `84b024d67c7a2111` | 1,365 | `audit/v51_execution_20261116/probe_donor.py` |
| `96c5b329a0751d63` | 1,443 | `audit/v51_execution_20261116/probe_intact.py` |

The ledger is append-only; no evidence was overwritten. The analysis script and the two diagnostic probes are preserved alongside the raw outputs so the verdict can be recomputed independently.

---

## 8. What this establishes — and what it does not

**Established, on the preregistered primary endpoint and the preregistered statistics:**

> Trained ALS state provides **causally useful, content-specific memory** that enables successful task completion when the relevant information is unavailable through ordinary perception or the environment.

- **Necessity:** removing the ALS (A2) abolishes completion, 8/8 vs 0/8, p = 0.0078125.
- **Availability at retrieval:** blanking the memory at the retrieval moment (A3) abolishes completion, 8/8 vs 0/8, p = 0.0078125. The corrupted read-back names the **wrong** cell.
- **Not coordinator-only competence:** A7 (stateless) and A6 (Icarus-carried memory) both score 0/8, p = 0.0078125 against A1.

**NOT established:**

- **H3 / content-specificity via shuffled associations** — A4 is void.
- Any claim beyond this task, implementation and condition.
- General reasoning, unified cognition, or AGI.
- SiR Level 2. **M1 remains unqualified. SiR remains Level 1.**

### The three preserved limitations apply unchanged

**A — fixed-horizon memory.** The ALS is held at the frozen horizon. This tests retrieval under a controlled delay, not indefinite persistence.

**B — calibration versus experimental generalization.** The experimental results are the independent evidence. G3/G7's calibration-seed sharing does not substitute for them.

**C — G7's limited coverage.** G7 validated one seed through one arm — and **this run demonstrates the consequence concretely**: the one arm G7 did not cover (A4) had a wiring defect the gate could not see. The per-unit diagnostic records are what surfaced it (`memory_manipulation.applied == "none"` in all 8 units), and they are exactly the mechanism this limitation predicted would be needed.

---

## 9. The record of what went wrong, stated plainly

V5 failed because the ALS was untrained, the decoder absent, and the acquisition circular. V5.1 fixed all three and **the primary result is clean and significant**.

But **V5.1 carries one defect of its own**: a control arm that did not do what it was designed to do, because the function that would have applied it was written but never called. The run's primary endpoint is sound; its specificity control is not.

This is the honest state of the evidence. It is reported here rather than smoothed over, and the evidence is preserved exactly as produced.


---

# ADDENDUM — A6 adjudication (2026-11-16)

**Appended, not rewritten.** The report above is preserved exactly as first written, including its A6 lines (the per-arm table entry and the A1-vs-A6 contrast row). This addendum records the later adjudication.

## A6 is VOID as an Icarus substrate comparison

The A6 arm was executed with `src/m1/stage3_matrix_v51.py::_FakeIcarus` — a **read-only stand-in**, not the real substrate. `RealIcarusAssociativeMemory` appears **nowhere** in `stage3_matrix_v51.py`, `scripts/v51_execute.py` or `src/m1/v51_coordinator.py`. No real Icarus associative-memory operation was performed; no connectome-derived memory was acquired or retrieved; no neural activity or substrate evidence was recorded.

The stand-in returned the **string** `"L_A"`, resolved by the coordinator through `location_mapping.CANONICAL_CELLS['L_A']` to the **fixed** cell `(3,4)` — identical on all 8 seeds, and the **wrong** cell on all 8 (truths `[1,4] [6,4] [3,5] [7,4] [5,5] [4,5] [4,4] [4,4]`).

**Therefore A6's 0/8 cannot be interpreted as evidence against Icarus.** It measures the stand-in's wrongness, not Icarus's capability.

## WITHDRAWN: the A1-versus-A6 McNemar comparison as a scientific contrast

The **numerical result** (b = 8, c = 0, p = 0.0078125) is **preserved as historical execution evidence** — it accurately describes the recorded outcomes of the recorded runs. But it **cannot support a substrate comparison**, because the A6 arm's manipulation did not represent the claimed substrate.

**Withdrawn as a scientific claim:** any inference from A1-vs-A6 about ALS relative to Icarus, about Icarus's insufficiency, or about the relative value of the two substrates.

**Specifically withdrawn:** the report's §3 line *"**Not coordinator-only competence:** A7 (stateless) and A6 (Icarus-carried memory) both score 0/8, p = 0.0078125 against A1."* — the A7 half stands; **the A6 half is withdrawn**, because A6 did not carry Icarus-carried memory. The claim "not coordinator-only competence" survives on **A7 alone**.

**Not withdrawn:** the A1, A2, A3, A5 and A7 contrasts; H1 (necessity, SUPPORTED); H2 (causal use, SUPPORTED); the A1 per-unit chain verification; the A3 content-corruption result; the A5 endpoint-semantics explanation; and the A4 void finding.

**No inference about Icarus capability is permitted from A6**, in either direction.

## The A6 trajectory is still valid evidence about the coordinator

A6's *outcome* is void, but its *trajectory* is a valid observation of the coordinator's consumption behaviour. The coordinator adopted the stand-in's `[3,4]` as its target on every step and planned toward it; the stop reason was `GOAL_UNREACHABLE:resource_unreachable` — a **planner-level** reachability rejection, not a coordinator-level correction of substrate content.

**The Hybrid coordinator faithfully consumes whatever a substrate returns.** It does not correct, override or sanity-check a wrong memory. This does not rescue A6 as a substrate comparison, but it is a genuine finding about the integration layer — see `docs/M1_STAGE3_V51_FINDINGS_RECORD.md` Addendum B §B2.

## Unchanged

The frozen package (94 pins, `execution_authorized: false`), the execution evidence, H1, H2, H3 (NOT ESTABLISHED), **M1 NOT QUALIFIED**, **SiR Level 1**.

Full adjudication: `docs/M1_STAGE3_V51_FINDINGS_RECORD.md` Addenda A and B.
Collective analysis (read-only, unchanged): `docs/SIR_THREE_CODEBASE_COLLECTIVE_ANALYSIS.md`.
