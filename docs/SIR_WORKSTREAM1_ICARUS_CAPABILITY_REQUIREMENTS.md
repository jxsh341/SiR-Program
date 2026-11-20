# SiR Workstream 1 — Icarus Capability Requirements and Evidence Gaps

**Workstream:** 1 of 4 (Icarus capability → trust arbitration → unified integration → Level 2 validation)
**Destination:** **Level 2 — Unified Cognitive Prototype**
**Status:** **Requirements and gap analysis only.** No experiment, code change, freeze or authorization is requested or implied by this document.
**Date:** 2026-11-16
**Decision origin:** owner's architectural decision, 2026-11-16 — *"Start with Icarus capability and coverage... establish precisely what Icarus must contribute to the eventual Level 2 system."*

**Principle governing this workstream (owner):** *Every capability developed from this point must have a traceable contribution to the Level 2 evidentiary requirements.* Section 6 is that traceability map.

---

## 1. Why Icarus capability is the correct first workstream

The Level 2 evidentiary bar is pre-existing — `docs/M1_STAGE3_POST_EXECUTION_DECISION_TREE.md` Branch 5. It requires evidence for capabilities **not demonstrated even by a full Stage 3 PASS**:

- general reasoning
- general / episodic memory — persistent memory beyond the coordinator journal
- replicated acquisition beyond the single characterised configuration
- real-substrate A–E **outside** the bounded claim regimes
- any integrated-system claim **beyond** the seeded GridFetch / GNG521 regime

**And it fixes the standing conditions:** *"new preregistered experiments demonstrating those capabilities on real substrates, **each independently reviewed and separately authorized**, plus the audit checklist green on each package. Until then: no Level 2 claim, no AGI/frontier-intelligence claim, and **M1 acceptance ≠ Level 2**."*

**The dependency order is not negotiable, and this workstream's position in it is structural:**

> *Capability before integration* — Level 2 requires capabilities demonstrated **independently on real substrates**. Testing them together prematurely produces unattributable failures, which is how a Level 2 claim ends up resting on a coordination artefact rather than on capability.

Icarus is where the **largest, most specific** evidence gap sits against that bar, and it is the gap that is **independent of Hybrid**. Trust arbitration and integration both presuppose a substrate that can carry more than a narrow cue set. **Nothing downstream can substitute for closing it.**

---

## 2. What Icarus has actually demonstrated

**Primary source:** `fly-cognition/docs/SIR_RESEARCH_DOSSIER_ICARUS.md` (baseline commit `8a757c7`; dossier commit `135a8d6`), plus the tracked verdict JSONs it cites. Every row below was re-derived from those artefacts during this analysis, not copied from prose.

### 2.1 Demonstrated (with its actual evidence and its actual n)

| Capability | Result | n / seeds | Artefact |
|---|---|---|---|
| Closed-loop cue→proboscis conditioning (E1) | **PASS 4/4**; acquisition 83–87 Hz alone; loop closes autonomously (sugar detected at step 0); 25-edge footprint; control substrate bit-pristine 4/4 | 4 reps | `results/phase7e1/E1_VERDICT.json` |
| Confirmatory GNG380 unlearning (P2) | **PASS 8/8** | 8 reps, frozen seeds | `results/phase7/p2_g380/P2_VERDICT.json` |
| Graded extinction (P3) | **PASS 16/16**; τ ≤ 2 by cycle 5, τ = 4 by cycle 15; floor fraction = analytic prediction 16/16 | τ sweep 0.5–4 × 4 reps | `results/phase7p3/P3_VERDICT.json` |
| Selective erasure (P4b) | **PASS 4/4**; association A erased exactly 4/4, **zero collateral** on disjoint B footprint | 20-trial dose (Amendment B1) | `results/phase7p4b/P4B_VERDICT.json` |
| Forgetting certification (L6a) | **PASS 11/11**; oracle wide FR 44/44, leave-one-out 1.000 | 44 rows | `results/phase6/wp_l6a/oracle_report.json` |
| Footprint estimation (P5) | **PASS**; sensitivity arms true/thresh4/hop1 | — | `results/phase7p5/P5_VERDICT.json` |
| Location mapping — separability (ICA-M1-1 Phase B) | **SEPARABLE**; pairwise cosine = 0.0, Jaccard = 0.0 across all 6 location-cue pairs — fully disjoint activation populations; within-cue cosine 0.9991–1.0 | 18 probes = 4 location cues + 2 controls (U1, U2) on 18 distinct seeds | `results/ica_m1/separability.json`, `probes.jsonl` |
| Location mapping — association (ICA-M1-1 Phase C) | **DEMONSTRATED**: acquired → `present_L_A` 84.0 Hz, `retrieved: true`; wrong cue → 0.0 Hz; hash unchanged after 5 blanks; all 5 criteria true | **n = 1** | `results/ica_m1/association.json` |

### 2.2 Demonstrated negatives (equally load-bearing)

| Result | Status | Artefact |
|---|---|---|
| Held-out learnability predictor (P1) | **NEGATIVE-ACQUISITION** — aggregate; `pairs_acquired: n=1 of 3`; P1a 4/6, behavioural c1–c3 10/12 | `results/phase7b/P1_VERDICT.json` |
| Selective removal (P4, full) | **MIXED 7+1** — non-aggregating | `results/phase7/p4/P4_VERDICT.json` |
| Rank-targeted forgetting (Exp B) | GNG521 **MIXED 7+1**; GNG380 **POSITIVE-BOUNDARY** | `results/phase6/wp_l6b/EXP_B_VERDICT.json` |
| Reversal learning (GNG521 feed→withhold) | **NEGATIVE** — potentiative-only weights, all deltas positive | `docs/TECHNICAL_REPORT.md` §3 |
| Full-drive acquisition (sugar_R as cue) | **BLOCKED** — stability guard fired (163,356 > 150,000 spikes/trial) | `docs/M1_REAL_SUBSTRATE_QUALIFICATION_STATUS.md` |

**Negative results are preserved in place and none are re-scored.** They are not obstacles to Level 2 — they are the map of the capability's boundary, and they are the evidence that the boundary was measured rather than assumed.

### 2.3 Interfaces available

`fly/api.py` v1.1.0 (`SCHEMA_VERSION = 1`) — versioned `InputEvent`/`Observation`; `acquire(cue, drive, n_trials, seed_base)` → `{id, footprint_sha256, weight_hash}`; `present_cue(cue)` → `{associations, retrieved, readout_hz, confidence}`; `erase(id, amount)`; hash-verified checkpoint save/load; state export/import. Full test suite 206/206 (48c73b2 era) → 181/181 (02991f2), plus 50 doc checks + 18 inventory claims at 0 failures.

---

## 3. The three capability questions — what is demonstrated, untested, and required

The owner framed this workstream as three questions. Each is answered below with the same three-way discipline: **demonstrated / untested / required-for-Level-2.**

### Q1 — ACQUISITION: Can Icarus acquire associations reliably across more than its single characterised configuration?

**DEMONSTRATED**
- Cue-selective acquisition and retrieval inside the characterised regime: `acquire(cue, sugar_R, 20 trials)` → 25-edge structural footprint; `present_cue` → 83–87 Hz; wrong cue → 0.0 Hz.
- Acquisition is **deterministic in structure**: the L_A footprint sha `43313db60de5c3fa…` is identical across n=1 ICA-M1-1 and the independent E1 run (weights are per-seed; naming is derived from the structural hash, not shared state).
- **One of the three held-out pairs DID acquire**: GNG491 (location cue **L_B**) acquired in both P1 reps — cue-alone 72/77 Hz and 72/67 Hz, 37-edge footprint, `guard_ok: true`. So the characterised regime is not a single cue; it contains at least two.

**UNTESTED / MEASURED NEGATIVE**
- **Two of the three held-out pairs FAILED acquisition**, and these are two of Icarus's four location cues:

  | Cue | Location id | P1 acquisition | cue-alone readout | Threshold |
  |---|---|---|---|---|
  | GNG491 | **L_B** | **acquired** | 72/77, 72/67 Hz | 41.5 Hz ✓ |
  | GNG557 | **L_C** | **not acquired** | 8/9, 3/6 Hz | ✗ |
  | GNG610 | **L_D** | **not acquired** | 33/22, 14/25 Hz | ✗ |

  *This is the single most consequential fact in this analysis, and it was not previously stated anywhere in the SiR record.* The ICA-M1-1 audit proposed a 4-location mapping (GNG521/GNG491/GNG557/GNG610) and Phase B measured all four as **separable** — but separability is a *representation* property. **P1 shows that two of those four cannot acquire the association at the standard 20-trial dose.** L_C's best rep reached 9 Hz and L_D's 33 Hz, both far below the 41.5 Hz retrieval threshold.
- The P1 **predictor** failed (P1a 4/6, c1–c3 10/12) — so learnability of a candidate cue is **not predictable a priori** from the current structural screen.
- The n=8 location replication is **secondary evidence only**: raw JSONs **NOT RECOVERABLE** (the `results/*` gitignore excluded them), execution authorization **UNRESOLVED / DISPUTED**, and it was **deliberately not promoted to main** (`135a8d6`: *"n=8 historical report not promoted"*). Its protocol documents exist on `recovery/wp4-g1` @ `21e7686`, not on `main`. **It must not be counted as confirmatory.**

**REQUIRED FOR LEVEL 2** — *replicated acquisition beyond the single characterised configuration* (Branch 5, verbatim). Concretely, this means:
1. A **characterised acquisition regime** that is not one cue — with a **predictive criterion** for which cue populations can acquire, replacing the failed P1 screen.
2. Acquisition demonstrated at a **confirmatory n** with **frozen seeds, preregistered criteria, independently reviewed and separately authorized** — the Branch 5 condition, and the exact condition the n=8 attempt failed to satisfy.
3. **The L_C/L_D failures must be characterised, not worked around.** Either a cue population is shown capable of acquiring (with the mechanism for why) or it is excluded from the regime with a stated basis. Silently dropping the two failing cues would reproduce the V5/V5.1 failure mode at the level of substrate selection: the arm would work while the claim it supports did not.

### Q2 — COVERAGE: Can it represent and retrieve enough distinct information to support meaningful tasks?

**DEMONSTRATED**
- Four location cues are **representationally separable** — pairwise cosine = 0.0 and Jaccard = 0.0 across all 6 pairs, within-cue cosine 0.9991–1.0. 18 probes covering 4 location cues plus 2 controls (U1 = 8990 spikes, U2 = 208–218 spikes), on 18 distinct seeds in a space disjoint from all prior seed spaces. This is a clean measurement.
- Cue-selective retrieval discriminates: correct cue → 84.0 Hz `retrieved: true`; wrong cue → 0.0 Hz `retrieved: false`.
- The location→cue binding is **caller-side metadata** and requires no internals change: `location_id -> cue body_ids` in Hybrid, `present_cue` returns association ids, and the id maps back to a location via the contract.

**UNTESTED / MEASURED NEGATIVE**
- **Coverage is bounded to one readout channel.** The audit states it directly: *"There is ONE readout (MN9_L). Two associations are distinguishable only by which cue was presented... The response is a single scalar rate; it cannot encode 'which location' by itself."* **The neural readout signals only "retrieved / not"** — the location identity comes from the contract, not from the substrate.
- **Only L_A is location-acquired, at n = 1.** In ICA-M1-1, L_B was used as the *wrong-cue control* (0.0 Hz) and was never acquired as a location. So **one** location has a demonstrated acquisition+retrieval association.
- Against the actual task requirement, coverage is insufficient: the V5.1 task's resource cell varies across seeds (`[1,4] [6,4] [3,5] [7,4] [5,5] [4,5] [4,4] [4,4]` — 7 distinct cells), and only **3 of 8** seeds fall inside Icarus's four proposed location cues. **A real-Icarus arm would need acquisition for cells Icarus has not characterised.**
- **Stimulus breadth is hard-bounded**: the stability guard (150,000 spikes/trial) fired at 163,356 when the full `sugar_R` population was used as a cue. The audit's instruction is explicit: *"do not broaden stimuli."* This is a **structural** constraint on how many cues can be driven.

**REQUIRED FOR LEVEL 2** — *real-substrate A–E outside the bounded claim regimes* and *any integrated-system claim beyond the seeded GridFetch/GNG521 regime* (Branch 5). Concretely:
1. **A coverage argument that is measured, not asserted** — how many distinct locations can the substrate carry, demonstrated rather than mapped on paper.
2. **The single-readout constraint must be resolved or explicitly bounded.** This is the deepest coverage limitation: as long as the substrate emits one scalar, the location identity is supplied by the coordinator's metadata, and a Level 2 claim would rest partly on the coordinator's bookkeeping rather than on the substrate's own representational capacity. Either a population-coded readout is demonstrated, or the Level 2 claim is scoped so it does not depend on one.
3. **Coverage at the task scale Level 2 implies** — beyond the seeded GridFetch family, which Branch 5 explicitly excludes.

### Q3 — RETENTION AND SELECTIVITY: Can it preserve relevant associations while selectively modifying or forgetting others under more demanding conditions?

**DEMONSTRATED — this is Icarus's strongest area**
- **Selective erasure with zero collateral**: P4b PASS 4/4 — association A erased exactly 4/4 with B's edges bit-unchanged on a disjoint footprint.
- **Graded unlearning**: P3 PASS 16/16 with measured floor fractions matching the analytic prediction 16/16.
- **Forgetting certification**: L6a PASS 11/11; oracle wide FR 44/44; leave-one-out 1.000.
- **Retention**: learned weight hash unchanged across 5 blank no-port trials (ICA-M1-1 Phase C, n=1); hash-level retention tracked at verdict level.

**UNTESTED**
- **P4b is n=4 on a single cue set.** The dossier's own proposed research directions list *"confirmatory replication on a second cue set"* as outstanding.
- **P4 (full) is MIXED 7+1** — and the standing rule is that MIXED is its own verdict, not to be aggregated into PASS.
- **Exp B is mixed**: GNG521 MIXED 7+1, GNG380 POSITIVE-BOUNDARY.
- **Retention is demonstrated at the hash level, not the behavioural level** — the hash is unchanged, but no experiment has shown a *behaviourally relevant* association surviving a demanding retention interval and being correctly retrieved.
- **No multi-association interference is demonstrated under the demanding condition** — the selective-erasure result is about *removing* one of two disjoint associations, not about *maintaining* the right one while the others are being modified.
- **The single-readout limit bites here too**: with one MN9_L channel, "which association am I retrieving?" is resolved by the cue presented. Selective modification of several associations is therefore only observable one at a time.

**REQUIRED FOR LEVEL 2**
- Branch 5 names *general / episodic memory — persistent memory beyond the coordinator journal*. Icarus explicitly does **not** provide this: *"Cross-execution persistence absent"*; the substrate is **per-call stateless** by design (membrane/RNG/time not saved), and *"the coordinator owns persistence."* **This is a division-of-labour question, not purely an Icarus gap** — and it must be resolved *before* the integration workstream, because it determines whether Icarus is expected to carry persistence or the coordinator is. See §5.
- **Selective modification under load** — multiple associations, one being modified while others must be preserved, demonstrated at confirmatory n on a second cue set, with behavioural (not hash-only) retrieval evidence.
- **The multi-association capacity question** must be stated honestly given the single readout.

---

## 4. The evidence-gap register

Every gap carries its traceable Level 2 contribution (§6). **No gap is closed by this document.**

| ID | Gap | Evidence status | Blocked by | Level 2 bar item |
|---|---|---|---|---|
| **ICA-G1** | Only **one** location cue (L_A) has a demonstrated acquire→retrieve association, at **n=1** | Demonstrated n=1; no replication | Confirmatory protocol not executed; authorization unresolved | replicated acquisition beyond the single characterised configuration |
| **ICA-G2** | **Two of the four proposed location cues (L_C=GNG557, L_D=GNG610) fail acquisition** at the standard 20-trial dose (8–9 Hz, 14–33 Hz vs 41.5 Hz threshold) | Measured negative (P1) | Mechanism for the failure not characterised | same; also "outside the bounded claim regimes" |
| **ICA-G3** | **No predictive criterion** for which cue populations can acquire — the P1 predictor failed (4/6; c1–c3 10/12) | Measured negative (P1) | Needs a better screen, or per-cue characterisation | replicated acquisition |
| **ICA-G4** | **Single readout channel** — location identity is supplied by coordinator metadata, not the substrate | Structural, documented | Population-coded readout not built; stimulus breadth hard-bounded by the 150k guard | outside the bounded claim regimes |
| **ICA-G5** | **Coverage below task scale** — 7 distinct task resource cells; only 3/8 seeds inside the proposed cue set; **0** seeds have a *demonstrated* Icarus location association | Measured | Depends on ICA-G1, ICA-G2, ICA-G4 | beyond the seeded GridFetch/GNG521 regime |
| **ICA-G6** | **Selective modification only at n=4, single cue set, hash-level retention** | Demonstrated n=4; second cue set outstanding | Confirmatory replication not run | general/episodic memory; integrated operation |
| **ICA-G7** | **Cross-execution persistence absent** — per-call stateless by design; coordinator owns persistence | Structural, documented | A division-of-labour decision, not purely a substrate gap | general/episodic memory |
| **ICA-G8** | **No real-Icarus contribution to any task-level decision has ever been demonstrated** | Not attempted (A6 used a stand-in) | Depends on ICA-G1–G5 | any integrated-system claim beyond the seeded regime |

### The interdependency that makes this tractable

**ICA-G5 is the integration-visible gap, and it is entirely downstream of ICA-G1, ICA-G2 and ICA-G4.** A real-Icarus arm cannot be meaningfully designed until the substrate can acquire more than one location and can carry identity without coordinator metadata doing the work. **Designing the arm first would be the V5/V5.1 mistake at the level of experimental design** — a real substrate in a task it has not been shown capable of serving, whose failure would be uninterpretable.

**Therefore the correct order within this workstream is: G2/G3 (acquisition regime) → G1 (confirmatory acquisition) → G4 (identity/coverage) → G6 (retention under load) → G7 (persistence decision) → only then G5/G8 (real-Icarus contribution).**

---

## 5. One decision this workstream must surface, not defer

**ICA-G7 is not purely an Icarus question.** Icarus is per-call stateless by design; the coordinator owns persistence. Branch 5 requires *"persistent memory beyond the coordinator journal"* for Level 2 — but the coordinator's journal **is** currently the persistence mechanism, so this bar item is ambiguous as written.

**This needs an explicit architectural ruling before the integration workstream**, because it determines whether Level 2 requires Icarus to acquire a persistence capability (which would change the substrate's design) or whether the coordinator's store is expected to satisfy the bar with Icarus contributing to it. **Either answer is defensible; leaving it undefined means the Level 2 claim will be scoped after the fact, which is how M1-adjacent claims drift.**

**Recommendation: rule on this during the trust-arbitration workstream (Workstream 2), not later.** It is a Hybrid-architecture decision, it interacts with the trust policy (what does a persistent store's provenance mean?), and it does not block the Icarus-side acquisition work, which is independent of it.

---

## 6. Traceability map — every Icarus capability to a Level 2 bar item

The owner's governing principle: *every capability developed from this point must have a traceable contribution to the Level 2 evidentiary requirements.*

| Icarus capability | Level 2 bar item (Branch 5) | Direct contribution | Current status |
|---|---|---|---|
| **Replicated acquisition across a characterised regime** | *replicated acquisition beyond the single characterised configuration* | Removes the single-configuration bound; makes the substrate's contribution to a task repeatable rather than anecdotal | **Not established** — n=1 (ICA-G1), 2/4 cues fail (ICA-G2) |
| **Predictive acquisition criterion** | same | Converts cue selection from a per-cue judgement into a stated rule; prevents "select the cue that works" from becoming the selection procedure | **Not established** (ICA-G3) |
| **Coverage beyond four cues / single readout** | *real-substrate A–E outside the bounded claim regimes* | Provides the representational breadth an out-of-regime task requires | **Not established** (ICA-G4, ICA-G5) |
| **Selective modification and forgetting under load** | *general/episodic memory*; *integrated operation* | Demonstrates that memory editing is precise at scale, not only at n=4 on one cue set | **Partially established** (ICA-G6) |
| **Persistence (with the coordinator)** | *persistent memory beyond the coordinator journal* | Determines whether substrate memory outlives an episode | **Decision pending** (ICA-G7) |
| **Real-Icarus task-level contribution** | *any integrated-system claim beyond the seeded GridFetch/GNG521 regime* | The first genuine cross-substrate evidence; the second substrate's loop-level contribution | **Not attempted** (ICA-G8) |
| **Located, certifiable associative retrieval** (already demonstrated) | supports *all* of the above | The substrate already carries located associations with verified retrieval — this is the foundation the gaps sit on | **Demonstrated**, bounded |

**And the counter-traceability — what this workstream does NOT contribute to:**

- **General reasoning** — Icarus does not contribute; *"No compositional/multi-hop battery exists"*. One-step closed loop only (E1).
- **Autonomous planning / goal management** — coordinator-owned by design; *"No planner/goals/reward-driven action selection."*
- **Robust reversal learning** — measured **negative**; potentiative-only weights.
- **General episodic memory** — absent (cross-execution persistence absent).
- **The unified cognitive loop** — an integration property, not a substrate property. **This workstream cannot deliver it, and must not be asked to.**

---

## 7. What this workstream does NOT establish, and what it does not request

- **No experiment is proposed.** The gaps above name *what* must be established; designing and authorizing the protocols that establish them is a separate decision.
- **No code change** to Icarus, Hybrid or ALS is requested. The substrate is not modified by this analysis.
- **No freeze and no authorization.** The n=8 precedent shows what that requires: frozen protocol, frozen seeds, preregistered criteria, an analysis script committed before unblinding, independently reviewed, separately authorized, raw artefacts retained. **The n=8 attempt was not promoted to `main` precisely because its raw JSONs are unrecoverable and its authorization is disputed** — that outcome is the standing warning, and this workstream does not repeat it.
- **No Level 2 claim, and no M1 claim.** M1 remains NOT QUALIFIED; SiR remains Level 1 — Experimental Integration.
- **No negative is re-scored.** The P1 acquisition failures, the MIXED verdicts, the reversal negative and the stability-guard block are preserved as the measured boundary of the capability.

---

## 8. Evidence provenance

**Read-only analysis.** No Icarus, Hybrid or ALS file was modified; no experiment was executed; no seed was accessed.

| Source | Path | Role |
|---|---|---|
| Icarus dossier | `fly-cognition/docs/SIR_RESEARCH_DOSSIER_ICARUS.md` | Primary capability statement (baseline `8a757c7`, dossier `135a8d6`) |
| Icarus completion report | `fly-cognition/docs/SIR_RESEARCH_DOSSIER_ICARUS_COMPLETION_REPORT.md` | Close-out state |
| Icarus evidence register | `fly-cognition/docs/SIR_RESEARCH_DOSSIER_ICARUS_EVIDENCE_REGISTER.md` | Evidence index |
| Location encoding audit | `fly-cognition/docs/ICA_M1_LOCATION_ENCODING_AUDIT.md` | Location→cue mapping, §4 proposal, §5 limitations |
| P1 verdict | `fly-cognition/results/phase7b/P1_VERDICT.json` | **Acquisition-coverage negative** — per-cue acquisition re-derived |
| ICA-M1-1 artefacts | `fly-cognition/results/ica_m1/association.json` | n=1 association — verdict, 84.0 Hz L_A, 0.0 Hz wrong cue, 5 criteria |
| `fly-cognition/results/ica_m1/separability.json` + `probes.jsonl` | Phase B separability — 6 cue pairs, within-cue cosine, 18 probe rows |
| E1 verdict | `fly-cognition/results/phase7e1/E1_VERDICT.json` | Closed-loop conditioning |
| n=8 recovery report | `recovery/wp4-g1:docs/WP4_G1_RECOVERY_REPORT.md` @ `21e7686` | **Not on `main`** — raw JSONs unrecoverable, authorization disputed |
| Icarus requirements | `SIR program/docs/SIR_M1_REQUIREMENTS_FOR_ICARUS_AGENT.md` | REQ-ICA-1..9; **REQ-ICA-8 never delivered** |
| Level 2 bar | `SIR program/docs/M1_STAGE3_POST_EXECUTION_DECISION_TREE.md` Branch 5 | The pre-existing evidentiary bar |
| Collective analysis | `SIR program/docs/SIR_THREE_CODEBASE_COLLECTIVE_ANALYSIS.md` | Read-only; byte-identical to as-reported |

**Repository state at analysis time:** `fly-cognition` `main` @ `135a8d6`, clean tree; `recovery/wp4-g1` @ `21e7686` present but not merged; **ALS and Hybrid repos clean (0 dirty files)**; V5.1 frozen package 94/94 intact, `execution_authorized: false`.
