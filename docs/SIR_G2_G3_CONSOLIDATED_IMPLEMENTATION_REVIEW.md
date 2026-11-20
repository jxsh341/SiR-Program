# ICA-G2/G3 — Consolidated Implementation Review

**Status:** **REVIEW COMPLETE — READ-ONLY.** No source changed, no adapter implemented, no seed accessed, no experiment run, no freeze, no preregistration, no authorization.
**Branch reviewed:** `feature/ica-g2-g3-protocol` @ `f0193a87d227ef3d9174d6006319d5b59141b8f5` (parent/main `135a8d6`)
**Date:** 2026-11-16
**Decision origin:** owner's approval of the consolidated implementation review, 2026-11-16.

---

## 1. Overall verdict

> ## **NOT READY FOR EXECUTION — two blockers remain open, and one scientific defect is confirmed.**
>
> **The analysis and verdict machinery is sound.** Every frozen constant matches its approved specification; Amendment A1 changed verdict *ordering* only; acquisition and representational separability remain independent findings; all five G3 verdict classes are reachable and carry the information each requires; all six substrate-participation requirements are enforced; stand-in detection does not reject legitimate real-substrate behaviour; missing, contradictory and incomplete evidence all produce fail-closed outcomes; negative, mixed and inconclusive results remain reportable.
>
> **But three findings block execution:**
>
> | # | Finding | Severity |
> |---|---|---|
> | **F-1** | **The G3 leg-2 calculation reads the matrix in the WRONG DIRECTION** and does not agree with the Phase 2 screen at all | **BLOCKER** |
> | **F-2** | **The harness reads an `association_id` key the real `fly/api.py` never returns** — against the real substrate every rep would fail evidence item 5 | **BLOCKER** |
> | **F-3** | **RL-2 adapter: 5 required mappings, none implemented** | **BLOCKER (RL-2)** |
>
> Plus **RL-3**: P-6's `in_degree` returns 0. The data exist in the frozen snapshot and the fix is small, so **P-6 should be implemented rather than withdrawn** — but see §6 for the caveat that P-6's measured values do not track the acquisition outcomes either.
>
> **The owner's instruction to build infrastructure that can establish real Icarus capability reliably, rather than rush to execute, is exactly right: the synthetic suite passed, and the real interface still does not work.**

---

## 2. Scientific fidelity — findings

### 2.1 G2/G3 match their approved specifications — **PASS**

Every frozen constant was checked against the approved specification documents, not against the implementation's own docstrings:

| Constant | Implementation | Specification | Result |
|---|---|---|---|
| `RETRIEVAL_HZ` 41.5 | 41.5 | G2 §3.1 | **PASS** |
| `COSUGAR_BAND` 78–88 | (78.0, 88.0) | G2 §3.3 | **PASS** |
| `GUARD_MAX_SPIKES` 150,000 | 150,000 | G2 §3.3 | **PASS** |
| `DOSES` 20/40/80 | (20, 40, 80) | G2 §3.1 | **PASS** |
| `REPS` 4 | 4 | G2 §3.1 "4 reps" | **PASS** |
| `V1_MIN_CORRECT` 3 | 3 | G3 §4.1 "≥ 3 of 4" | **PASS** |
| `VAL_MIN_EXPECTED_FAIL/SUCCEED` 2/2 | 2/2 | G3 §3.2 | **PASS** |
| `P1_TOL` 0.15, `P1_F_MIN` 0.9 | 0.15, 0.9 | G3 §2.4 | **PASS** |
| `STRONG_LEG2` 20.0 | 20.0 | G3 §2.1 "≥20" | **PASS** |
| `KICK_FIRE` 11.0 | 11.0 | G3 §2.1 | **PASS** |
| Six evidence items | 6 | Evidence §2 | **PASS** |
| Eight mandatory cells | 8 | G2 §3.2 | **PASS** |

### 2.2 Amendment A1 changed ordering, not hypotheses or criteria — **PASS**

Verified in the source: the V5 branch precedes the no-candidate branch; `Amendment A1` is recorded in the code; all five criterion keys (`V1_correct`, `V2_pass`, `V3_threshold_transferred`, `V4_pre_acquisition`, `V5_exclusion_bounded`) are present and unchanged; `V1_MIN_CORRECT` = 3 and the VAL composition rule are unchanged; all five verdict classes are unchanged.

**No hypothesis, endpoint, threshold, candidate definition or statistical criterion was altered.**

### 2.3 Acquisition and representational separability remain independent findings — **PASS**

- A rep with **no separability field at all** still evaluates: `acquired=True`, no failing criteria.
- A **separable but not acquired** rep (mn9_hz 200–230) evaluates as `acquired=False`, failing `a3_retrieved` and `a4_retrieved_flag`.
- The word "separability" does not appear in `ACQ_CRITERIA`.

**The two properties are orthogonal and each verdict is reported separately.**

### 2.4 All five G3 verdict classes are reachable and correctly interpreted — **PASS**

Verified by exhaustive scan over VAL compositions (fail × succeed from 0–4):

| Verdict | Reachable | Compositions |
|---|---|---|
| `PREDICTIVE` | yes | (2,2), (3,2), (4,2) |
| `PREDICTIVE-INCONCLUSIVE` | yes | 13 compositions, incl. (0,2), (1,1) |
| `CRITERION-TOO-WEAK` | yes | (2,3), (2,4), (3,3), (3,4), (4,3), (4,4) |
| `NOT-PREDICTIVE (BOUNDED)` | yes | via an inverted predictor |
| `BOUNDED-BY-SCREEN` | yes | via an exclusion-rate gap exceeding V5 |

**Each verdict carries what it must.** `NOT-PREDICTIVE (BOUNDED)` populates `predictor_failed` with all ten candidates, each naming its failed criteria; the exclusion list is published separately from the outcome table.

**Note on `CRITERION-TOO-WEAK`:** it requires the null predictor to score ≥ 3 **while** VAL still holds ≥ 2 of each outcome class — so it needs a VAL larger than 4. With a 4-cue balanced VAL the null scores exactly 2/4 < 3, so **V1 is not trivially satisfiable in the specified case**. The criterion is sound as written.

### 2.5 V2 cannot inadvertently admit cues that fail acquisition — **PASS**

An always-acquire predictor (threshold 0) was run against a VAL containing failing cues:

- **Every** candidate is blocked by V2: `false_positives` (failed-but-admitted) = 2, `V2_pass = False`.
- The verdict is `NOT-PREDICTIVE (BOUNDED)` — **never `PREDICTIVE`**.
- An exhaustive scan over all fail×succeed compositions confirms **no always-admit configuration can yield `PREDICTIVE`**.
- The null predictor's score is reported on every verdict.

**The safety property holds. The implementation exposes the count as `V2_false_negatives_on_expected_fail` so the direction cannot be misread.**

### 2.6 Negative and inconclusive results remain reportable — **PASS**

| Scenario | Verdict | Result |
|---|---|---|
| All cells fail | `NEGATIVE` | **PASS** |
| A cell with invalid evidence | `INCOMPLETE` | **PASS** |
| A variable cell (2/4) | `MIXED` | **PASS** |
| Every cell reports an exact Clopper–Pearson CI | yes | **PASS** |
| `cells_preregistered` and `cells_reported` both emitted | yes | **PASS** |

**MIXED is its own verdict, and only all-`ACQUIRED-RELIABLE` yields an overall PASS.**

---

## 3. Evidence integrity — findings

### 3.1 All six substrate-participation requirements are enforced — **PASS**

Each of the six items, removed from an otherwise valid rep, is detected:

`substrate_identity` · `manipulation_requested` · `manipulation_applied` · `resulting_state` · `consumer_evidence` · `outcome` — **all six detected, individually.**

Contradictory evidence is detected too: a retrieved id ≠ acquired id; a fired guard; a no-learning control that fires.

### 3.2 Association identity is linked from acquisition to retrieval — **PASS in the analysis; FAIL against the real API (F-2)**

**In the analysis:** a valid record links `manipulation_applied.assoc_id` to `consumer_evidence.association_id`, and a mismatch is rejected (`consumer_evidence:association_id_mismatch`).

**Against the real interface: FAIL.** `fly/api.py` `acquire()` returns `"id": aid` — **but `present_cue()` returns `"associations": ids`, a LIST — there is no `association_id` key.** The harness reads `final.get("association_id")`, which would yield `""` against the real substrate, and **every rep would then fail evidence item 5 as `consumer_evidence:association_id`**.

**This is fail-closed, not fail-open — the protocol would refuse to report rather than report wrongly. But it means the harness cannot run against the real substrate at all.** See F-2.

### 3.3 Stand-in detection does not reject legitimate real-substrate behaviour — **PASS**

What a real substrate legitimately produces, and how the check treats it:

| Real behaviour | Treated as a stand-in? |
|---|---|
| `readout_hz` repeats across reps (ICA-M1-1 measured L_A at 84.0 Hz) | **No** — one indicator is not enough |
| `association_id` repeats (it is `assoc_<structural footprint sha>`; the dossier records the identical sha across the independent n=1 ICA-M1-1 and E1 runs) | **No** — explicitly excluded, with the reason recorded in the code |
| `n_spikes` varies by seed | **No** |
| weight-hash trail varies by acquisition | **No** |

A real-looking cell with a repeated 84.0 Hz across all four reps is **not flagged**. A genuine stand-in **is flagged**, on three independent indicators.

### 3.4 Missing, contradictory or incomplete evidence produces fail-closed outcomes — **PASS**

- `analyze_g2([])` → `ScopeError`; `analyze_g3([], …)` → `ScopeError`.
- A missing artefact → `IncompleteArtifacts`; malformed JSON → `IncompleteArtifacts`.
- A cell where every rep is invalid → `INVALID`.
- A matrix containing one invalid cell → overall `INCOMPLETE`, **never `PASS`**.

---

## 4. Scientific and technical defects

### F-1 — **BLOCKER: the G3 leg-2 calculation reads the matrix in the wrong direction**

**The defect.** `ica_g3_predictor.route_structure` computes leg-2 from `matrix.indptr[mn9_i]` — **MN9_L's OUTGOING edges.** A leg-2 *route into the readout* requires the weights of neurons projecting **into** MN9_L, which is `W[:, mn9]` (Phase 2's construction).

**Measured against the Phase 2 screen — the owner asked whether they agree. They do not:**

| Group | Phase 2 `max_leg2` | G3 implementation `leg2_max` | Phase 2 `coincident_leg1` | G3 `coincident_leg1` |
|---|---:|---:|---:|---:|
| GNG521 | **96** | **3.0** | 3.0 | 0.0 |
| GNG557 | **92** | **3.0** | 30.0 | 0.0 |
| GNG491 | 0 | 3.0 | 0.0 | 0.0 |
| GNG610 | 0 | 3.0 | 0.0 | 0.0 |

Phase 2's own docstring records `GNG521 group leg2~96` and `GNG557 group leg2~92` — **the implementation returns 3.0 for every group.** The leg-1 target sets barely overlap (GNG521: 0 overlap; GNG557: 1).

**Consequence.** P-1, P-2, P-3 and P-4 are all derived from the wrong quantity. **P-1 would classify every candidate as having no strong leg-2 route**, so the structural screen would admit everything and the screen's own selectivity would be meaningless.

**Second, more consequential finding — and this one survives fixing the direction.** The *correct* Phase-2 leg-2 **does not separate the acquisition outcomes either:**

| Cue | Phase-2 `max_leg2` | Screen class | Acquisition outcome |
|---|---:|---|---|
| L_A (GNG521) | 96 | strong | **acquired** (84.0 Hz) |
| L_B (GNG491) | **0** | **not strong** | **acquired** (72/77, 72/67 Hz) |
| L_C (GNG557) | **92** | **strong** | **FAILED** (8/9, 3/6 Hz) |
| L_D (GNG610) | 0 | not strong | FAILED (33/22, 14/25 Hz) |

**L_B acquires with NO strong leg-2 route; L_C has one (92) and fails.** This is consistent with `phase2_pool_prefilter.py`'s own record: GNG557 *"learn YES (20 Hz @1e-4)"* — **20 Hz is below the 41.5 Hz retrieval threshold**, so even the Phase-2 screen's positive result for GNG557 was a sub-threshold one.

**Implication for the G3 protocol.** With the direction fixed, **P-1 is expected to fail as a learnability predictor** on the DEV cues. That is a legitimate, reportable result — `NOT-PREDICTIVE (BOUNDED)` — **but it must not be reached by a broken calculation.** The fix must precede any G3 run, and the expectation must be stated in advance so a negative result is not read as a surprise or as a defect.

### F-2 — **BLOCKER: the harness reads a key the real API never returns**

**The defect.** `ica_g2_harness.run_cell` does `assoc_id = final.get("association_id") or ""`. `fly/api.py` `present_cue()` returns **`"associations": ids`** — a list — and **no `association_id` key.**

**Consequence.** Against the real substrate, `association_id` would be `""`; `validate_rep` would flag `consumer_evidence:association_id` on **every rep**; every cell would be `INVALID`; and the analysis would return `INCOMPLETE`.

**This is fail-closed — it would not report a wrong result — but the harness is not runnable.** The adapter must map the list to the single expected id (and must fail loudly if the list does not contain exactly the acquired id, which is precisely evidence item 5's purpose).

### F-3 — **BLOCKER (RL-2): the real-substrate adapter is not implemented**

`run_cell` calls a substrate interface that `fly/api.py` does not provide. **Five mappings are required; none exists:**

| Harness expects | Real `fly/api.py` offers |
|---|---|
| `sub.weight_hash()` | `fly.training.weight_matrix_hash(sub.matrix)` |
| `sub.probe_cue(bodies, seed)` | `sub.present_cue(cue_body_ids, seed=seed)` → `{associations, readout_hz, retrieved, confidence}` — **but no `n_spikes`** |
| `sub.probe_cue(..., drive_bodies=…)` (co-sugar) | `present_cue` is cue-only; the co-sugar condition needs `sub.step(InputEvent(...))` with a second port |
| `sub.footprint_census(rec)` | `acquire()` returns `n_edges` + `footprint_sha256`; the census (`partners`, `zero_input_edges`, `z_edges`) needs the matrix diff, as `phase7b_analysis.py` computes it |
| `final.get("association_id")` | `"associations"` (a list) — **see F-2** |

**RL-2 is CONFIRMED OPEN.** The adapter must be defined, implemented and validated against the real interface before execution.

### Non-blocking observation — **P-9 and P-10 are not computable from the snapshot alone**

`P-9` (`spike_response_rate`) and `P-10` (`innate_mn9_hz`) both require a **pristine plasticity-disarmed probe** — a simulation. The G3 specification says every candidate must be *"computable from the frozen snapshot alone, before any acquisition."* A disarmed probe is **not an acquisition**, so it does not violate the pre-acquisition rule; **but the spec's "snapshot alone" wording does not cover it.**

**This is a specification-wording gap, not an implementation defect** — P-9 is the *retained expected-fail control* and must be measured. It should be resolved by clarifying the wording at the next amendment, not by changing the candidate set.

---

## 5. RL-2 and RL-3 dispositions

### RL-2 — **OPEN. The adapter must be implemented and validated before execution.**

**Disposition: NOT READY.** The adapter requirement is now fully specified (§4 F-3) — five mappings, each with its real counterpart identified — and validated as *feasible* against the actual interface. **It has not been implemented, and this review does not implement it.**

**Acceptance criteria for the eventual adapter** (for the next decision, not authorized here):

1. `weight_hash()` → `weight_matrix_hash(self.matrix)`, and the pristine comparison uses the same function.
2. `probe_cue()` → `present_cue()` for the cue-alone condition; the returned `associations` list must be mapped to the single expected id, **raising if it is absent, empty, or contains an id other than the one `acquire()` returned**.
3. The **co-sugar control** must use `step(InputEvent(...))` with both cue and drive ports — `present_cue` cannot express it — and must read `Observation.rates_hz[MN9_L]` and `Observation.n_spikes`.
4. `footprint_census()` must compute `partners`, `zero_input_edges` and `z_edges` from the matrix diff, **using the same definitions as `phase7b_analysis.py`** so the values are comparable to the incumbent P1 census.
5. The adapter must be validated by a **bit-identity check against the incumbent ICA-M1-1 path** — the same acquisition and probe sequence must reproduce the preserved `association.json` values (L_A 84.0 Hz, wrong cue 0.0 Hz, pristine hash `384406e9278ae0c0`).
6. **The adapter must be pinned by sha256 from post-commit on-disk bytes** before any run.

### RL-3 — **RESOLVED IN FAVOUR OF IMPLEMENTATION, with a caveat. P-6 must not be withdrawn.**

**Disposition: IMPLEMENT P-6.** `in_degree` **is** computable from the frozen snapshot via the CSC transpose — the data exist, and the fix is small. Measured read-only values:

| Candidate | in_degree | out_degree |
|---|---:|---:|
| GNG521 (group) | 82 | 30 |
| GNG557 (group) | 19 | 26 |
| GNG491 | 101 | 47 |
| GNG610 | 30 | 60 |

**The caveat, stated honestly:** these values **do not track the acquisition outcomes either** — L_B (GNG491) has the *highest* in_degree (101) and **acquired**; L_C (GNG557) has 19 and **failed**. **P-6 is therefore a candidate worth measuring, not an obviously good one**, and it should be expected to fail like P-1.

**Withdrawing P-6 would have been the wrong call** — it would have removed a candidate from the preregistered set on the basis of an *unimplemented* computation rather than a measurement. **Implementing it and letting it be tested is the scientifically correct disposition.**

**Required change:** `route_structure` must compute in-degree from the CSC transpose (`W.tocsc()` → `indptr` deltas), matching the values above.

---

## 6. Remaining execution blockers

| # | Blocker | Severity | Resolution path |
|---|---|---|---|
| **F-1** | G3 leg-2 computed in the wrong direction | **BLOCKER** | Fix `route_structure` to read `W[:, mn9]` (incoming). Re-verify against the Phase 2 screen: GNG521 → 96, GNG557 → 92. **Re-run the G3 candidate calculation against the snapshot and record the result before any run** |
| **F-2** | Harness reads `association_id`; the API returns `associations` (list) | **BLOCKER** | Resolve inside the adapter (RL-2 criterion 2), with a loud failure when the id is absent or mismatched |
| **F-3 / RL-2** | The adapter is not implemented | **BLOCKER** | Implement + validate against the real interface, including the bit-identity check against the preserved ICA-M1-1 path |
| **RL-3** | `in_degree` returns 0 | **moderate** | Implement via the CSC transpose. **Do not withdraw P-6** |
| **Spec wording** | P-9/P-10 need a disarmed probe, not "snapshot alone" | **minor** | Clarify the G3 specification wording at the next amendment; **do not change the candidate set** |
| **RL-4** | G3 candidates never computed against the real snapshot | **consequence of F-1** | Falls out of the F-1 fix; the result must be recorded before any run |
| **RL-6** | The limits-of-predictability characterisation (G3 §4.2 items 2–3) is not automated | **minor** | It is a reporting task over the emitted tables; not a blocker |

**Nothing else blocks execution.** The analysis machinery, the six-item evidence enforcement, the verdict logic and the stand-in detection are all sound.

**One expectation that should be stated in advance:** once F-1 is fixed, **P-1 (and probably P-6) are expected to fail as learnability predictors on the DEV cues** — the corrected leg-2 does not separate the outcomes. The likely honest result is `NOT-PREDICTIVE (BOUNDED)`, **which is a legitimate Level 2-relevant finding**: it would establish that acquisition must be *measured*, not *screened*, constraining every future protocol. **That expectation must be recorded before the run so a negative result is not misread as a defect.**

---

## 7. Verified repository and evidence integrity

**This review was read-only. Nothing was modified.**

| Check | Result |
|---|---|
| Icarus `main` HEAD | `135a8d661acc59f6f2f487e1827c493d36dd18b1` — **unchanged** |
| Working branch HEAD | `f0193a87d227ef3d9174d6006319d5b59141b8f5` |
| Working tree | **clean** (0 dirty files) |
| `git diff main --name-only` | exactly the 6 inventoried files — **nothing else** |
| `results/` dirty files | **0** — no artefact written by the review |
| `fly/` source modified | **none** |
| ALS repo | clean, HEAD `b9c6d3d` — **unchanged** |
| V5.1 frozen package | **94/94 pins intact**, manifest `dcb08710…` |
| `execution_authorized` | **false** |
| V5.1 execution evidence | `4267ef97…` / `62523c88…` — **unchanged** |
| V5 execution evidence | `c74284fd…` — **unchanged** |
| V4 execution evidence | `31a8c6ee…` — **unchanged** |
| Authorization records | **13 — none added** |
| Collective analysis | byte-identical `67bcd824…` |
| Consistency verifier | **PASS, exit 0** |
| Seeds drawn or accessed | **none** |
| Experiments run | **none** |

**Review probes** were written to the Hermes scratch directory, never into either repository, and read only the frozen snapshot matrix and the committed sources.

---

## 8. Review method

Three read-only probes, executed against the **committed** tree:

1. **`review_probe_g3.py`** — the G3 candidate calculation vs the Phase 2 screen (F-1), the in-degree measurement (RL-3), and the P-9/P-10 computability question.
2. **`review_probe_fidelity.py`** — the ten scientific-fidelity and evidence-integrity checks the owner specified, each verified against the approved specification documents rather than against the implementation's own docstrings.
3. **`review_probe_criterion.py`** — an exhaustive scan of the G3 verdict space over all VAL compositions, and the null-predictor safety property.

**Two findings I initially recorded turned out to be errors in my own probes, and both are corrected above:** a string-matching failure against the spec's typographic forms ("4 reps", "≥ 3 of 4", "≥20"), and an assumption that `CRITERION-TOO-WEAK` was unreachable — the exhaustive scan showed it is reachable at six VAL compositions. **Neither was an implementation defect.** The implementation defects that remain (F-1, F-2, F-3) were each confirmed by direct measurement against the real interface, not inferred.

---

## 9. The standing picture

**Unchanged by this review:** H1 SUPPORTED · H2 SUPPORTED · H3 NOT ESTABLISHED · **M1 NOT QUALIFIED** · **SiR Level 1 — Experimental Integration**.

**The objective remains Level 2 — Unified Cognitive Prototype**, and this review is a step toward it rather than a detour: **the instrument now has a documented, machine-checked specification, a working verdict machinery, and a known list of what is still wrong.** The three defects found are all in the *connector between the instrument and the real substrate* — exactly the layer the V5 and V5.1 failures lived in, and exactly the layer a synthetic suite cannot exercise.

**The owner's framing is the right one: infrastructure first.** A G2/G3 run against the real substrate before F-1, F-2 and F-3 are fixed would produce either an INVALID matrix (F-2), a screen that admits everything (F-1), or both — and either outcome would be uninterpretable.

**The next decision is the owner's:** resolve the blockers, or accept them as known limitations of the instrument. **This review authorizes nothing.**
