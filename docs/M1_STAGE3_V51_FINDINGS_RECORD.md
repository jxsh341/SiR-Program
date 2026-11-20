# M1-STAGE3-V5.1 — Findings Record

**Protocol:** M1-STAGE3-V5.1 · **Status:** COMPLETED HISTORICAL EVIDENCE · **Date:** 2026-11-16
**Owner-adjudicated (2026-11-16).** This record fixes the scientific status of the V5.1 execution and is not reopened by later work.

---

## 1. Hypothesis status

| | Hypothesis | Status |
|---|---|---|
| **H1** | **Memory necessity** — trained ALS memory is causally necessary for the tested memory-dependent task | **SUPPORTED** |
| **H2** | **Causal use of retrieved information** — retrieved content determines action selection and successful completion | **SUPPORTED** |
| **H3** | **Substrate specificity** — the benefit depends on the *correct* learned association, not merely a non-empty memory state | **NOT ESTABLISHED** (A4 void) |

**M1 remains NOT QUALIFIED. SiR remains Level 1.** No qualification change follows from this result.

---

## 2. H1 — memory necessity: SUPPORTED

| Comparison | Result | Exact p |
|---|---:|---:|
| A1 intact ALS vs A2 ALS off | 8/8 vs 0/8 | 0.0078125 |
| A1 intact ALS vs A3 blanked at retrieval | 8/8 vs 0/8 | 0.0078125 |

Every paired seed favoured A1. p = 0.0078125 is the minimum attainable two-sided exact p at n = 8 — perfect separation.

The system completes the task when trained ALS memory is available, and does not when ALS is disabled or its retrieved information is blanked.

---

## 3. H2 — causal use: SUPPORTED

In **all eight** A1 experiments the complete pathway was verified from the unit's own recorded evidence:

1. ALS retrieved a location.
2. The retrieved location matched environmental ground truth.
3. The coordinator selected that location.
4. Without the read-back, the target was `None`.

**Stored information → retrieval → decision selection → successful action.**

This is stronger than a correlation between memory and performance: it demonstrates a specific computational pathway.

**A3 strengthens the interpretation.** Blanking the memory did not merely make the system "forget that it had memory" — it produced an **incorrect decoded location** (`[2,4]` on every seed, adjacent to the true cell), and the agent then exhausted its action budget at that wrong location (`failure_budget_exhausted:NOTHING_TO_PICK`). The outcome depends on **the information delivered through the interface**, not on merely activating it.

---

## 4. H3 — substrate specificity: NOT ESTABLISHED

A4 was designed to determine whether the benefit depends on the correct association or merely on having a non-empty memory state. **The manipulation was never applied** — all 8 units record `{"requested": "shuffled", "applied": "none", "step": null}`, and A4 behaved identically to A1.

A4's 8/8 **cannot** be read as evidence that shuffled memory works. **A4 is void: no retrospective correction, reinterpretation or silent substitution.**

The open question stands: *does successful performance depend on the specific learned association, or could another non-empty memory representation produce the same benefit?*

Calibration probes indicate the shuffle mechanism itself works (a donor state names a different cell), but **calibration is not experimental evidence**.

---

## 5. What must not be claimed

| Claim | Status |
|---|---|
| ALS memory contributes causally to task completion | **Supported** |
| Retrieved information influences action selection | **Supported** |
| Correct retrieval is necessary under the tested conditions | **Supported** |
| ALS is superior to every alternative memory substrate | Not established |
| Icarus cannot independently provide equivalent memory | Not established |
| Unified cognitive intelligence demonstrated | Not established |
| M1 qualification achieved | **No** |
| SiR Level 2 achieved | **No** |

**The experiment establishes a meaningful component-level integration result, not unified cognition.**

---

## 6. A5 — the endpoint semantics, not a failure

A5 scores 0/8 on `md_complete` because the endpoint requires `complete_after_perturbation`, which is **unsatisfiable by construction** when there is no perturbation. The A5 **task itself completed 8/8** (`complete=True`).

A5 is the **control** condition — it establishes the unperturbed ceiling and shows the intervention is necessary. It is not evidence of recovery, and its primary-endpoint 0/8 is the endpoint working as written.

---

## 7. Preserved limitations (unchanged)

**A — Fixed-horizon memory.** The ALS is held at the frozen horizon. This tests retrieval under a controlled delay, not indefinite persistence or unrestricted temporal continuity.

**B — Calibration versus experimental generalization.** The experimental results are the independent evidence. G3/G7's calibration-seed sharing does not substitute for them.

**C — G7's limited coverage.** G7 validated one seed through one arm — and **this run demonstrates the consequence concretely**: the one arm G7 did not cover (A4) had a wiring defect no gate could see. The per-unit diagnostic record surfaced it (`memory_manipulation.applied == "none"` in all 8 units) — exactly the detection mechanism this limitation predicted would be needed.

---

## 8. Evidence

| SHA-256 (first 16) | File |
|---|---|
| `dcb08710ca67b68d` | `results/m1_stage3_v51/FROZEN_PROTOCOL_MANIFEST.json` (94 pins, `execution_authorized: false`) |
| `9a5ae417ec4f9b7b` | `authorization/v51_execution_authorization_2026-11-16.json` |
| `4267ef970643ae7a` | `results/m1_stage3_v51/execution/attempts.jsonl` (112 entries: 56 begin + 56 end) |
| `62523c88e686339a` | `results/m1_stage3_v51/execution/units.json` |
| `99326780d83bee3c` | `audit/v51_execution_20261116/v51_exec.log` |
| `2e881bc7244484b5` | `audit/v51_execution_20261116/analysis_v51_output.txt` |

Full report: `docs/M1_STAGE3_V51_EXECUTION_REPORT.md`.
Analysis script (re-runnable against the preserved evidence): `audit/v51_execution_20261116/analysis_v51.py`.

**Do not re-run the 56 units.** The executor ran once, under a single authorization, and the evidence is final. Any future work on the specificity question is a **new protocol** with its own package, gates and authorization.

---

## 9. The architectural lesson

A pattern across two protocols:

- **V5:** individually validated components were not correctly connected in the experimental runner.
- **V5.1:** the main production pathway worked, but a separate experimental arm's manipulation was never connected.

**Validating the main execution pathway does not establish that every experimental condition has been correctly implemented.** These are related failures at different levels, and they are recorded here so that future experimental harnesses — particularly ones where different arms require different manipulation paths — are designed against them.


---

# ADDENDUM A — A6 adjudication (2026-11-16)

**This addendum is appended to, and does not replace, the record above.** The frozen package, the execution evidence and the numerical results are untouched; `results/m1_stage3_v51/execution/attempts.jsonl` (`4267ef97…`) and `units.json` (`62523c88…`) remain exactly as produced.

## A6 is VOID as an Icarus substrate comparison

The A6 arm (`e2e-md-icarus-only`) was executed with `src/m1/stage3_matrix_v51.py::_FakeIcarus` — a **read-only stand-in**, not the real substrate. `RealIcarusAssociativeMemory` appears **nowhere** in `stage3_matrix_v51.py`, `scripts/v51_execute.py` or `src/m1/v51_coordinator.py`.

Consequently:

- **No real Icarus associative-memory operation was performed.**
- **No connectome-derived memory was acquired or retrieved.**
- **No neural activity or substrate evidence was recorded** — the A6 journals contain no footprint hash, no drive, no readout Hz, no spike counts, no GNG/MN9 reference.
- The stand-in returned the **string** `"L_A"`, which the coordinator resolved through `location_mapping.CANONICAL_CELLS['L_A']` to the **fixed** cell `(3,4)` — identical on all 8 seeds, and the **wrong** cell on all 8 (truths `[1,4] [6,4] [3,5] [7,4] [5,5] [4,5] [4,4] [4,4]`).

**Therefore A6's 0/8 cannot be interpreted as evidence against Icarus.** It measures the stand-in's wrongness, not Icarus's capability.

## The A1-versus-A6 McNemar comparison is WITHDRAWN as a scientific contrast

The numerical result (b = 8, c = 0, p = 0.0078125) is **preserved as historical execution evidence** — it accurately describes the recorded outcomes of the recorded runs. But it **cannot support a substrate comparison**, because the experimental manipulation in the A6 arm did not represent the claimed substrate.

**Withdrawn as a scientific claim:** any inference from A1-vs-A6 about ALS relative to Icarus, about Icarus's insufficiency, or about the relative value of the two substrates.

**Not withdrawn:** the A1, A2, A3, A5 and A7 contrasts, and the H1 and H2 findings. None of them depends on A6.

**No inference about Icarus capability is permitted from A6**, in either direction. The cross-substrate question remains **open by measurement design**, not by negative result — and per Addendum B it is *partly* answerable from evidence that already exists.

## Why the claim was never available from this run

Even a correctly-implemented real-Icarus A6 arm could not have established "Icarus cannot independently provide equivalent memory":

- Icarus's location encoding is characterised for **four** location cues (L_A–L_D), at **n = 1** each (ICA-M1-1 Phase C).
- The task's resource cell varies across seeds; only **3 of 8** seeds fall inside Icarus's four characterised cells.
- Icarus's n = 8 replication is a **historical report only** — raw JSONs unrecoverable, authorization unresolved, explicitly **not confirmatory evidence**.

The claim required a real substrate at a scale Icarus has not demonstrated. A stand-in in a 56-unit preregistered matrix gave the appearance of a test.

## Addendum A does not change

- The frozen package (94 pins, `execution_authorized: false`).
- The execution evidence.
- H1 (necessity) — **SUPPORTED**.
- H2 (causal use) — **SUPPORTED**.
- H3 — **NOT ESTABLISHED**, and now more precisely decomposed in Addendum B.
- **M1 NOT QUALIFIED. SiR Level 1.**

---

# ADDENDUM B — H3 decomposed, and the three open questions answered from existing evidence (2026-11-16)

**No new experiment was run.** Every statement below is derived from evidence that already exists: the preserved V5.1 unit evidence, the ALS dossier's causal-substitution experiments, and Icarus's characterised cue set. Read-only analysis.

## B1. H3 is no longer one question

The original H3 — *does the benefit depend on the specific learned association rather than merely on a non-empty memory state?* — conflates two capabilities that the collective evidence separates cleanly:

| # | Question | Status | Source |
|---|---|---|---|
| 1 | Does ALS state contain behaviourally relevant content? | **Strongly supported** | ALS dossier §4.2-A/B (held-out decode ≈ 1.000; instance features absent from the state) |
| 2 | Does behaviour follow substituted ALS content? | **Demonstrated** | ALS dossier §4.2-D, 18 condition-seeds: same-answer donor → correct 1.000; **different-answer donor → followed 1.000**; zero state → chance |
| 3 | Does the Hybrid coordinator use retrieved content? | **Supported** | V5.1: decoded cell == coordinator target == truth, 8/8; target `None` without the read-back |
| 4 | Does the Hybrid coordinator faithfully consume **arbitrary alternative** substrate outputs? | **SUPPORTED FOR THE THREE OBSERVED CASES** — see B2 | V5.1 A6's *behaviour*, not its verdict |
| 5 | Can real Icarus memory independently support the same task? | **Not established** — see B3 | Icarus dossier + the task's cell distribution |

## B2. Question 4 is answerable from existing evidence: the coordinator is a FAITHFUL consumer

> **QUALIFICATION (owner, 2026-11-16 — carried forward verbatim).** Three observations demonstrate **consistent adoption** of substrate outputs. They do **not** demonstrate **universal** consumption of arbitrary outputs. The conclusion is scoped to the cases observed: A1 (correct ALS content), A3 (incorrect ALS content), A6 (a different substrate's incorrect content). It is not a general claim about Hybrid's consumption of every possible substrate output, and it must not be read as one.

A6's *outcome* is void, but its *trajectory* is a valid observation of the coordinator's consumption behaviour, because the stand-in's output was a well-formed location that the coordinator could evaluate.

| Arm | Substrate output | Coordinator's target | Adopted it? |
|---|---|---|---|
| A1 | ALS decoded `[1,4]` (correct) | `[1,4]` | **yes** |
| A3 | ALS decoded `[2,4]` (**wrong**) | `[2,4]` | **yes** |
| A6 | stand-in `[3,4]` (**wrong**) | `[3,4]` | **yes** |

In **every** case the coordinator adopted the substrate's output without correcting, overriding or sanity-checking it. A6's stop reason was `GOAL_UNREACHABLE:resource_unreachable` — a **planner-level** reachability rejection, not a coordinator-level correction of substrate content.

**So, for the three observed cases, the answer to question 4 is affirmative: the Hybrid coordinator faithfully consumes what these substrates returned.** It did not protect the system from a wrong memory. This was visible in the V5.1 evidence all along, and it is the reason the A3 result is scientifically valuable: A3 is the *demonstration* of the property, not an accident of it. **The scope is the three cases; universal consumption is not established.**

**Consequence for A4.** A4 as designed would have tested whether the *loop* follows a shuffled ALS state to a wrong cell. Given B2, the predicted outcome is now known in advance: **it would have followed it.** A4 remains void — but the question it was built to answer is largely answered by B2 and by the ALS's own substitution experiments.

## B3. Question 5: what a real-Icarus arm would require

The task's resource cell across the 8 seeds is `[1,4] [6,4] [3,5] [7,4] [5,5] [4,5] [4,4] [4,4]` — **7 distinct cells**. Icarus characterises **four** location cues (L_A `(3,4)`, L_B `(4,4)`, L_C `(3,5)`, L_D `(1,5)`) at **n = 1** each.

Only **3 of 8** task seeds fall inside Icarus's characterised set. A real-Icarus arm would require acquisition and retrieval for cells Icarus has **not** characterised, at a replication scale Icarus's own dossier marks as **not confirmatory**.

**This is a substrate-capability boundary, not an integration finding.** The honest position: the cross-substrate question is **open by measurement design** — Icarus's characterised regime does not cover the task's requirement — and no amount of Hybrid-side work changes that.

## B4. The two-stage property, verified end to end

*Representation determines retrieved content; retrieved content determines downstream behaviour.*

**Stage 1 — representation → content (ALS, V5.1, 8/8):** encoded cell → decoded cell, matched on every seed: `[1,4] [6,4] [3,5] [7,4] [5,5] [4,5] [4,4] [4,4]`.

**Stage 2 — content → target → outcome (V5.1):**

| Arm | Content | Coordinator target | Outcome |
|---|---|---|---|
| A1 | `[4,4]` (correct) | `[4,4]` | **COMPLETE** |
| A3 | `[2,4]` (**wrong**, margin 0.99) | `[2,4]` | **FAIL** — `failure_budget_exhausted:NOTHING_TO_PICK` at the wrong cell |

**Substrate-level half (ALS dossier, cited):** same-answer donor → correct 1.000; different-answer donor → **followed** 1.000; zero state → chance.

**The ALS's own experiments already establish content-determines-behaviour at the substrate level; V5.1 establishes it at the integration level, including the consequences of confidently incorrect retrieval.** The two together separate two capabilities that are often conflated: *can a subsystem encode and retrieve information* (ALS: strong evidence) and *can the larger system faithfully use what it retrieves* (V5.1: now evidenced, including the failure case).

## B5. What Addendum B does and does not change

**Does not change:** the frozen package, the execution evidence, H1 (SUPPORTED), H2 (SUPPORTED), H3 (NOT ESTABLISHED), **M1 NOT QUALIFIED**, **SiR Level 1**.

**Does change:** the *precision* of the open questions. H3 is decomposed into five sub-questions, of which **one is newly answered** (Q4: the coordinator is a faithful consumer) and **one is bounded by substrate capability rather than by integration** (Q5: Icarus's characterised regime does not cover the task). The remaining genuinely open item is narrower than H3 was: *whether an alternative substrate could carry this task* — which requires Icarus-side work, not Hybrid-side work.

## B6. The general experimental-integrity principle (from the owner's assessment)

| Experiment | Failure |
|---|---|
| V5 | components validated individually, incorrectly connected in the runner |
| V5.1 A4 | the shuffling mechanism existed but was never invoked |
| V5.1 A6 | the real Icarus substrate was replaced by a stand-in |

G7 was a meaningful improvement — it validated the production pathway it exercised. **An experimental arm must prove that its intended manipulation actually occurred, not merely that the arm executed successfully.**

For future experiments, every arm needs **condition-specific execution evidence**:

1. actual substrate identity
2. manipulation requested
3. manipulation applied
4. resulting state or content
5. evidence that the intended state reached the coordinator
6. outcome measured against ground truth

This is a **general experimental-integrity principle**, not a SiR-specific implementation requirement.


---

# ADDENDUM C — Cycle closure, the trust finding, and the standing experimental-integrity requirement (2026-11-16)

**Appended, not rewritten.** The frozen package, the execution evidence and every numerical result remain exactly as produced.

## C1. Q4's scope, stated as a limitation

**Q4 is SUPPORTED FOR THE THREE OBSERVED CASES, not universally.** Three observations (A1 correct ALS content, A3 incorrect ALS content, A6 a different substrate's incorrect content) demonstrate *consistent adoption* of substrate outputs. They do not establish that Hybrid adopts **every** possible output. This distinction is preserved and the claim is not strengthened beyond the evidence.

## C2. The trust finding — the signal exists, is recorded, and is currently discarded

The ALS read-back **already computes a confidence signal** — the decoder's `margin`. It is recorded in every read-back entry, and in V5.1 it cleanly separated correct from incorrect content:

| | margins (8/8 seeds) |
|---|---|
| **A1 correct content** | 0.9916, 0.9942, 0.9913, 0.9970, 0.9981, 0.9870, 0.9876, 0.9876 |
| **A3 incorrect content** | 0.0895 (all eight) |

A threshold in the gap between ~0.09 and ~0.99 would have discriminated them. **The frozen threshold was `0.0`**, so every positive margin passed and the wrong cell was adopted exactly as the right one.

**This is a fact about the design, not a defect.** The threshold was preregistered and frozen before the experimental seeds, and G3 selected `threshold = 0.0` on **calibration** data where held-out location accuracy was **1.0** — there was nothing on calibration to motivate a non-zero threshold, because calibration never contained a corrupted-memory case. **The design had no reason to distrust a signal that had never been wrong in front of it.**

This is a precise statement about the architecture: **the trust signal exists, is measured, is recorded, and is currently discarded** — and it is also a demonstration that an unexamined threshold is not the same as a validated one.

> **SCOPE OF THE MARGIN EVIDENCE (owner, 2026-11-16 — a limit on the finding, not a strengthening of it).**
> The margin's discriminative value was demonstrated **in these particular conditions**: a correct cue-code memory against a *blanked* (corrupted-by-erasure) memory, within one task, at one frozen delay, under one trained checkpoint, over 8 seeds.
>
> **It is NOT established that margin is a universally reliable confidence measure.** Its behaviour is untested under arbitrary corruption, under ambiguity, and under distribution shift. The A3 case was a *specific* corruption (state blanked at the retrieval moment); a donor-substituted state, a partially-decayed state, or an ambiguous-but-plausible location could produce a different margin profile. **A future trust policy must not be built on the assumption that margin separates correct from incorrect content in general** — that is exactly what a future protocol would have to establish on its own evidence before relying on it.

## C3. The research question the evidence makes visible

> **How should SiR distinguish between information that a subsystem reports and information that the integrated system should trust?**

Candidate mechanisms, recorded **as implications of the existing evidence, not as demonstrated SiR capabilities**: confidence calibration · source provenance (`contract_version`, `state_digest` are recorded but unused) · contradiction detection · cross-subsystem verification · uncertainty-aware action selection. **None is implemented. None is demonstrated. Nothing is authorized.**

## C3a. Three separate research questions — preserved, not combined

**Research directions, not authorizations** to change code or begin experiments. Kept **separate** rather than folded into one broad integration experiment, because each has a different responsible area and a different kind of prerequisite.

| Research question | Responsible area | What needs to be established |
|---|---|---|
| **Can Icarus provide sufficiently general, located associative memory for the task?** | **Icarus** | Capability and coverage beyond the existing four-cue characterization |
| **How should SiR interpret uncertain or potentially misleading memory?** | **Hybrid architecture** | A principled trust and arbitration policy |
| **Can the cognitive mechanisms operate as one coordinated system?** | **SiR integration** | Multiple capabilities interacting causally in an end-to-end task |

**Why they must stay separate.** The first is a **substrate-capability** question: it needs Icarus-side work (more characterised location cues, at a confirmatory replication scale) and no amount of Hybrid-side work changes the answer. The second is a **design** question: it needs a decision about what the coordinator should believe and why, before any implementation. The third is an **integration** question: it needs more than one mechanism in causal interaction, which presupposes the first two have something to contribute. Running them as one experiment would confound which capability failed and would reproduce exactly the harness weakness C4 addresses.

**The dependency order is: capability → design → integration.**

---

## C4. The general experimental-integrity principle is now a STANDING REQUIREMENT

> **An experimental arm must prove that its intended manipulation actually occurred, not merely that the arm executed successfully.**

Promoted from a lesson of V5 and V5.1 to a **permanent requirement for every future SiR experiment**. Required evidence, per arm:

1. actual substrate identity
2. manipulation requested
3. manipulation applied
4. resulting state or content
5. **evidence that the intended state reached the coordinator**
6. outcome measured against ground truth

Item 5 is what V5.1 lacked for A4 and A6, and it would have caught both: a manipulation never applied (A4) and a substrate never constructed (A6) are both invisible to a status field.

## C5. Cycle closure

**V5.1 is closed as a completed historical experiment.** No V5.2 is proposed. The open questions are mostly not Hybrid-side (Q5 needs Icarus-side capability; the trust question needs a design decision about what the coordinator should believe), and the harness lesson generalises beyond SiR. The next architectural phase should follow the reassessment, not precede it.

**H1 SUPPORTED · H2 SUPPORTED · H3 NOT ESTABLISHED (Q4 supported for the three observed cases; Q5 unresolved by measurement design).**

**M1 remains NOT QUALIFIED. SiR remains Level 1.**
