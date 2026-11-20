# V5 ASSUMPTIONS, RISKS AND OPEN QUESTIONS

**Protocol:** M1-STAGE3-V5 (proposed) · **Date:** 2026-11-15 · **Status:** DESIGN PHASE — nothing implemented, frozen or executed
**Companions:** `docs/M1_STAGE3_V5_DESIGN.md`, `docs/M1_STAGE3_V5_STATE_INTERFACE_SPEC.md`, `docs/M1_STAGE3_V5_PREREGISTRATION.md`

---

## 1. Assumptions V5 depends on, and how each is tested

| # | Assumption | How it is tested | If it fails |
|---|---|---|---|
| A1 | The environment's only leak of hidden coordinates is the one identified in design §1.1 (`objective()`, `known_grid()`, and the planner's `grid=` argument). | **G1** — a static + dynamic audit enumerating every environment→coordinator interface. | The task remains leaky and a memoryless agent may solve it. **G2** catches the consequence; the leak must then be closed and the design revised. |
| A2 | The ALS working-memory port's read-only methods (`inspect_state`, `probe`, `live_query`, `live_digest`) expose a quantity that varies with encoded content in a way a threshold can exploit. | **G3** — characterisation on the calibration seeds; the threshold is fixed there, then frozen. | ALS cannot carry the signal at the interface level. **Block**; report the measurement. Do not modify the ALS. |
| A3 | The ALS can be *given* the location token through its encode path (`als_step` features) at the moment of discovery. | **G3** + a dedicated encode/read-back round-trip check. | If the ALS cannot be steered by features, an alternative Hybrid-side encoding (e.g. via a distinct `als_step` call with an explicit location feature) must be specified — still within the existing port surface. |
| A4 | A memoryless agent cannot solve the task within the frozen recovery budget. | **G2** — a memoryless replay under the identical budget. | The task is not memory-dependent. **Block.** |
| A5 | The post-perturbation state is satisfiable by *some* policy. | **G4** — reachable-action enumeration from the post-perturbation state. | An unsatisfiable task measures nothing. **Block.** This is precisely V4's failure, so G4 is a hard precondition, not a formality. |
| A6 | The frozen coordinator/planner/scenario code can be reused without modification, via subclassing. | The interface spec's Rule F-2; verified by the fact that the v4 runner already imports frozen machinery the same way. | If subclassing cannot express the required behaviour, the change must go into a new module rather than into a v3/v4-pinned file — the pin discipline holds either way. |
| A7 | `results/m1_stage3_v5/` can be created without affecting any V1–V4 artifact, and the V5 freezer can require the V4 mismatch set to be exactly the authorized V5 change set. | Mirrors the V4 freezer's existing check against the V3 manifest. | A mismatch beyond the authorized set is an **unauthorized modification** and must fail the freeze. |
| A8 | 56 units × ~15 min/unit ≈ **14 h** of execution is acceptable. | The V4 measured rate (10 units in ~2.5 h, single core, ~90% CPU, RSS stable ~294 MB). | Reduce the arm set or the seed count **in the preregistration, before the freeze** — never by dropping arms after seeing results. |

---

## 2. Risks

| # | Risk | Severity | Likelihood | Mitigation |
|---|---|---|---|---|
| R1 | **The ALS read-back is not discriminative enough** — the state norm varies but does not separate the perturbation moment from baseline at any threshold that survives a seed change. | **High** — blocks the whole ALS arm. | Medium. The probe showed real variation (sd 0.42–0.60, warm-up curve), but variation ≠ discriminability. | **G3 blocks before implementation.** If G3 fails, the honest outcome is: *the delivered ALS interface cannot support this claim*, reported as a finding — **not** a threshold hunt, and **not** a substrate modification. |
| R2 | **Closing the leak makes the task too hard** — the agent cannot discover the resource at all within `max_steps`. | High. | Medium. | G4 checks satisfiability; `r_sense` and `recovery_step_budget` are tuned **before** the freeze, against the gates, not after results. The unperturbed ceiling arm A5 bounds the difficulty. |
| R3 | **A negative control passes for a mechanical reason** (e.g. A2 fails only because a disabled ALS also disables the *write* path and the agent crashes rather than failing informatively). | High — would corrupt the interpretation. | Medium. | Every arm must fail **honestly**: preregistered `stopped_reason` vocabulary (§4.2 of the preregistration). A failure outside the vocabulary is a protocol defect, scored as a failure and reported separately. |
| R4 | **The comparison degenerates into V4's inversion** — a control "passes" because the primary fails, i.e. the arms are the same trajectory scored backwards. | High — would replicate V4's central methodological failure. | Low (G5 is designed to catch it), but the consequence is severe. | **G5** blocks; the V5 design's contrast (A1 vs a same-arm-with-memory-disabled) differs structurally from V4's `ok = not complete` inversion, and §5.2's decision rule is about *completion rates*, not inverted verdicts. |
| R5 | **Statistical over-claiming** — the n = 8 threshold gets reported as "significant" without the accompanying power limitation, or a null result is read as evidence of no effect. | Medium — a governance risk rather than a technical one. | Medium if the report is sloppy. | Declared in advance in the preregistration (§5.2, §7.1): n = 8 permits the conventional two-sided α = 0.05 rule, but **it strengthens evidence of the mechanism without guaranteeing power for every plausible effect size**; an effect present in fewer than 6 of 8 seeds will not reach significance and a null result remains consistent with a small effect. V5 establishes a **mechanism**, not an effect size, and no result may be reported as an effect-size estimate. |
| R6 | **Infrastructure re-consumes the programme** — V5 becomes a governance project rather than a scientific one. | Medium — this has happened before in this programme. | Medium. | The gates are six executable checks (G1–G6) and the review is **one consolidated review**, not a micro-review cycle. The owner's standing rule applies: *verification must not become the project.* If the gates pass, the work proceeds to execution. |
| R7 | **The frozen `known_grid()`/planner path cannot express a belief map** without changing a v3/v4-pinned file. | Medium. | Medium. | Rule F-2: implement in `src/m1/v5_task.py` as a subclass. If the planner's `grid=` argument cannot accept a belief map, the V5 coordinator supplies the belief map instead — still without editing frozen files. |
| R8 | **The V4 package's partially unrecoverable state becomes an obstacle** for V5's freezer (which verifies prior evidence by hash). | Low. | Low. | The V4 **execution evidence** is fully intact and hash-verified; only the seed manifest and frozen manifest bytes are unrecoverable, and the V5 freezer verifies *evidence* by hash, not the package identity bytes. The unrecoverable artifacts stay explicitly unrecoverable and are never reconstructed. |
| R9 | **Scope creep back into "make SiR smarter"** — V5 turns into an architecture project instead of a mechanism test. | Medium. | Medium. | V5's scope is fixed: one task, one memory content type, seven arms, one causal chain. Any extension is a new protocol version, not a V5 amendment. |
| R10 | **The perturbation schedule interacts with the checkpoint boundary** — the P1-memory event might fire before the resource is encoded, or after completion, making the arm's endpoint ill-defined. | Medium. | Low–Medium. | The perturbation fires on an explicit precondition ("resource acquired and encoded"), and the endpoint requires `complete_after_perturbation`. A unit where the precondition never held is recorded as such and scored per the preregistration (not silently dropped). |

---

## 2a. Gate status — MANDATORY (owner directive, 2026-11-15)

G1–G6 are **executable blocking conditions, not documentation** that can be waived when an experiment becomes inconvenient. **A failed gate means no progression to the experiment** — no freeze, no review, no authorization, no execution.

| Gate | Must demonstrate | If it fails |
|---|---|---|
| **G1 leak closure** | No hidden coordinate reachable from the cognitive system by any interface | **Block.** Redesign the task. |
| **G2 memory necessity** | The **memoryless** system demonstrably **fails** within the recovery budget | **Block.** The task is not memory-dependent. |
| **G3 ALS read-back discriminability** | The ALS read-back **distinguishes the relevant memory conditions** | **Block.** P2 is not implementable as designed; report the measurement. |
| **G4 perturbation satisfiability** | The post-perturbation problem **remains solvable by at least one valid policy** | **Block.** An impossible task measures nothing — the exact V4 failure. |
| **G5 control discrimination** | A1 and each negative control produce different trajectories; no comparison is a score inversion | **Block.** Redesign the arms. |
| **G6 evidence fidelity** | `stopped_reason`, `journal_entries`, `readback_trace`, `perturbations`, `memory_manipulation`, `recovery_steps` present for every arm | **Block.** Fix before execution. |

Each gate's result is recorded machine-readably in `results/m1_stage3_v5/gates.json` with its id, verdict, evidence and the artifact it rests on, and **the freezer refuses to freeze while any gate is not `ok: true`**. The purpose is to catch invalid experimental designs **before** spending hours executing them.

---

## 3. Open questions for the owner (decisions required before the freeze)

These are **decisions, not discoveries**. Each changes the protocol, so each must be made before the freeze and recorded in the preregistration.

**ALL FIVE ARE NOW ADJUDICATED (owner, 2026-11-15). Q1 (n=8) and Q2–Q5 (all recommendations accepted) are DECIDED and recorded below.**

**Q1 — Seed count. — DECIDED 2026-11-15: n = 8 per arm.** The draft's n = 5 made the smallest attainable two-sided McNemar p = 0.0625 and forced a one-sided directional criterion. The owner approved n = 8 (minimum attainable two-sided p = 0.0078125), which permits the conventional two-sided α = 0.05 decision rule (b ≥ 6 of 8 discordant pairs) at 56 units / ~14 h. *Owner qualification, carried into the preregistration: n = 8 supports stronger evidence of the proposed mechanism, **not** a guarantee of adequate power for every plausible effect size — an effect present in fewer than 6 of 8 seeds will not reach significance, so a null result at n = 8 remains consistent with a small effect.*

**Q2 — Arm set. — DECIDED 2026-11-15: ACCEPT — retain A6.** The design carries seven arms (A1–A7). A6 (Icarus-carried memory) is the arm that distinguishes an **ALS-specific** claim from a **generic memory** claim. It costs 8 units at n = 8. Dropping it leaves the ALS claim unfalsifiable against a cross-substrate explanation. *Owner reason: without the Icarus-carried-memory comparator, V5 could show that memory matters, but could not adequately distinguish an ALS-specific contribution from a more general memory effect; the additional eight units are justified.*

**Q3 — Perturbation pairing. — DECIDED 2026-11-15: ACCEPT — keep combined A1.** P1-recoverable and P1-memory both fire in A1. Keeping them separate as two arms (A1a recoverable-only, A1b both) would isolate the recoverable-perturbation effect from the memory-perturbation effect, at +8 units at n = 8. *Owner direction: keep recoverable and memory-related perturbations together, use A5 as the no-perturbation comparator, and preserve the `perturbations` trace for attribution. Do not add another arm pre-emptively. If A1 is ambiguous, report that ambiguity rather than retroactively expanding the experiment.*

**Q4 — Read-back quantity. — DECIDED 2026-11-15: ACCEPT — let G3 select from a frozen candidate list.** The leading candidate is the ALS state norm. *Owner direction: G3 needs a deterministic selection rule, frozen before calibration: candidates must distinguish the relevant memory conditions, meet predefined stability and separation requirements, and have a fixed tie-break order. Selection must use calibration seeds only.* **The candidate list, measurement definitions, minimum separation requirements, stability requirements and tie-break order are frozen in the preregistration (M1_STAGE3_V5_PREREGISTRATION.md §3.1) BEFORE calibration. If no candidate qualifies, G3 fails. The team must not choose a convenient metric after seeing experimental outcomes.**

**Q5 — Scope of V5 relative to M1. — DECIDED 2026-11-15: ACCEPT — keep separate.** V5 does not re-open V3's criterion E (the resume-twin `ModuleNotFoundError` defect), which remains a separate open workstream. *Owner reason: V5 tests whether memory makes a causal contribution to integrated cognition; criterion E tests cross-process real-substrate recovery. Combining them would introduce a separate failure mechanism and make V5 results harder to interpret.*

**Q6 — A6 interpretation (owner condition, 2026-11-15).** A6 must be interpreted **narrowly**: it can help distinguish an ALS-specific result from a cross-substrate memory explanation, but a difference between ALS and Icarus does **not** automatically establish that ALS is generally superior. The claim remains bounded by the tested task, implementation and conditions.

---

## 4. What is deliberately left unresolved

- **The exact belief-map implementation** (which cells the agent has "visited" vs "sensed", and the unknown-cell symbol) — specified behaviourally in the interface spec, to be settled at implementation time, with G1/G2 as the acceptance tests.
- **The encode-time feature vector** — the design requires it to carry the location token; the specific encoding is settled at implementation time against G3.
- **The exact recovery-budget number** — derived from the geometry at freeze time, with G2 as the acceptance test.
- **The ALS read-back candidate ordering** — frozen as a list plus a selection rule before G3 runs (Q4).

None of these may be resolved by observing experimental results.

---

## 5. Standing constraints carried into V5

1. **The V4 integrity incident is closed.** No reconstruction, no re-freezing, no integrity investigation absent a genuinely new contradiction. The seed manifest and frozen manifest remain **explicitly unrecoverable** and are never reconstructed by guessing timestamps.
2. **The two conclusions stay separate.** Scientific: V4's primary arm achieved 1/5, M1 remains unqualified. Governance: V4 executed against the authorized hashes; post-execution modification made the original frozen package only partially recoverable. Neither conclusion may be used to distort the other.
3. **No new experiments are authorized by this design.** V5's execution requires: gates → parameter resolution → freeze → one consolidated independent review → human authorization bound to the frozen hashes → executability probe → execution.
4. **ALS and Icarus repositories remain untouched.**
5. **V1–V4 evidence remains immutable**, and the two known pre-existing v3-preflight test failures remain as evidence that the v3 freeze still bites — they are not to be "fixed".
