# ICA-G2/G3 — Evidence Requirements

**Status:** **DESIGN ONLY — NOT AUTHORIZED FOR EXECUTION.**
**Applies to:** `docs/SIR_G2_G3_G2_PROTOCOL_SPECIFICATION.md` and `docs/SIR_G2_G3_G3_PROTOCOL_SPECIFICATION.md`
**Date:** 2026-11-16

**The six-item substrate-participation requirement is mandatory** (owner, 2026-11-16) and is carried from `docs/SIR_V51_CYCLE_CLOSURE_AND_ARCHITECTURE_REASSESSMENT.md` §6a and `docs/SIR_WORKSTREAM1_ICARUS_CAPABILITY_REQUIREMENTS.md`.

---

## 1. Why this requirement exists

An arm's execution status proves only that the arm ran. In V5.1, two arms ran to completion and their conditions never participated in the computation:

- **A4** — the shuffling mechanism was defined and **never called**; the unit journal recorded a manipulation status that no one cross-checked against the computation.
- **A6** — the "Icarus-only" arm ran `_FakeIcarus`, a read-only stand-in. The arm succeeded; the substrate was not Icarus. It was caught by the **per-unit diagnostic record** and by a **substrate-identity marker** check — not by the arm's status.

**Generalisable form (owner):** *an experimental arm must prove that its intended manipulation actually occurred, not merely that the arm executed successfully.* And: **a successful execution status cannot establish that the intended substrate or manipulation actually participated in the computation.**

---

## 2. The six items, and their Icarus realisation

**An arm missing any one item is INVALID — not "PASS with caveats".**

| # | Item | General requirement | Icarus realisation | Record field |
|---|---|---|---|---|
| **1** | **Actual substrate identity** | The real adapter/substrate participated | `API_VERSION` = 1.1.0; `SCHEMA_VERSION` = 1; pristine weight hash `384406e9278ae0c0`; snapshot `run-007`; **cue body IDs as actually driven** | `substrate_identity` block |
| **2** | **Manipulation requested** | The intended manipulation is stated in advance | cue bodies · drive bodies · dose (trials) · drive configuration · plasticity armed/disarmed · seed base | `manipulation_requested` block |
| **3** | **Manipulation applied** | The substrate confirms it performed it | `acquire()` returned `{id, footprint_sha256, n_edges, weight_hash}`; trial count == requested dose; guard log shows no firing; plasticity was armed for exactly the acquisition trials | `manipulation_applied` block |
| **4** | **Resulting state or content** | The post-manipulation state is observable | acquired footprint census (`n_edges`, `partners`, `zero_input_edges`, `z_edges`, `footprint_sha256`); per-trial `weight_hash` trajectory; per-probe `n_spikes`, `mn9_hz` | `resulting_state` block |
| **5** | **Evidence the intended state reached the consumer** | **The state demonstrably reached the decision point** | **The cue-alone retrieval measurement itself**: `present_cue(cue)` → `readout_hz`, `retrieved`, `confidence`, and an `association_id` **equal to the id returned by `acquire()`**; **plus** the wrong-cue and no-learning controls at the same point | `consumer_evidence` block |
| **6** | **Outcome against ground truth** | The outcome is measured against a reference | cue-alone `readout_hz` vs the frozen **41.5 Hz** threshold; retrieved association id == acquired association id; wrong-cue control below threshold | `outcome` block |

**Item 5 is the item the incumbent evidence lacks.** It is the one that catches a manipulation that never reached the computation — because a manipulation that is applied but does not reach the consumer still produces a clean `manipulation_applied` record.

---

## 3. Icarus-specific substrate-identity markers

**A real-substrate marker must be present in every rep.** These are fields a stand-in cannot produce:

| Marker | Why it discriminates |
|---|---|
| `footprint_sha256` | derived from the actual changed-edge set; structurally deterministic for a given cue |
| `weight_hash` ≠ `384406e9278ae0c0` | proves the real matrix changed |
| `readout_hz` at sub-threshold precision | a hard-coded location returns an exact value |
| acquired `association_id` | `assoc_<footprint_sha>` — derived, not declared |
| per-trial `weight_hash` trajectory | a real plasticity run has a monotone-ish trajectory; a stand-in has none |
| **`n_spikes` from the cue population** | a real cue population produces a seed-dependent spike count |

**The fixed-value check.** For any cue that should carry per-rep content, a **fixed value across reps** is the signature of a stand-in. This must be asserted, not assumed.

**The symmetric control a stand-in cannot satisfy.** The **no-learning control** (identical protocol, plasticity **disarmed**) must yield `readout_hz < 41.5` **and** `weight_hash == pristine`. **A stand-in that returns a hard-coded location fails this control.** This is the strongest single discriminator available and it is mandatory in G2.

---

## 4. Control matrix

Every cue × candidate-definition × dose × drive × rep must carry:

| Control | Purpose | Frozen criterion |
|---|---|---|
| **C-pristine** | Cue alone, no acquisition, fresh substrate | `readout_hz < 41.5` (ICA-M1-1 measured 0.0 Hz for all four cues) |
| **C-wrong-cue** | Present a **never-acquired** cue after acquisition | `readout_hz < 41.5` **and** `retrieved == False` |
| **C-cosugar** | Cue + drive co-present | `readout_hz` within **[78, 88]** (the band P1 used) |
| **C-no-learning** | Same protocol, plasticity disarmed | `readout_hz < 41.5` **and** `weight_hash == pristine` |
| **C-guard** | Stability guard | No `LifecycleError`; no trial > 150,000 spikes |

**C-cosugar is the discriminating control between a plasticity failure and a routing failure.** The measured `cosugar_c25` of 83–85 Hz for both L_C and L_D shows the drive→readout path works for both. **A failure at cue-alone with intact co-sugar is specifically a plasticity/leg-1-leg-2 failure.** That distinction is what makes ICA-G2's result interpretable rather than merely negative.

---

## 5. What a valid record must NOT contain

| Anti-pattern | Why it invalidates |
|---|---|
| A `memory_manipulation.applied` flag **without** the item-5 consumer evidence | The A4 failure mode: the flag was set and the manipulation never happened |
| A location value with **no** `footprint_sha256` / `weight_hash` | The A6 failure mode: the value's provenance is unestablished |
| The **same** location across all reps of a cue, with no per-rep substrate markers | The stand-in signature |
| A `readout_hz` that **exceeds** the guard ceiling | Physically impossible; indicates a fabricated record |
| An outcome with **no** wrong-cue control | "Retrieved" is then indistinguishable from "always fires" |
| An outcome with **no** no-learning control | The manipulation's causal contribution is unestablished |

---

## 6. Required per-rep record schema (design)

```
reps[]:
  cell:            {cue_id, location_id, cue_bodies, definition, dose, drive_config, rep, seed_base}
  substrate_identity:   {api_version, schema_version, pristine_hash, snapshot, cue_bodies_driven}
  manipulation_requested: {cue_bodies, drive_bodies, dose, drive_config, plasticity_armed}
  manipulation_applied:  {assoc_id, footprint_sha256, n_edges, weight_hash_post, trials_run, guard_fired}
  resulting_state:       {n_edges, partners, zero_input_edges, z_edges, footprint_sha256,
                          weight_hash_trail[], n_spikes[], mn9_hz[]}
  consumer_evidence:     {presented_cue, readout_hz, retrieved, confidence,
                          association_id, matches_acquired_id}
  controls:              {pristine_hz, wrong_cue_hz, wrong_cue_retrieved,
                          cosugar_hz, no_learning_hz, no_learning_hash_unchanged}
  outcome:               {acquired (bool), failing_criteria[]}
  verdict:               ACQUIRED | NOT_ACQUIRED   (rep level; never aggregated here)
```

**Aggregation happens exactly once**, in the frozen analysis script, and produces the cell-level verdict. **Rep-level verdicts are the result** — the standing rule that a MIXED split is not to be aggregated into PASS.

---

## 7. G3-specific evidence requirements

| Requirement | Detail |
|---|---|
| **E7.1** | Every predictor candidate's value for every cue, **computed before any acquisition on that cue**, with the computation timestamp and the frozen snapshot hash |
| **E7.2** | The DEV-fitted threshold, frozen before the VAL run, applied unchanged to VAL. **A refitted threshold is a new predictor fitted on VAL** |
| **E7.3** | The full VAL pre-acquisition prediction table, published with the verdict — so the prediction is auditable against the outcomes |
| **E7.4** | The structural screen's exclusion list, with reasons, **published**; excluded cues marked `EXCLUDED-BY-SCREEN`, never `FAILED` |
| **E7.5** | The screen's exclusion rate on **DEV and VAL** (V5) |
| **E7.6** | The **null predictor** and **anti-predictor** results on the same VAL data |
| **E7.7** | The outcome-class composition of VAL — the direct check against `PREDICTIVE-INCONCLUSIVE` |
| **E7.8** | Per-candidate confusion matrices for DEV and VAL, including candidates that failed — **a failed candidate is a result, not an absence** |
| **E7.9** | The verdict JSON must contain a `predictor_failed` field with the per-candidate breakdown. **A protocol that can only emit PASS cannot honestly report a negative** |
| **E7.10** | Evidence that the predictor implementations were committed and spot-verified against the frozen snapshot **before** any acquisition run — so "computable before acquisition" is checkable, not asserted |

---

## 8. Evidence that must be retained

**The n=8 precedent shows what is lost when raw artefacts are not retained:**

- `results/*` is gitignored wholesale, with only whitelisted verdict files tracked.
- **Gitignore negations do NOT descend into an ignored directory** — the working pattern is `results/*` + `!results/.gitkeep`, then per level `!results/<dir>/` followed by re-ignoring `results/<dir>/*` down to the single verdict file.
- **Consequence:** the n=8 raw JSONs are **NOT RECOVERABLE**; the execution's authorization is **UNRESOLVED / DISPUTED**; and the work was **deliberately not promoted to `main`** (`135a8d6`: *"n=8 historical report not promoted"*).

**Requirement:** the raw per-trial JSONL, the checkpoints, and the per-probe records for both G2 and G3 **must be retained and reachable** — either tracked in git via the whitelist pattern, or stored with a checksum manifest (`data/checksums/run-XXX_raw_sha256.json`) so the artefacts are verifiable even if the directory is large.

**Verification before commit:** `git check-ignore -q` on one verdict path (must be un-ignored) **and** on one raw artefact path (must be ignored) — then `git status --short` before staging. **Never amend a bad staging; unwind with `git reset --soft HEAD~1` and re-add the intended paths.**

---

## 9. The standing rule this document enforces

> **Every experimental arm must prove that its intended manipulation actually occurred, not merely that the arm executed successfully.**

Applied here as: **six mandatory evidence items per rep, a substrate-identity marker set that a stand-in cannot produce, a symmetric no-learning control, a published exclusion list, and retained raw artefacts.** Item 5 is the one that closes the blind spot — and it is the item that would have caught both A4 and A6.
