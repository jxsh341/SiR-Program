# SiR — V5.1 Research Cycle Closure and Architectural Reassessment

**Status:** V5.1 research cycle **CLOSED**. This document reassesses the SiR architecture in light of the collective findings. **No new experiment is proposed or authorized.**
**Date:** 2026-11-16 · **Trigger:** the owner's directive to close the cycle and reassess the architecture itself.

**Sources (read-only, unmodified):** `docs/M1_STAGE3_V51_FINDINGS_RECORD.md` (Addenda A, B) · `docs/M1_STAGE3_V51_EXECUTION_REPORT.md` · `docs/SIR_THREE_CODEBASE_COLLECTIVE_ANALYSIS.md` · `docs/SIR_RESEARCH_DOSSIER_ARCHITECTURE.md` · ALS dossier · Icarus dossier · the preserved V5.1 unit evidence.

---

## 1. The five scientific conclusions

| # | Question | Conclusion |
|---|---|---|
| **Q1** | Does ALS contain behaviourally relevant information? | **Supported** |
| **Q2** | Does behaviour follow substituted ALS content? | **Demonstrated** |
| **Q3** | Does Hybrid use retrieved information in action selection? | **Supported** |
| **Q4** | Does Hybrid faithfully consume different substrate outputs? | **Supported for the three observed cases** — *not* a demonstration of universal consumption of arbitrary outputs |
| **Q5** | Can real Icarus memory support this task? | **Unresolved**; existing measurement coverage is insufficient |

**A6 is VOID as an Icarus substrate comparison, and the A1-versus-A6 McNemar comparison is withdrawn as a scientific contrast.** The A6 arm ran `_FakeIcarus` — a read-only stand-in — not the real substrate; no connectome-derived memory was acquired or retrieved and no neural activity was recorded. The numerical result is preserved as historical execution evidence, but no inference about Icarus capability is permitted from A6 **in either direction**. See `docs/M1_STAGE3_V51_FINDINGS_RECORD.md` Addendum A. **This does not affect the architectural conclusion below**: A6's *trajectory* is a valid observation of the coordinator's consumption behaviour, which is what Q4 rests on.

**The Q4 qualification is deliberate and is carried forward verbatim.** Three observations (A1 correct ALS content, A3 incorrect ALS content, A6 a different substrate's incorrect content) demonstrate *consistent adoption* of substrate outputs. They do not establish that Hybrid would adopt **every** possible output — only that it adopted these three, including two it had no way to detect as wrong. The distinction between "consistent across the cases observed" and "universal" is preserved, and the claim is not strengthened beyond the evidence.

**Q5 is unresolved by measurement design, not by negative result.** Icarus characterises four location cues at n = 1 each; only 3 of 8 task seeds fall inside that set; its n = 8 replication is explicitly not confirmatory. No Hybrid-side work changes that.

---

## 2. The architectural finding: behaviour is partly determined by subsystem information content

This is the substantive result of the cycle, and it is stronger than "ALS and Hybrid communicate successfully."

### Stage 1 — Substrate computation

ALS stores and retrieves information. **Its behaviour follows the content of its internal state**, including when that state is deliberately substituted (ALS dossier §4.2-D, 18 condition-seeds: same-answer donor → correct 1.000; **different-answer donor → followed 1.000**; zero state → chance).

### Stage 2 — System-level computation

Hybrid consumes the retrieved information and uses it to select actions.

### The two stages are now connected experimentally

| Representation | → Retrieval | → Action | → Outcome |
|---|---|---|---|
| **Correct** | correct cell | correct target | **COMPLETE** (8/8) |
| **Incorrect** | wrong cell `[2,4]`, margin 0.090 | target `[2,4]` | **FAIL** — `failure_budget_exhausted:NOTHING_TO_PICK` at the wrong cell |

> **The cognitive system's behaviour is partly determined by the information content of its internal subsystems — not merely by the existence of those subsystems.**

This separates two capabilities that are often conflated: *can a subsystem encode and retrieve information* (ALS: strong evidence) and *can the larger system faithfully use what it retrieves* (now evidenced, including the consequences of confidently incorrect retrieval).

---

## 3. A new architectural risk, now visible: the trust problem

The coordinator's faithful consumption is **simultaneously an advantage and a vulnerability**.

**The advantage.** The integration layer can use information from heterogeneous substrates without needing to understand their internal implementations. That is the modularity thesis working.

**The vulnerability.** Incorrect, stale or misleading information propagates **directly into action selection**, with no intervening check.

### The trust gap is concrete in the existing evidence, not hypothetical

The ALS read-back **already computes a confidence signal** — the decoder's `margin`, the distance to the runner-up cell in the decoded space. It is **recorded in every read-back entry**. And in V5.1 it cleanly separated correct from incorrect content:

| | margins (8/8 seeds) |
|---|---|
| **A1 correct content** | 0.9916, 0.9942, 0.9913, 0.9970, 0.9981, 0.9870, 0.9876, 0.9876 |
| **A3 incorrect content** | 0.0895 (all eight) |

**A threshold in the gap between ~0.09 and ~0.99 would have discriminated them.** The frozen threshold was **0.0**, so every positive margin passed, and the wrong cell was adopted exactly as the right one.

**This is a fact about the design, not a defect.** The threshold was preregistered and frozen before the experimental seeds, and G3 selected `threshold = 0.0` on **calibration** data where held-out location accuracy was **1.0** — there was nothing on calibration to motivate a non-zero threshold, because calibration never contained a corrupted-memory case. The design had no reason to distrust a signal that had never been wrong in front of it.

**So the trust signal exists, is measured, is recorded, and is currently discarded.** That is a precise and actionable statement about the architecture — and it is also a demonstration of why an unexamined threshold is not the same as a validated one.

> **SCOPE OF THE MARGIN EVIDENCE (owner, 2026-11-16 — a limit on the finding, not a strengthening of it).**
> The margin's discriminative value has been demonstrated **in these particular conditions**: a correct cue-code memory against a *blanked* (corrupted-by-erasure) memory, within one task, at one frozen delay, under one trained checkpoint, over 8 seeds.
>
> **It is NOT established that margin is a universally reliable confidence measure.** Its behaviour is untested under arbitrary corruption, under ambiguity, and under distribution shift. In particular, the A3 case was a *specific* corruption (state blanked at the retrieval moment); a donor-substituted state, a partially-decayed state, or an ambiguous-but-plausible location could produce a different margin profile. **A future trust policy must therefore not be built on the assumption that margin separates correct from incorrect content in general** — that assumption is exactly what a future protocol would have to establish, on its own evidence, before it is relied upon.

### The research question this raises

> **How should SiR distinguish between information that a subsystem reports and information that the integrated system should trust?**

Candidate mechanisms, recorded **as implications of the existing evidence, not as demonstrated SiR capabilities**:

- **Confidence calibration** — the margin exists and separates correct from incorrect content in the observed cases; whether it generalises beyond a corrupted-memory state is untested.
- **Source provenance** — the read-back records `contract_version` and `state_digest`; the coordinator does not currently use them to weigh trust.
- **Contradiction detection** — the coordinator never cross-checks a substrate's answer against any other channel.
- **Cross-subsystem verification** — the two substrates have no direct channel; all exchange passes through the coordinator.
- **Uncertainty-aware action selection** — the coordinator's decision path consumes `value` and ignores `margin`.

**None of these is implemented, none is demonstrated, and this document authorizes nothing.** They are the questions the evidence makes visible.

---

## 4. The general experimental-integrity principle — now a standing requirement

> **An experimental arm must prove that its intended manipulation actually occurred, not merely that the arm executed successfully.**

This is promoted from a lesson of V5 and V5.1 to a **permanent requirement for every future SiR experiment**. It is recorded here, in `docs/M1_STAGE3_V51_FINDINGS_RECORD.md` §B6, and in the `sir-m1-stage3` skill.

### The pattern it addresses

| Experiment | Failure |
|---|---|
| V5 | components validated individually, but incorrectly connected in the runner |
| V5.1 A4 | the shuffling mechanism existed but was never invoked |
| V5.1 A6 | the real Icarus substrate was replaced by a stand-in |

G7 was a meaningful improvement — it validated the production pathway it exercised. **Validating the main execution pathway does not establish that every experimental condition is correctly implemented.**

### The required evidence, per arm

1. **actual substrate identity**
2. **manipulation requested**
3. **manipulation applied**
4. **resulting state or content**
5. **evidence that the intended state reached the coordinator**
6. **outcome measured against ground truth**

Item 5 is the one V5.1 lacked for A4 and A6, and it is the one that would have caught both: a manipulation that was never applied (A4) and a substrate that was never constructed (A6) are both invisible to a status field.

**The principle applies beyond V5.1 — to future ALS, Icarus and Hybrid experiments alike:**

> **A successful execution status cannot establish that the intended substrate or manipulation actually participated in the computation.**

This is the general statement; item 5 is its concrete implementation. It applies to every substrate arm in every future protocol, and to any future manipulation, not only memory manipulations.

---

## 5. What SiR now has — and the discipline it must keep

### Milestone status

| Milestone | Status |
|---|---|
| ALS learning and state manipulation | **Demonstrated** within bounded experiments |
| Icarus associative learning | **Demonstrated** within bounded experiments |
| ALS-to-Hybrid memory contribution | **Supported** |
| Content-dependent integration behaviour | **Supported** |
| Real Icarus-to-Hybrid memory contribution | **Not established** |
| Unified cognitive loop | **Not established** |
| M1 qualification | **Not achieved** |
| SiR Level 2 | **Not achieved** |

### What has been demonstrated computationally

**ALS:** relational computation over structured input (GNN, with degree-preserving controls); maintenance of a computed answer in a fixed-size recurrent state across blind distractor steps; causal state substitution; two acquisition routes into the same functional state; deterministic execution-state resume; read-only live inspection; a reliable reference baseline (23/23) within one registered task family.

**Icarus:** located, certifiable associative learning keyed by cue identity; selective and graded erasure; forgetting certification; closed-loop cue→probability conditioning; a bounded characterised acquisition regime with an absolute stability guard; wrong-cue discrimination as a criterion of learned retrieval.

**Hybrid:** the nine-stage cognitive loop; explicit state ownership; a hash-chained journal; bounded replan and failure loops with stop-and-report; content-hashed checkpoints; an append-only, fail-closed attempt ledger; hash-pinned external authorization; a preflight/executability-probe discipline; and — **now experimentally demonstrated** — the conversion of retrieved substrate information into a verified successful action.

### What has experimental support as an *interaction*

Exactly one, and it is the cycle's result:

> **A trained learning subsystem supplies information that the coordinator consumes to select an action that the environment verifies.** Measured on a real substrate, with the ALS's own trained checkpoint, under a controlled delay, with causal necessity (A1 8/8 vs A2 0/8, p = 0.0078125) and with the content-dependence of the coupling demonstrated in both directions (correct content → completion; corrupted content → confident failure at a wrong cell).

### What is missing

This is the part that must not be blurred. The following are **absent from the codebase or unevidenced**, not merely unproven:

- **General reasoning, multi-step compositional reasoning** — absent from ALS; no compositional battery in Icarus.
- **Multi-step autonomous planning and goal management** — the ALS's action selection is `argmax` over logits; no planner, goal store or arbitration exists there; the coordinator owns these and its own multi-step processing has not been demonstrated on a task requiring it.
- **Reward-driven action selection** — reward is recorded in ALS, never in the loss.
- **Persistent memory across executions** — ALS resets state per episode by design; Icarus has no cross-execution store; the coordinator's journal provides interim continuity only.
- **Cross-substrate evidence** — no second substrate has ever contributed to a task-level decision in a completed experiment. Q5 is unresolved.
- **Any unified-cognitive-loop claim** — the loop is implemented and tested at loop level on reference ports; its demonstrated behaviour on real substrates is one information→action link.
- **Trust arbitration between subsystems** — the trust problem in §3 is visible and unaddressed.

> **The discipline: a collection of functioning cognitive mechanisms is not a unified cognitive system.**
>
> SiR now has several mechanisms that demonstrably work, and **one** experimentally demonstrated interaction between them. The second is not implied by the first. The architecture dossier's original framing — three specialised substrates coordinated by an explicit loop, with the compositional hypothesis **unproven** — remains accurate; what has changed is that one link in the chain now has experimental support, and the question of whether the composition yields anything more than the sum of its parts is **still open**.

---

## 5a. Three separate research questions — preserved, not combined

These are **research directions, not authorizations** to change code or begin experiments. They are kept **separate** rather than folded into one broad integration experiment, because each has a different responsible area and a different kind of prerequisite.

| Research question | Responsible area | What needs to be established |
|---|---|---|
| **Can Icarus provide sufficiently general, located associative memory for the task?** | **Icarus** | Capability and coverage beyond the existing four-cue characterization |
| **How should SiR interpret uncertain or potentially misleading memory?** | **Hybrid architecture** | A principled trust and arbitration policy |
| **Can the cognitive mechanisms operate as one coordinated system?** | **SiR integration** | Multiple capabilities interacting causally in an end-to-end task |

**Why they must stay separate.** The first is a **substrate-capability** question: it needs Icarus-side work (more characterised location cues, at a confirmatory replication scale) and no amount of Hybrid-side work changes the answer. The second is a **design** question: it needs a decision about what the coordinator should believe and why, before any implementation. The third is an **integration** question: it needs more than one mechanism in causal interaction, which presupposes the first two have something to contribute. Running them as one experiment would confound which capability failed and would reproduce exactly the harness weakness §4 identifies.

---

## 6. Why no V5.2 is proposed

The evidence does not point at a next experiment; it points at an architectural question. Three reasons:

1. **The open questions are mostly not Hybrid-side.** Q5 requires Icarus-side capability (location cues beyond four, at a confirmatory replication scale). The trust question requires a design decision about what the coordinator should believe, not a wiring fix.
2. **The harness lesson generalises beyond SiR.** The experimental-integrity requirement in §4 is a standing design constraint, not a gate to be added to one more protocol.
3. **The scientifically interesting direction is now the architecture, not the next arm.** The most valuable available activity is to work out what computational functions have been demonstrated, what interactions have experimental support, and what is missing — which is what §5 does. **That work should precede, not follow, another 56-unit run.**

**Nothing here authorizes an experiment, a code change, or a re-run.** The 56 units were run once under a single authorization; the evidence is final.

---

## 6a. Three standing principles — preserved for all future work

These are **binding constraints on future SiR work**, not observations from this cycle. They are recorded here, in `docs/M1_STAGE3_V51_FINDINGS_RECORD.md` Addendum C, and in the `sir-m1-stage3` skill.

### 1. Uncertainty is measurable, but trust is not yet governed

The decoder's margin is an **available signal**, not a validated universal confidence measure. **SiR needs an explicit trust policy before that signal is allowed to influence any decision.**

Until such a policy exists, the margin is recorded-and-ignored by design, and **that is the correct state**. The margin must not be wired into the decision path as an interim measure — that would convert an unvalidated proxy into an operative one without the evidence to support it.

### 2. Substrate participation must be evidenced

An execution status is insufficient. **Every future experimental arm must establish that its intended substrate and manipulation actually reached the computation.** The six evidence items in §4 are the standard; item 5 is the one that closes the blind spot.

### 3. Integration must follow capability and design

Icarus capability, trust arbitration, and coordinated operation are **distinct questions with dependencies**. Integration is last: (1) Icarus capability and coverage → (2) trust arbitration policy → (3) coordinated operation. **Testing them together prematurely makes failures difficult to interpret.**

---

## 6b. The destination — Level 2 (Unified Cognitive Prototype)

**Our destination is Level 2 — Unified Cognitive Prototype.** The three standing principles are **not additional milestones for their own sake**; they exist to ensure that when Level 2 is reached, **something genuinely meaningful has been demonstrated**.

**Level 2's evidentiary bar is already defined** — it was not invented here. From `docs/M1_STAGE3_POST_EXECUTION_DECISION_TREE.md` Branch 5, Level 2 requires evidence for capabilities **NOT demonstrated even by a full Stage 3 PASS**:

- general reasoning
- general / episodic memory — persistent memory beyond the coordinator journal
- replicated acquisition beyond the single characterised configuration
- real-substrate A–E **outside** the bounded claim regimes
- any integrated-system claim **beyond** the seeded GridFetch / GNG521 regime

**And the standing conditions attached to it:**

> "Evidence needed before declaring Level 2: new preregistered experiments demonstrating those capabilities on real substrates, **each independently reviewed and separately authorized**, plus the audit checklist green on each package. Until then: no Level 2 claim, no AGI/frontier-intelligence claim, and **M1 acceptance ≠ Level 2**."

### How the dependency order serves this destination

The three standing principles are what keep the Level 2 claim from being hollow:

| Standing principle | How it protects the Level 2 claim |
|---|---|
| **Uncertainty before trust** | Level 2 must not be declared on a system that acts on unvalidated confidence signals. The trust policy is part of the demonstrated capability, not an implementation detail. |
| **Evidence before claims** | Level 2's bar is *evidence*, and an execution status is not evidence. A Level 2 claim resting on an unevidenced manipulation would be exactly the V5/V5.1 failure mode. |
| **Capability before integration** | Level 2 requires capabilities demonstrated **independently on real substrates**. Testing them together prematurely produces failures that cannot be attributed, which is how a Level 2 claim would end up resting on a coordination artefact rather than on capability. |

**"M1 acceptance ≠ Level 2" remains the governing distinction.** M1 is NOT QUALIFIED; Level 1 — Experimental Integration is the current state; Level 2 is the destination, and it is not close.

---

## 7. Closure and integrity

**V5.1 is closed as a completed historical experiment.** Its findings are recorded with the A6 adjudication applied (Addendum A) and H3 decomposed (Addendum B). The collective analysis is preserved read-only as first reported.

| Artifact | State |
|---|---|
| V5.1 frozen package | **INTACT — 94/94 pins**, `execution_authorized: false`, manifest `dcb08710…` |
| V5.1 execution evidence | **UNCHANGED** — `attempts.jsonl 4267ef97…`, `units.json 62523c88…` |
| V5 failed execution | **UNCHANGED** — `c74284fd…`, `52a03ac4…` |
| V4 historical execution | **UNCHANGED** — `31a8c6ee…` |
| ALS / Icarus repositories | **clean, 0 dirty files** |
| Authorization records | 13 — **no new one created** |

**H1 SUPPORTED · H2 SUPPORTED · H3 NOT ESTABLISHED (decomposed; Q4 answered for the observed cases; Q5 unresolved by measurement design).**

**M1 remains NOT QUALIFIED. SiR remains Level 1 — Experimental Integration.** Neither designation needs to change for these discoveries to matter.

**No further experiment or implementation is warranted until the next architectural decision is made. The next step is DESIGN, not another execution cycle** — determining what SiR should believe, how it resolves conflicting information, and how its independently demonstrated mechanisms cooperate. This document is the current architectural baseline.

**The next architectural decision should move us closer to Level 2 (Unified Cognitive Prototype) while respecting the dependency order established in §6a** — and Level 2's evidentiary bar is the pre-existing one in `docs/M1_STAGE3_POST_EXECUTION_DECISION_TREE.md` Branch 5, quoted in §6b. **The closure document, the findings record and the `sir-m1-stage3` skill must remain consistent; implementation changes must not silently weaken the scientific safeguards.**
