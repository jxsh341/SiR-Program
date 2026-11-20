# ICA-G2/G3 — Specification-to-Implementation Traceability

**Status:** **IMPLEMENTATION COMPLETE — NOTHING EXECUTED.** No experimental run, no seed allocation, no real-data collection, no freeze, no preregistration, no authorization record.
**Branch:** `feature/ica-g2-g3-protocol` (off `main` @ `135a8d6`)
**Date:** 2026-11-16
**Decision origin:** owner's authorization of protocol implementation, 2026-11-16.

**Governing constraint (owner):** *Do not change hypotheses, endpoints, thresholds, candidate definitions or statistical criteria during implementation.* **No hypothesis, endpoint, threshold, candidate definition or statistical criterion was changed.** One amendment was required to make a specified verdict class reachable; it is recorded as **Amendment A1** in §5 and is a branch-ordering correction, not a criteria change.

---

## 1. Files

| File | Role | Lines |
|---|---|---|
| `scripts/ica_g2_g3_spec.py` | Frozen constants, six-item evidence validation, G2 cell verdict logic, G3 fail-closed verdict logic, exact Clopper–Pearson | ~430 |
| `scripts/ica_g2_harness.py` | G2 cell runner; assembles the six-item per-rep evidence record; stand-in detection; seed-injection guard | ~300 |
| `scripts/ica_g3_predictor.py` | Candidate predictors computed from the frozen snapshot alone; DEV threshold fitting; confusion; screen exclusions | ~210 |
| `scripts/ica_g2_g3_analysis.py` | The frozen analysis — the ONLY component that emits verdicts | ~260 |
| `tests/test_ica_g2_g3_protocol.py` | Synthetic test suite (77 tests) | ~700 |
| `.gitignore` | G2/G3 output-directory whitelist so raw artefacts stay recoverable | +10 |

---

## 2. Specification → implementation map

### 2.1 G2 protocol specification

| Spec requirement | Implementation | Test coverage |
|---|---|---|
| §3.1 Factors: cue × definition × dose × drive × reps | `spec.CUES`, `spec.DEFINITIONS`, `spec.DOSES`, `spec.DRIVE_CONFIGS`, `spec.REPS` | `test_frozen_constants_unchanged`, `test_candidate_definition_factor_is_preserved` |
| §3.1 **Dose as a hypothesis, not a premise** | `spec.HYPOTHESES["H2-3"]` recorded; dose levels 20/40/80 with 80 as the stated ceiling | `test_frozen_constants_unchanged` |
| §3.2 Mandatory cells (8) | `spec.MANDATORY_CELLS`; `harness.build_cell_list()` | `test_mandatory_cells_include_the_failure_reproduction_cells` |
| §3.2 **Incumbent cells are reproduction checks** | Mandatory cells include L_C/L_D single@20 — the FAILURE reproduction cells | same test |
| §3.3 Five controls | `spec.CONTROL_NAMES`, `spec.validate_rep` control checks | `test_no_learning_control_*`, `test_wrong_cue_control_must_be_silent`, `test_cosugar_must_be_in_band` |
| §3.3 **C-cosugar is the discriminating control** | `COSUGAR_BAND = (78.0, 88.0)` enforced on every rep | `test_cosugar_must_be_in_band` |
| §4 Acquisition defined **independently of separability** | `spec.rep_acquired` evaluates A1–A6 only; separability is absent from the criterion set | `test_acquisition_criteria_exclude_separability` |
| §4 Cell verdicts (5 classes) | `spec.cell_verdict` → ACQUIRED-RELIABLE / ACQUIRED-VARIABLE / NOT-ACQUIRED / MIXED / INVALID | `test_acquired_reliable_verdict`, `test_acquired_variable_verdict`, `test_not_acquired_verdict`, `test_mixed_verdict_is_its_own_verdict`, `test_invalid_verdict_when_evidence_is_missing` |
| §4 **MIXED is its own verdict, never folded into PASS** | `cell_verdict` returns MIXED separately; `_overall_class` treats ACQUIRED-VARIABLE as MIXED, and only all-ACQUIRED-RELIABLE yields PASS | `test_analysis_mixed_class`, `test_analysis_pass_class` |
| §4 Invalid reps **reported, not dropped** | `cell_verdict` returns `invalid_reps` and a reduced `n_valid` | `test_invalid_reps_are_reported_not_dropped` |
| §5 Reliability with exact CIs | `spec.clopper_pearson` (scipy `beta.ppf`) | `test_clopper_pearson_known_values`, `test_clopper_pearson_interior` |
| §2.6 Preregistered null-interpretation order | `spec.NULL_INTERPRETATION_ORDER` (4 steps) | frozen-constant check |
| §6 Six-item evidence requirement | `spec.EVIDENCE_ITEMS`, `spec.validate_rep`, `harness.evidence_record` | `test_missing_evidence_item_is_detected` (parameterised over all 6) |
| §6 Item 5 = evidence the state reached the consumer | `validate_rep` checks the consumer `association_id` **equals** the acquired id | `test_incorrect_association_id_is_detected`, `test_missing_association_id_is_detected` |
| §6 Invalid substrate participation | `validate_rep` checks api_version, schema_version, pristine_hash, snapshot, cue bodies | `test_invalid_substrate_participation_is_detected` (parameterised over 5 fields) |
| §6 Stand-in-proof markers | `spec.SUBSTRATE_MARKERS`; `spec.check_fixed_value_stand_in`; `harness.check_stand_in_substitution` | `test_fixed_value_across_reps_is_a_stand_in_signature`, `test_single_fixed_indicator_alone_is_not_a_stand_in`, `test_harness_cannot_silently_substitute_a_stand_in` |
| §8 Seed discipline — **no allocation** | `harness.assert_seed_injected` raises `SeedNotInjected` | `test_harness_refuses_to_run_without_an_injected_seed`, `test_harness_accepts_an_injected_seed` |

### 2.2 G3 protocol specification

| Spec requirement | Implementation | Test coverage |
|---|---|---|
| §2 Candidate predictors P-1…P-10, computable **pre-acquisition** | `spec.PREDICTORS`; `ica_g3_predictor.route_structure` + `candidate_values` read the snapshot only | `test_frozen_constants_unchanged` |
| §2 **P-9 retained as the expected-fail control** | `spec.EXPECTED_FAIL_CONTROL = "P-9"` | `test_p9_is_retained_as_expected_fail_control` |
| §2.4 **p1a_dev/f_floor are NOT learnability predictors** | `spec.UNLEARNABILITY_METRICS`, excluded from `spec.PREDICTORS` | `test_p1_metrics_are_not_learnability_predictors` |
| §3 Development/validation separation | `analyze_g3(dev_rows, val_rows, …)` takes disjoint sets; thresholds fitted on DEV only | `test_g3_*` |
| §3.3 Excluded cues are `EXCLUDED-BY-SCREEN`, **never FAILED** | `pred.screen_exclusions` returns reasons; `analyze_g3` publishes them separately from outcomes | `test_g3_exclusion_does_not_become_a_failure` |
| §4.1 Criteria V1–V5 | `spec.g3_verdict` evaluates each | `test_g3_predictive_verdict` and the per-criterion tests |
| §4.1 **V2 forbids predicting acquirable for cues that then fail** | `V2_false_negatives_on_expected_fail` counts predicted-ACQUIRED / observed-NOT-ACQUIRED | `test_g3_false_negative_blocks_usefulness` |
| §4.1 V3 threshold transferred, not refitted | `analyze_g3` applies the supplied DEV threshold unchanged; `threshold_transferred` recorded | `test_threshold_from_dev_midpoint`, `test_threshold_rejects_overlapping_classes` |
| §4.1 V5 exclusion-rate bound | `v5_bounded` computed once at screen level | `test_g3_bounded_by_screen` |
| §4.2 **`NOT-PREDICTIVE (BOUNDED)` is a full outcome** | Emitted by `g3_verdict`; `predictor_failed` carries the per-candidate breakdown | `test_g3_not_predictive_bounded`, `test_g3_reports_failed_predictors_as_results` |
| §4.3 Fail-closed `PREDICTIVE-INCONCLUSIVE` | Emitted when VAL lacks an outcome class | `test_g3_predictive_inconclusive_without_fail_class`, `…without_succeed_class` |
| §5 Null-predictor and anti-predictor controls | `analyze_g3` emits `null_predictor` and `anti_predictor` | `test_g3_null_and_anti_predictors_are_reported`, `test_g3_criterion_too_weak_when_null_predictor_passes` |
| §4.4 Complete fail-closed verdict logic | `spec.g3_verdict` — all five classes reachable | all five G3 verdict tests |

### 2.3 Evidence requirements

| Requirement | Implementation | Test coverage |
|---|---|---|
| §2 Six items, arm missing any is INVALID | `spec.validate_rep` returns problems; `cell_verdict` → INVALID | `test_missing_evidence_item_is_detected`, `test_empty_evidence_item_is_detected` |
| §3 Stand-in-proof markers | `spec.SUBSTRATE_MARKERS` | `test_fixed_value_across_reps_is_a_stand_in_signature` |
| §3 Symmetric no-learning control | `validate_rep` + `rep_acquired` A6 | `test_no_learning_control_must_be_silent`, `test_no_learning_control_hash_must_be_unchanged`, `test_no_learning_control_failure_fails_a6` |
| §4 Control matrix | `spec.CONTROL_NAMES` | control tests above |
| §5 Anti-patterns | `validate_rep` rejects each | as above |
| §6 Per-rep record schema | `harness.evidence_record` emits exactly the specified keys | `test_valid_rep_has_no_problems` |
| §7 G3-specific evidence E7.1–E7.10 | `analyze_g3` emits the prediction table, exclusion list, exclusion rates, null/anti results, outcome composition, per-candidate matrices, `predictor_failed` | G3 tests |
| §8 **Retain raw artefacts** | `analyze.raw_checksums` emits a SHA-256 manifest; `.gitignore` whitelists the output dir at the correct per-level depth | `test_raw_checksums_manifest`; `git check-ignore` verified externally |

### 2.4 Statistical analysis plan

| Requirement | Implementation | Test coverage |
|---|---|---|
| P1 Rep is the unit of analysis | `group_by_cell` → `cell_verdict` per rep | all G2 cell tests |
| P2 Non-aggregating verdicts | MIXED separate; invalid reported | mixed/invalid tests |
| P3 Trajectories, not endpoints | `analyze_g2` emits `cue_alone_curves` per cell | covered by the cell record |
| P4 No significance testing on the primary endpoint | Exact CIs only; no p-value anywhere in the analysis | `test_clopper_pearson_*` |
| P5 The frozen analysis emits the tables | `analyze_g2` / `analyze_g3` are the sole verdict producers | structural |
| P7 Incomplete ≠ verdict | `IncompleteArtifacts` raised on missing/malformed artefacts | `test_read_jsonl_raises_on_missing_file`, `test_read_jsonl_raises_on_malformed_json` |
| §2.3 Cell-level verdict rules | `spec.cell_verdict` | G2 cell tests |
| §2.6 Pre-registered null-interpretation order | `spec.NULL_INTERPRETATION_ORDER` | frozen-constant check |
| §2.7 Reproduction gate | Mandatory cells tracked; `missing_mandatory_cells` reported | `test_analysis_reports_missing_mandatory_cells` |
| §2.8 No selective reporting | `cells_preregistered` vs `cells_reported` emitted | `test_analysis_reports_missing_mandatory_cells` |
| §3.3 Per-candidate breakdown incl. failures | `predictor_failed` with `failed_criteria` + `criteria` | `test_g3_reports_failed_predictors_as_results` |
| §3.4 Complete fail-closed logic | `spec.g3_verdict` | five G3 verdict tests |
| §3.5 Exclusion accounting | `EXCLUDED-BY-SCREEN` published with reasons and rates | `test_g3_exclusion_does_not_become_a_failure` |
| §4 Frozen-script requirements | `check_scope` raises on empty/wrong scope | `test_scope_guard_raises_on_empty`, `test_scope_guard_raises_on_wrong_count`, `test_analysis_refuses_empty_scope` |
| §6 Reporting format | `raw_checksums` + `cells_preregistered`/`cells_reported` + per-rep tables | `test_raw_checksums_manifest` |

---

## 3. Defects the synthetic suite caught

**The test suite did its job. Twelve defects were found and fixed during implementation; every one was a real defect in the implementation or in my own specification, not a test artefact.**

| # | Defect | Severity | Fix |
|---|---|---|---|
| D1 | `NameError: field` — dataclass import missing | blocker | added `field` to the import |
| D2 | `CONTROL_NAMES` used `pristine`/`wrong_cue`/`cosugar`/`no_learning`/`guard` but the record keys are `pristine_hz`/`wrong_cue_hz`/… | **every valid rep reported as invalid** | aligned the constant with the record schema |
| D3 | **Hand-rolled Clopper–Pearson returned the complement of the correct interval** (0.36624 vs the true 0.36942 for 0/8) | **every CI was wrong** | replaced with `scipy.stats.beta.ppf` — scipy is already a declared dependency (`pyproject.toml`: `scipy>=1.14,<2`) |
| D4 | `threshold_from_dev` rejected *separated* classes as "overlapping" | predictor unusable | corrected the comparison direction |
| D5 | Stand-in check flagged on a **single** fixed indicator | **every real cell would be invalidated** | now requires ≥ 2 independent indicators |
| D6 | Stand-in check treated a fixed `association_id` as a signature | **every real cell would be invalidated** — the id is `assoc_<footprint_sha>`, derived from the *structural* footprint, so it legitimately repeats across reps (the dossier records the identical sha across the independent n=1 ICA-M1-1 and E1 runs) | removed that indicator, with the reason recorded in the code |
| D7 | V5 was computed per candidate instead of once at screen level | inconsistent | computed once and applied to every candidate |
| D8 | `BOUNDED-BY-SCREEN` was **unreachable** — V5 is part of each candidate's `all_pass`, so the "no candidate satisfies" branch always fired first | **a specified verdict class could never be emitted** | **Amendment A1** (§5) |
| D9 | `predictor_failed` carried the raw result without the per-criterion breakdown | the required breakdown was unreadable | merged the criteria into each failed entry |
| D10 | `rep_verdicts` lost the rep index (broken zip) | per-rep results unattributable | built the list directly |
| D11 | An `ACQUIRED-VARIABLE` cell counted toward an overall **PASS** | **a variable cell could read as a clean success** | only all-`ACQUIRED-RELIABLE` yields PASS |
| D12 | `raw_checksums` raised on paths outside the repo root | the manifest could not be written | falls back to the absolute path |

**D3, D5, D6, D8 and D11 were all cases where a plausible-looking implementation would have produced scientifically wrong results** — wrong confidence intervals, invalidated real cells, an unreachable verdict class, and a variable acquisition presented as a clean pass. **This is the argument for the synthetic suite: none of these would have been visible until real data was collected, at which point they would have been expensive or invisible.**

---

## 4. Mandated checks — status

| Owner requirement | Status | Evidence |
|---|---|---|
| Use synthetic fixtures for implementation testing | **MET** | the entire suite runs on synthetic fixtures; no real substrate is constructed |
| Demonstrate that all verdict classes can actually be emitted | **MET** | 5 G2 cell verdicts + 5 G3 verdicts + 6 analysis classes, each with a test that emits it |
| Test missing evidence | **MET** | `test_missing_evidence_item_is_detected` — parameterised over all six items |
| Test incorrect association IDs | **MET** | `test_incorrect_association_id_is_detected` |
| Test incomplete outcome classes | **MET** | `test_g3_predictive_inconclusive_without_fail_class` / `…without_succeed_class` |
| Test invalid substrate participation | **MET** | `test_invalid_substrate_participation_is_detected` — parameterised over 5 identity fields |
| Ensure the harness cannot silently substitute a stand-in | **MET** | `test_harness_cannot_silently_substitute_a_stand_in`, `test_stand_in_signature_invalidates_the_cell` |
| Preserve historical results and existing source data | **MET** | no file under `results/` was written; no `fly/` source was modified |
| Do not change hypotheses, endpoints, thresholds, candidate definitions or statistical criteria | **MET** | Amendment A1 changes a branch *order* only; §2 maps every criterion to its implementation |
| Preserve acquisition and representational separability as separate verdicts | **MET** | `test_acquisition_criteria_exclude_separability` |
| Preserve the candidate-definition factor | **MET** | `test_candidate_definition_factor_is_preserved` — asserts at least one cue distinguishes single from group, so the factor cannot go inert |
| Retain P-9 as the expected-fail control predictor | **MET** | `test_p9_is_retained_as_expected_fail_control` |
| Do not turn predictor failure into a candidate-exclusion mechanism | **MET** | `test_g3_exclusion_does_not_become_a_failure` — an excluded cue is absent from the outcome table and published as `EXCLUDED-BY-SCREEN` |
| Preserve the no-learning control | **MET** | three dedicated tests; it is also criterion A6 |

---

## 5. Amendment A1 — G3 verdict branch ordering

**Recorded before any run. This is an amendment, not an erratum** (there are no results).

**Discovery.** The synthetic suite could not emit `BOUNDED-BY-SCREEN`. The specified branch order was:

```
no candidate satisfies V1..V5  ->  NOT-PREDICTIVE (BOUNDED)
VAL screen exclusion exceeds V5 ->  BOUNDED-BY-SCREEN
```

**The defect.** V5 is one of the five criteria in each candidate's `all_pass`. When the screen excluded too many validation cues, **every** candidate therefore failed `all_pass`, so the *first* branch always fired and `BOUNDED-BY-SCREEN` was unreachable. **A specified verdict class could never be emitted** — precisely the "a protocol that can only report one kind of result" failure the owner warned against.

**The fix.** Swap the two mutually exclusive branches so the screen bound is checked first:

```
VAL screen exclusion exceeds V5 ->  BOUNDED-BY-SCREEN
no candidate satisfies V1..V5  ->  NOT-PREDICTIVE (BOUNDED)
```

**What did NOT change.** No hypothesis, endpoint, threshold, candidate definition, statistical criterion, or class of cue was altered. V1–V5 are unchanged. All five verdict classes are unchanged. Only the order of two mutually exclusive branches changed.

**Why this ordering is the scientifically correct one.** V5 exists to distinguish *"the predictor works"* from *"the predictor works only because the hard cases were filtered out"*. That distinction applies to a **negative** verdict as much as a positive one: if the validation screen removed a large fraction of the candidate set, then `NOT-PREDICTIVE (BOUNDED)` would be a claim about a **filtered** candidate set, not about the substrate's predictability. Reporting it as `BOUNDED-BY-SCREEN` states what is actually known — *the held-out evaluation was compromised* — and leaves the predictor's question unanswered rather than answered on compromised data.

---

## 5a. Amendment A2 — measurement isolation in the G2 cell runner (hardening; the original defect claim was withdrawn)

**Recorded before any run. This is an amendment, not an erratum** (there are still no results).

> **CORRECTION (2026-11-20, later the same day).** This amendment was first
> written as a *defect fix*: it claimed that the G2 cell runner's measurement
> could change the state it measures. **That claim was wrong and is
> withdrawn.** An independent read-only audit reached the opposite verdict,
> and I verified it against the source and a direct experiment before
> accepting it. The text below is the corrected account. The code change
> stands — as **hardening**, which is what it actually is — and the reason
> it was made has changed.

**What was claimed, and why it was wrong.** The claim was that the cell runner arms plasticity (`ica_g2_harness.py:310`) and then runs every measurement probe — `probe_cue` (~320), `probe_cue_against` (~328), `probe_cosugar` (~337) — with plasticity still armed, and that since the probe is `present_cue` → `self.step(ev)`, the probe advances the network and could alter the weights it is measuring.

It does not. `step()` applies no plasticity — its own docstring says *"Pure simulation step (no plasticity, regardless of learning state)"* (`fly/api.py:399`) — and the `HebbianRule` only accumulates pending updates from observed (pre, post) coincidences (`fly/plasticity.py:234-260`), which a cue-only probe does not produce. The decisive experiment, on the real substrate:

```
DISARMED probe: 384406e9278ae0c0 -> 384406e9278ae0c0   changed=False
ARMED probe:    384406e9278ae0c0 -> 384406e9278ae0c0   changed=False
ARMED probe 2:  384406e9278ae0c0 -> 384406e9278ae0c0   changed=False
rule pending after the armed probes: 0
```

The matrix is bit-identical across armed probes. **The path was clean.** *(A substrate-API probe only: no protocol seed band was touched, no G2 cell was run, nothing was written.)*

**What survives, and what is changed** (committed in `fly-cognition` as `bbabb50`):

1. **Make the isolation explicit** — `sub.disarm()` immediately after the acquisition and before any probe. The measurement no longer *depends* on `step()` staying plasticity-free; it is protected by construction.
2. **Make a regression detectable** — `validate_rep` now requires the within-rep weight-hash trail to be constant, and a changed trail makes the rep **INVALID** (reported, not dropped, like every other failed evidence item). If a future substrate version ever applied plasticity inside a step, the trail would vary within a rep and the rep would fail instead of passing silently.

**What did NOT change.** No hypothesis, endpoint, threshold, candidate definition, statistical criterion, verdict class, or acquisition protocol. The six acquisition criteria A1–A6 are unchanged; the new check can only invalidate a rep, never promote one. The stand-in detector keeps its signal: with plasticity disarmed the trail is constant *within* a rep and still differs *between* reps, because each rep's acquisition lands on a different footprint.

**A consequence, recorded rather than omitted.** The "acquisition curve" is eight independent probes at distinct seeds of the **same** post-acquisition state. It is a repeated measurement, not a time series of one acquisition. The code comment calling it "probe points within an acquisition" overstated it; the label is corrected.

**Tests and mutation.** Three tests added (the measured substrate is disarmed before any probe — via a substrate double that records the call order; a rep whose state changed during measurement is INVALID; a constant trail is not penalised). The suite is **115 passed**. The mutation ledger gains mutants 7 and 8, both caught by the test that pins the property, plus a **control run** that establishes `test_package_split_is_byte_identical_on_regeneration` as a copy artefact — which re-opens the attribution of the ledger's mutant 3, recorded in the ledger rather than left standing.

**Still not done:** no execution, no substrate constructed for any protocol purpose, no seed allocated, no result produced. The protocol remains unexecuted.

---

## 6. Boundaries — what was NOT done

| Not authorized | Status |
|---|---|
| Experimental execution | **NOT DONE** — no substrate was constructed, no simulation run |
| Experimental seed access or allocation | **NOT DONE** — `assert_seed_injected` raises without an injected base; the harness draws nothing |
| Real-data collection | **NOT DONE** — every test uses synthetic fixtures |
| Freeze or preregistration | **NOT DONE** — no preregistration document was created or committed |
| Authorization record creation | **NOT DONE** |
| Changes to Icarus `main` | **NOT DONE** — all work is on `feature/ica-g2-g3-protocol`; `main` is untouched |
| Hybrid integration experiments | **NOT DONE** — no file in `SIR program/` was modified by this work |
| Promotion of historical n=8 evidence | **NOT DONE** — the n=8 branch and `main` are unchanged |

---

## 7. Changed-file inventory

| File | Change | Category |
|---|---|---|
| `scripts/ica_g2_g3_spec.py` | **new** | implementation |
| `scripts/ica_g2_harness.py` | **new** | implementation |
| `scripts/ica_g3_predictor.py` | **new** | implementation |
| `scripts/ica_g2_g3_analysis.py` | **new** | implementation |
| `tests/test_ica_g2_g3_protocol.py` | **new** | test suite |
| `.gitignore` | **modified** — G2/G3 output whitelist | infrastructure |

**No file under `fly/` was modified. No file under `results/` was written. No file in `SIR program/` was modified.**

### 7.1 Commit

**Branch:** `feature/ica-g2-g3-protocol` · **Commit:** `f0193a87d227ef3d9174d6006319d5b59141b8f5` · **Parent (main):** `135a8d661acc59f6f2f487e1827c493d36dd18b1`

### 7.2 Post-commit on-disk hashes

**Pinned from post-commit working-tree bytes**, because `core.autocrlf=true` rewrites working-tree files to CRLF at commit and changes the hash — a pre-commit pin would fail the launcher's own sha guard. **These are the values a future launcher must pin against.**

```
856f1d18378211be5c56bf04265f2a636092457d41e333dd9147d55e445ff998  scripts/ica_g2_g3_spec.py
bc4659ad42321c628f899b2667543ac0c610c761a548c9f7e480b3459034c4ee  scripts/ica_g2_harness.py
68fc307e403a92ed91bab899cc64ed80048fe535b1c73c7ab521033099b13185  scripts/ica_g3_predictor.py
4c69367b449e6dd9c1f4b4fa933705b0aca2775126ebceb2098a5aa7624439ab  scripts/ica_g2_g3_analysis.py
0e34f35b81a6861aa7270ef96536a69ac6e6a2ed780688ff8906e845b270c71f  tests/test_ica_g2_g3_protocol.py
e168d2fed672a9249bd83009ee24220d09fccd35dd01b3e41b20e3b15ca14e1f  .gitignore
```

**After any commit touching a pinned file, recompute and re-pin before launching.**

### 7.3 Test results

```
uv run pytest tests/test_ica_g2_g3_protocol.py -q
  77 passed in 1.51s

uv run pytest -q                    (full repository suite)
  283 passed, 1 warning in 441.10s (0:07:21)
  EXIT=0
```

**283 = 206 pre-existing + 77 new.** The pre-existing suite is unaffected: no regression, no existing test modified. The single warning is pre-existing (`SparseEfficiencyWarning` in `tests/test_lif.py`, unrelated to this work).

### 7.4 Repository integrity at implementation close

| Check | Result |
|---|---|
| Icarus `main` HEAD | `135a8d6` — **unchanged** |
| Working branch HEAD | `f0193a8` (6 files, +2083 lines, 0 deletions) |
| `git diff main --name-only` | exactly the 6 inventoried files — **nothing else** |
| `results/` dirty files | **0** — no artefact written |
| `fly/` source modified | **none** |
| ALS repo | clean, HEAD `b9c6d3d` — **unchanged** |
| Working tree | clean vs HEAD |
| `SIR program/` | documentation only; no code, no evidence |

---

## 8. Residual limitations of the implementation itself

| # | Limitation |
|---|---|
| **RL-1** | **The harness has never been executed against the real substrate.** Its control flow is unit-tested only through `evidence_record` and the synthetic record path. The first real run may still surface wiring issues — which is exactly why the launcher pre-flight smoke test is required before any background run. |
| **RL-2** | `run_cell` calls a substrate interface (`weight_hash()`, `probe_cue()`, `footprint_census()`) that is **not** the current `fly/api.py` surface. **The adapter is not implemented** — connecting it is part of the execution decision, not this implementation. The harness is therefore **not yet runnable against the real substrate**, and this is deliberate: the adapter would need the real API and is out of the authorized scope. |
| **RL-3** | `route_structure` computes in-degree as `0` — the CSC transpose is not implemented. P-6 (`in_degree`) is therefore **not yet meaningful**. P-6 must be implemented before any G3 run, or it must be withdrawn as a candidate. |
| **RL-4** | The G3 structural candidates have not been computed against the real snapshot, so the **candidate-vs-measurement agreement** (e.g. whether `leg2_max` for GNG557 reproduces the phase-2 screen's ≈92) is unverified. |
| **RL-5** | The six-item evidence record is validated for **presence and consistency**, but the analysis does not yet cross-check the raw substrate artefacts against the record — that cross-check belongs with the real run. |
| **RL-6** | The `predictor_failed` breakdown reports criterion outcomes, but the **limits-of-predictability characterisation** required by G3 §4.2 items 2–3 (systematic vs idiosyncratic failures; minimum additional information required) is **not yet automated** — it is a reporting task over the emitted tables. |

**RL-2 and RL-3 are the two that would block an execution decision** and are flagged deliberately rather than quietly deferred.

---

## Addendum — 2026-11-16: remediation closure and experimental package

**Remediation (commit `63c16b7`) and package preparation (commit `38c930c`).**

### The five review findings are now closed

| Finding | Was | Now | Evidence |
|---|---|---|---|
| **F-1** | `route_structure` read MN9_L's OUTGOING edges (`matrix.indptr[mn9_i]`) and scoped leg-2 to no one — every candidate got leg-2 = 3.0 and the screen admitted everything | reads the INCOMING column `W[:, MN9_L]` via CSC, scoped to the cue's own leg-1 targets | **reproduces Phase 2 exactly** for all five candidates on `max_leg2`, `n_strong_routes` and `coincident_leg1` |
| **F-2** | harness read `final.get("association_id")`; `present_cue()` returns `associations` as a list, so the value silently became `""` | `probe_cue_against()` maps the list strictly and raises `AssociationIdentityError` on empty/mismatch | against the real API: returns the acquired id; a bogus id raises; an unacquired cue raises |
| **F-3** | the adapter was not implemented — the harness was not runnable against the real substrate | `scripts/ica_g2_adapter.py` implements all five mappings against `fly/api.py`; AST scan enforces no stand-ins | real-API validation reproduces ICA-M1-1 exactly (assoc `assoc_43313db60de5`, 25 edges, 84.0 Hz, wrong cue 0.0 Hz, retention holds, no-learning control silent); the full harness cell passes **all six** evidence items |
| **RL-3** | `in_degree` hardcoded `0` — P-6 meaningless | computed via the CSC transpose, verified against a manual `Wcsc.indptr` computation | P-6 now separates the DEV classes; values 82 / 101 / 8 / 30 |
| **RL-4** | G3 structural candidates unverified against the real snapshot | computed and cross-checked against `phase2_pool_prefilter.py`'s own `group_routes` | five-for-five agreement on all three shared fields |

**Also self-caught:** `n_spikes` — one of the six `SUBSTRATE_MARKERS` the stand-in detector inspects — was silently defaulting to `0` because `present_cue()` discards the `Observation` it creates. A fixed value across reps is precisely the stand-in signature. The adapter now **observes** the real `Observation` (wrapping `sub.step` for the call duration, restoring it in `finally`, asserting exactly one observation); the harness reads `p["n_spikes"]`, so a missing key raises. Real values: 10,682–11,325, varying.

### The experimental package is prepared (not frozen, not authorized)

| Item | Location | Status |
|---|---|---|
| Package specification | `docs/SIR_G2_G3_EXPERIMENTAL_PACKAGE_SPECIFICATION.md` | prepared |
| DEV/VAL split (generated) | `fly-cognition/results/ica_g2_g3/G2_G3_SPLIT.json` | generated, git-tracked, byte-identical on regeneration |
| Seed manifest (generated) | `fly-cognition/results/ica_g2_g3/G2_G3_SEED_MANIFEST.json` | generated, git-tracked, byte-identical on regeneration |
| Generator | `fly-cognition/scripts/ica_g2_g3_package.py` | committed |
| Pre-execution expectation register | `docs/SIR_G2_G3_PRE_EXECUTION_EXPECTATION_REGISTER.md` | recorded before any execution |
| Remediation report | `docs/SIR_G2_G3_REMEDIATION_REPORT.md` | delivered |

**The split, in one table:**

| Partition | Members | Rule |
|---|---|---|
| DEV | GNG521, GNG491, GNG557, GNG610 | outcomes already measured and already inspected — screen candidates and fit thresholds only |
| VAL | **98 candidates** from the frozen phase-2 population (789 → screen 111 → −13 previously measured → 98) | never acquired, never screened for outcome, never measured |

**The expected-class split is computed, not chosen.** On DEV, exactly **one** candidate predictor separates the outcome classes — **P-6 (`in_degree`), threshold 56, higher-is-acquirable**. The other seven overlap and cannot be fitted at all. The split is therefore P-6-based: **32 expected-FAIL / 66 expected-SUCCEED**, satisfying the frozen 2/2 minimum with margin.

**This confirms the recorded expectation by computation:** the corrected leg-2 measure does not separate the outcomes and is not even fittable on DEV; applied to the measured values, the structural screen would exclude the cue that acquired (L_B, leg-2 = 0) and admit the cue that failed (L_C, leg-2 = 92).

**Seeds:** 32 DEV slots (base 5,000,000 + i×1000) and 392 VAL slots (base 5,100,000 + i×1000); each slot's expanded space `[base, base+999]`; **1,070,802 seeds claimed, 0 collisions** against every prior space; the allocation is a pure function of the slot index, so it cannot depend on any outcome.

### Current status of the review's remaining blockers

| ID | Disposition |
|---|---|
| **RL-2** (real adapter) | **RESOLVED** — implemented and validated against the real API |
| **RL-3** (P-6 / in-degree) | **RESOLVED** — implemented via CSC transpose, not withdrawn |
| **RL-4** (candidate-vs-snapshot agreement) | **RESOLVED** — G3 reproduces Phase 2 five-for-five |
| **RL-5** (raw-artefact cross-check) | **still open** — belongs with the real run; the analysis does not yet cross-check raw substrate artefacts against the record |
| **RL-6** (limits-of-predictability characterisation) | **still open** — a reporting task over the emitted tables, not yet automated |

**RL-5 and RL-6 do not block a package freeze**, but they must be closed before the verdict is treated as a complete scientific result.

### Test status

- G2/G3 suite: **94 passed** (8 package tests added)
- Full repository suite: **300 passed**, exit 0, on the package commit `38c930c`
- Remediation suite: 292 passed at `63c16b7`
