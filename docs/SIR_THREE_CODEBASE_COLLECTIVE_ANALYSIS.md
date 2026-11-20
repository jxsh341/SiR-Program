# SiR — Three-Codebase Collective Analysis (post-V5.1)

**Status:** READ-ONLY SYNTHESIS. No capability is claimed beyond what the cited artefacts establish.
**Date:** 2026-11-16 · **Trigger:** the owner's directive to examine the ALS, Icarus and Hybrid dossiers *together*, with V5.1's experimental evidence now available.

**Sources (read-only, unmodified):**
- ALS dossier — `Artificial Learning System/artificial_cns/docs/SIR_RESEARCH_DOSSIER_ALS.md`
- Icarus dossier — `fly-cognition/docs/SIR_RESEARCH_DOSSIER_ICARUS.md`
- Hybrid architecture dossier — `SIR program/docs/SIR_RESEARCH_DOSSIER_ARCHITECTURE.md`
- V5.1 findings — `docs/M1_STAGE3_V51_FINDINGS_RECORD.md`, `docs/M1_STAGE3_V51_EXECUTION_REPORT.md`

---

## 1. Why a collective view is possible *now*

The three dossiers were each written before any real substrate had demonstrated a task-level contribution inside the Hybrid loop. The Hybrid architecture dossier states hypothesis 3 as:

> *"Specialized learning substrates can contribute measurably inside one cognitive loop. (Not yet demonstrated on real substrates; the v1 real-substrate matrix failed qualification.)"*

**V5.1 is the first protocol in which a real substrate did exactly that.** The ALS — the delivered, trained checkpoint, hash-bound — retrieved a location that the coordinator then used to select an action that completed the task, and the contribution was causal (A1 8/8 vs A2 0/8, exact McNemar p = 0.0078125).

That changes what the dossiers can be read as saying. Individually they describe three bounded components. Collectively, with V5.1's evidence, they describe a loop in which **one** of those components is now causally load-bearing in a task-level decision.

---

## 2. What the collective view reveals that no single dossier shows

### 2.1 The ALS's own limitation list was a *task-design* prediction, and V5.1 confirms it

The ALS dossier §4.2 records a failure mode the substrate owner found and did not hide:

> **"C — decodability ≠ use: failed seeds carry a perfectly decodable answer yet behave at chance and fail every substitution control — content present but causally disconnected."**

and §4.4 records that at delay 30 the failures are **"confidently wrong"** (margin 0.74 vs 0.38).

V5.1's A3 arm reproduced this signature *at the integration level*: the blanked memory produced a **plausible, high-margin, wrong** decoded cell (`[2,4]`, margin 0.99) on every seed, and the agent confidently went to that wrong cell and exhausted its budget (`failure_budget_exhausted:NOTHING_TO_PICK`).

**The substrate-level characterisation and the system-level result are the same phenomenon.** The ALS dossier predicted that a decodable-but-disconnected state behaves *confidently wrong* rather than neutrally. A3 shows exactly that behaviour propagating into the loop's action selection. This is a **cross-dossier consistency check that neither dossier could perform alone**, and it is the strongest available corroboration that V5.1's A1 success is a genuine use of memory content rather than a lucky decode.

### 2.2 The coordinator is now known to be the *only* thing that could have made A1 work — and A3 proves it is also the failure point

The ALS is explicitly **not** an actor: "action selection is `argmax` over logits; no planner, goal store, or arbitration exists in the codebase" (§6.2). The Hybrid coordinator owns goals, planning, evaluation and journal.

The V5.1 result therefore localises the cognitive contribution precisely:

| Link | Who owns it | V5.1 evidence |
|---|---|---|
| relational computation + temporal state | ALS | the state carried the answer; donor/blank manipulation changed the behaviour |
| **decision selection** | **Hybrid coordinator** | target = decoded cell with the read-back; `None` without it |
| environment verification | GridFetchEnv | the action was verified against ground truth, 8/8 |

**H2's "stored information → retrieval → decision selection → successful action" chain has exactly one decision-maker, and it is the coordinator.** That is the architecture's thesis stated as an experimental result: the specialised substrate supplies information, and the coordinator converts information into action.

### 2.3 Icarus's dossier already contains the control V5.1's A4 needed — and it points the other way

The ALS dossier §4.2-D records **causal substitution** on 18 condition-seeds:

> *"same-answer donor → stays correct 1.000; **different-answer donor → followed 1.000**; zero state → chance"*

This is **the A4 experiment, already done, at the substrate level**. The ALS's own validated evidence says that substituting a different answer's state causes behaviour to **follow the substituted answer** — i.e. the state carries *content*, and the system uses whatever content is there.

**This materially narrows H3.** The question A4 was designed to answer is not "does the ALS carry content-specific information?" — the ALS dossier answers that affirmatively and at 1.000. The question is narrower and purely about the **integration**: *does the coordinator faithfully consume whatever the ALS returns, or does it correct, override or ignore it?* A4 would have tested the **end-to-end** version of a property the ALS has already established **within itself**.

Had A4 run as intended, it would have tested: *when the ALS is given a donor state naming a wrong cell, does the Hybrid loop follow it to the wrong cell and fail?* That is a **coordination-fidelity** test, not a **substrate-specificity** test.

**Consequence for the record:** H3 as originally framed (does the benefit depend on the specific learned association?) is **partially answerable from the ALS dossier's existing causal-substitution evidence** — the answer is that the ALS's state is content-specific and behaviour follows it. What remains genuinely open, and what V5.1's void A4 leaves open, is the **loop-level** claim: that the integrated system's performance depends on the ALS delivering the *correct* association, rather than on the ALS delivering *some* content that the loop happens to be able to use.

This is a **more precise** open question than the one V5.1 was built to answer, and it is a smaller one.

### 2.4 A6 did not test Icarus — a second, independent defect in the same run

**This was found during this synthesis, not during the execution.** The A6 "Icarus-only" arm constructs `src/m1/stage3_matrix_v51.py::_FakeIcarus` — a **read-only stand-in**, not the real substrate. `RealIcarusAssociativeMemory` appears **nowhere** in `stage3_matrix_v51.py`, `v51_execute.py` or `v51_coordinator.py`.

The stand-in's behaviour in A6:

- it returned a location (`[3,4]`) that was **wrong** for every seed (truth `[1,4]` etc.);
- the unit stopped `GOAL_UNREACHABLE:resource_unreachable` / `failure_budget_exhausted:NOTHING_TO_PICK`;
- the A6 journal contains **no** footprint hash, no drive, no Hz, no spike counts, no GNG/MN9 reference — none of the evidence markers a real Icarus run produces.

**Therefore A6's 0/8 measures the stand-in's wrongness, not Icarus's capability.** The stand-in's own docstring says it "carries WHAT IT ACQUIRED" — but in the V5.1 flow it never acquired the resource's location, so it fell back to a fixed wrong cell.

**This is the SAME defect class as A4** — an arm that did not do what its label says — and it is *independent* of A4's missing call. It is also the **second instance of the owner's identified pattern**: a correctly-functioning main pathway (the ALS arm) coexisting with arms whose experimental condition was never properly implemented.

**Proof, from the preserved unit evidence:**

| | A6 stand-in's named cell | that seed's truth | match |
|---|---|---|:--:|
| all 8 seeds | `[3, 4]` — **identical every time** | `[1,4] [6,4] [3,5] [7,4] [5,5] [4,5] [4,4] [4,4]` | **0/8** |

The `[3,4]` is `location_mapping.CANONICAL_CELLS['L_A']` — the stand-in returns the **string** `"L_A"`, which the coordinator resolves through the canonical location table to a **fixed** cell. It is a constant, not a per-seed result.

By contrast, A1's **real** ALS read-back resolved the **correct per-seed** cell in **8/8** units: `[1,4] [6,4] [3,5] [7,4] [5,5] [4,5] [4,4] [4,4]`.

**The owner's own assessment named A6's claim as "Not established" — "Icarus cannot independently provide equivalent memory". That verdict is correct, but for a stronger reason than stated: the experiment did not run Icarus at all.** The statement stands; the ground under it is now known to be absent.

### 2.5 Icarus's own dossier says the A6 claim could not have been established this way

Icarus's dossier records the *n=8 replication* as: "PASS 8/8 claimed but raw JSONs unrecoverable; authorization unresolved; **not confirmatory evidence**" — and the location mapping as **"Phase C DEMONSTRATED n=1"** (25 edges, 84.0 Hz vs 41.5 Hz threshold).

So even a *real* Icarus arm would have been bounded by:
- Icarus's own location capability being demonstrated at **n=1**, not n=8;
- the raw n=8 evidence being **unrecoverable** and explicitly **not confirmatory**;
- the dossier's warning that "readout activity alone ≠ learned retrieval" (innate GNG318 fires MN9 at 72–79 Hz *without* any association).

**A6 was never capable of establishing "Icarus cannot independently provide equivalent memory" even if it had run correctly.** The claim needed a real substrate at a scale Icarus has not demonstrated. A stand-in in a 56-unit preregistered matrix gave the appearance of a test.

---

## 3. The three dossiers' contribution statements, updated against V5.1

| Substrate | Dossier's own claim | What V5.1 adds | What V5.1 does **not** add |
|---|---|---|---|
| **ALS** | causal within-episode working memory; the state carries and causally uses the computed answer; donor substitution flips behaviour (1.000) | **The first demonstration of the ALS contributing causally to a task-level decision inside a real cognitive loop** (A1 8/8 vs A2 0/8, p = 0.0078125; A3 corrupts content → confident wrong action → failure) | Nothing about general reasoning, planning, goal management, reward-driven action selection, or cross-execution persistence (all absent from the codebase) |
| **Icarus** | bounded associative learning with located, certifiable retention and selective erasure; retrieval verified by cue-keyed acquisition + wrong-cue discrimination | **Nothing — the real substrate was not used in V5.1** | Any claim about Icarus's contribution, superiority or insufficiency inside the loop |
| **Hybrid (coordinator)** | integrates heterogeneous substrates behind versioned contracts; Stage 2 verdict B | **The decision-selection link is now demonstrated causally**: with the read-back the target is the truth cell; without it, `None`. The coordinator converted retrieved information into a verified successful action, 8/8 | Nothing about general reasoning, multi-step planning, autonomous goals, or unified cognition. The coordinator still owns all of those, and none is demonstrated |

**Net: the collective evidence now supports exactly one substrate's loop-level contribution (ALS), and it sharpens the coordinator's role from "integration is claimed" to "one specific information→action link is causally demonstrated".**

---

## 4. The architectural pattern across three protocols — one failure, three forms

| Protocol | What was validated | What was not connected |
|---|---|---|
| **V5** | six gates, all PASS | the experimental runner's components (ALS untrained, no decoder, circular acquisition) |
| **V5.1** | G7 exercising the **production** pathway on the real A1 arm | **A4's** manipulation (helper defined, never called) and **A6's** substrate (a stand-in labelled as Icarus) |
| **Both** | individual components | the arms that carry the *specificity* and *cross-substrate* claims |

**The generalisable lesson, stated once:** *validating the main execution pathway does not establish that every experimental condition has been correctly implemented.* V5.1's G7 was a genuine advance — it closed exactly the failure V5 had exposed — and it still did not catch two defective arms, because G7 covered one arm and no gate covered A4's or A6's path.

**The design rule that follows:** a gate that exercises the production pathway must cover **every manipulation path the experiment uses**, and every arm must record evidence that it ran the condition its label claims — `memory_manipulation.applied` for A4, and a **substrate-identity marker** (the real adapter's contract version / footprint / Hz) for A6. Both are cheap. The per-unit diagnostic record already surfaced A4; a substrate-identity field would have surfaced A6 in the same pass.

**Note on the pattern's provenance:** this is now a *third* protocol in which the specific claims are weaker than the general claims. It is a harness-design issue, not a substrate-capability issue — both substrates behaved as their dossiers describe.

---

## 5. What the collective evidence supports, and what it does not

### Supported

1. **Trained ALS state provides causally useful, content-specific memory that enables successful task completion when the relevant information is unavailable through ordinary perception or the environment.** (V5.1, 8/8 vs 0/8, p = 0.0078125; A3 corrupts content → confident wrong action → failure.)
2. **The Hybrid coordinator is the decision-maker, and that link is now causally demonstrated.** (Target = decoded cell with the read-back; `None` without it.)
3. **The ALS's content-specificity is established at the substrate level** (donor substitution: different-answer donor → followed, 1.000) and **is consistent with the system-level A3 result** (blanked state → confidently wrong cell → failure).
4. **The architecture's core thesis — specialised substrate supplies information, coordinator converts it to action — has one experimentally verified instance.**

### Not supported

1. **Substrate specificity at the loop level (H3).** A4 void; and the ALS dossier narrows the question to coordination fidelity rather than substrate content.
2. **Anything about Icarus's contribution.** A6 did not run Icarus; and Icarus's own location capability is n=1 with unrecoverable raw n=8 evidence.
3. **ALS superiority to any other substrate.**
4. **General reasoning, multi-step planning, autonomous goal management, unified cognition, AGI.** All absent from the ALS codebase by its own dossier; the coordinator owns them and none is demonstrated.
5. **M1 qualification. SiR Level 2.** Both unchanged.

---

## 6. What this suggests for the next phase — as questions, not as a plan

The owner has directed that attention shift from *proving components connect* to *understanding what the combined evidence reveals*. The three-codebase view makes three specific things legible that were not before:

**(a) The specificity question is smaller than it was, and differently located.** The ALS's content-specificity is already established in its own dossier. What is unestablished is whether the **loop** is faithful to whatever the substrate returns. That is a coordinator-side question — and it is testable with the ALS alone, without a second substrate.

**(b) The Icarus arm needs a real substrate, or the claim needs to be withdrawn.** A cross-substrate comparison is scientifically valuable — it is what separates "this substrate contributed" from "some memory contributed" — but it requires the real substrate at a scale Icarus has not demonstrated. Until then, the honest position is that the cross-substrate question is **open by measurement design**, not by negative result.

**(c) The harness must cover every arm's manipulation path before another 56-unit run is worth authorizing.** Not as a new gate for its own sake, but because the evidence shows two arms can be silently mis-implemented while every gate passes. The V5.1 gates were strong; they were simply not *wide* enough.

**No new experiment is proposed here.** These are the questions the collective view makes visible; the protocol, scope and authorization for any next run remain the owner's decision, and this document authorizes nothing.

---

## 7. Integrity

This synthesis is **read-only**. It read three dossiers, one execution report, one findings record and the V5.1 unit evidence; it wrote one new document. It changed **no** source, no frozen package, no execution evidence and no dossier.

- V5.1 frozen package: 94/94 pins verify, `execution_authorized: false`.
- V5.1 execution evidence: unmodified (`attempts.jsonl 4267ef97…`, `units.json 62523c88…`).
- V5 failed execution: unmodified (`c74284fd…`, `52a03ac4…`).
- V4 historical execution: unmodified (`31a8c6ee…`).
- ALS, Icarus and Hybrid substrate repositories: unmodified by this work.

**M1 remains NOT QUALIFIED. SiR remains Level 1.**
