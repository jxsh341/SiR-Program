# NEXT-1 — Reviewer Handover

**THE PACKET FOR THE INDEPENDENT REVIEWER.** **THE REVIEWER MUST BE SOMEONE WHO
DID NOT BUILD THE PACKAGE.** **THE PRIORITY IS REVIEW, NOT EXPANSION: THE
DESIGN IS FROZEN AT 336 UNITS, AND NO NEW EXPERIMENT, ARM, CONDITION OR CLAIM
IS TO BE PROPOSED OR ADDED UNDER THIS HANDOVER.**

**THE PROTOCOL DIGEST UNDER REVIEW IS **NOT QUOTED HERE**, AND THAT IS A
CORRECTION, NOT AN OMISSION: **THIS PACKET WAS PREVIOUSLY STALE ON EXACTLY THIS
POINT** — IT NAMED A DIGEST THAT WAS NO LONGER THE PROTOCOL's — **WHICH IS WHY
A BOUND DOCUMENT THAT QUOTES THE DIGEST OF THE ARTEFACT IT DESCRIBES IS A
TRAP. **THE REVIEWER's FIRST ACT IS TO RUN THE HANDOVER CHECK BELOW, WHICH
**RECOMPUTES** THE DIGEST, AND TO COMPARE IT WITH THE MANIFEST's.**

**THE DIGEST UNDER REVIEW IS **THE ONE IN THE MANIFEST**
(`authorization/ungranted/sir_next1_preregistration_manifest.json`), AND IT IS
ALSO PRINTED BY `scripts/sir_next1_reviewer_handover_check.py`. **THE REVIEW
SUBMISSION (`docs/SIR_NEXT1_REVIEW_SUBMISSION_2026-12-12.md`) NAMES THE EXACT
IDENTITY TO REVIEW, AND THE PRESERVED PACKAGE IS AN IMMUTABLE GIT TAG, SO THE
ARTEFACT CANNOT MOVE UNDER THE REVIEWER.**

**THE DIGEST HISTORY, AND WHY THE OWNER's NAMED DIGEST IS NOT THE CURRENT ONE.**
**THE OWNER NAMED `a4a91d1418731156e4b33f60d2a511822792446edbd337a918ab7c71cab5d28f`
FOR THIS REVIEW, AND THE PROTOCOL HAS BEEN AMENDED **FOUR** TIMES SINCE, THE
LAST TWO OF WHICH WERE **THE FIXES TO THE FIRST COLD REVIEW's FOUR MAJOR
FINDINGS** AND **THE RESOLUTION OF D9 FROM ITS SOURCE**. **THE DIGEST HISTORY
IS NOT REPRODUCED HERE, AND THAT IS A CORRECTION RATHER THAN AN OMISSION: THE
SECOND COLD REVIEW FOUND **THIS PACKET QUOTING A DIGEST THAT WAS NO LONGER THE
PROTOCOL's** — **THE REVIEWER's OWN PACKET WAS THE PLACE A STALE DIGEST
SURVIVED — SO NO LIVE DIGEST IS QUOTED IN A BOUND DOCUMENT AGAIN. **THE DIGEST
UNDER REVIEW IS **THE ONE IN THE MANIFEST** AND **THE ONE THE HANDOVER CHECK
RECOMPUTES**, AND THE FULL HISTORY IS IN THE REVIEW REPORT AND THE SUBMISSION
DOCUMENT.**

**WHAT THE AMENDMENTS DID AND DID NOT CHANGE: **THE FIRST WAS DECISION-RECORDING
(D1 SETTLED AT 336). **THE SECOND CORRECTED THE THIRTEEN-CELL-CONDITION COUNT,
THE AUDIT's ARITHMETIC, THE IDENTITY SCHEMA, THE PIN's ENFORCEMENT, AND THE
REVIEW CHECKLIST. **THE THIRD RESOLVED D9's SOURCE AND ITS MEASUREMENT BASIS,
AND ADDED THE SCOPING OF E2. **THE FOURTH IS THE FIXES TO THE SECOND COLD
REVIEW's FINDINGS. **THE FIFTH IS THE RESPONSE TO THE **SOURCE-LEVEL TECHNICAL
REVIEW** OF 2026-12-12, WHICH RETURNED THE PACKAGE FOR REVISION WITH **THREE
CRITICAL FINDINGS ABOUT THE PIN** — **THE FABRICATED VERDICT BYPASS, THE
VERIFICATION RUNNING AFTER THE EXPERIMENT, AND A SCHEMA THAT PERMITTED A NULL
PIN** — **AND TWO MAJOR IMPLEMENTATION REQUIREMENTS, **I1's EXECUTION-PATH PIN
WIRING** AND **I2's LEDGER ANCHORING AT CREATION. **THE FIFTH ALSO MAKES D3's
AND D5's ACCEPTANCE CRITERIA **OPERATIONAL** AND CORRECTS D1's WORDING ABOUT
WHAT THE AUDIT DOES AND DOES NOT ESTABLISH.

**THE 336-UNIT MATRIX, THE DETERMINISM AUDIT AND ITS GATE, F1–F7, THE
STATISTICAL PLAN AND THE ACCEPTANCE CRITERIA FOR F1–F4 AND F7 HAVE NOT BEEN
REDESIGNED. **NO AUTHORIZATION EXISTS, SO NONE IS INVALIDATED; BUT THE RULE
STANDS, AND THE REVIEWER MUST REVIEW THE DIGEST THE CHECK AND THE MANIFEST
AGREE ON.**

**THE TWO PRESERVED IDENTITIES — `next1-prereg-18d787ff` AND
`next1-prereg-submitted` — ARE **UNCHANGED**, AND **THIS PACKAGE IS A **THIRD**
IDENTITY, WHICH REQUIRES A **FRESH** REVIEW: **THE REVIEW THAT PRODUCED THESE
FINDINGS **CANNOT** BE THE REVIEW OF THE REVISED PACKAGE.**

---

## 0. How to reproduce every number in this packet

**ONE COMMAND REGENERATES THE WHOLE EVIDENCE SET FROM THE REPOSITORY ALONE:**

```
env -u PYTHONPATH -u PYTHONNOUSERSITE \
    "C:/Users/user/AppData/Local/hermes/hermes-agent/venv/Scripts/python.exe" \
    "C:/Users/user/SIR program/scripts/sir_next1_reviewer_handover_check.py"
```

**It recomputes — it does not assert — the protocol digest, the unit
arithmetic, the pin block, the integrity-test inventory, **the 120/120 restart
measurement from the historical artefacts**, the frozen package's 48 bound-file
digests and the ledger length. It exits non-zero if any claim fails to
reproduce.**

| Artefact | Path |
|---|---|
| The authoritative protocol | `docs/SIR_NEXT1_EXPERIMENTAL_PREREGISTRATION.md` |
| The package manifest (**under `ungranted/` — it authorises nothing**) | `authorization/ungranted/sir_next1_preregistration_manifest.json` |
| The verifier | `scripts/sir_next1_verify_preregistration_package.py` |
| The manifest builder | `scripts/sir_next1_build_preregistration_package.py` |
| The review checklist | `docs/SIR_NEXT1_INDEPENDENT_REVIEW_CHECKLIST.md` |
| The builder's self-review (**a claim, not evidence**) | `docs/SIR_NEXT1_INDEPENDENT_REVIEW_REPORT.md` |
| **The review submission** (the exact identity, the four corrections, the D9 record, the preservation tag) | `docs/SIR_NEXT1_REVIEW_SUBMISSION_2026-12-12.md` |
| **The D9 source record** (the E2 tolerance's source, basis, anchors and scoping) | `docs/SIR_NEXT1_D9_TOLERANCE_SOURCE_RECORD.md` |
| The cost model | `results/sir_next1_design/NEXT1_COST_ESTIMATE.json` |
| The power analysis | `results/sir_next1_design/NEXT1_POWER_ANALYSIS.json` |
| The schemas | `docs/sir_next1/NEXT1_EXECUTION_IDENTITY.schema.json`, `docs/sir_next1/NEXT1_UNIT_ENVELOPE.schema.json` |

---

## 1. The exact protocol digest

| | |
|---|---|
| **Digest** | **the value printed by the handover check** — see below |
| **File** | `docs/SIR_NEXT1_EXPERIMENTAL_PREREGISTRATION.md` |
| **Inputs commit** | **the value printed by the handover check** |
| **Bound inputs** | **the value printed by the handover check** |
| **Branch / tree** | `master`, clean at the handover |

**THE PACKET DOES NOT QUOTE THE MANIFEST's OWN DIGEST, BECAUSE IT IS ITSELF A BOUND
INPUT: A DOCUMENT THAT IS BOUND CANNOT CONTAIN THE DIGEST OF THE MANIFEST THAT
BINDS IT, OR THE TWO WOULD CHASE EACH OTHER. **THE HANDOVER CHECK PRINTS THE
CURRENT VALUES, AND THE REVIEWER SHOULD READ THEM FROM THERE.**

**THE DIGEST HAS ADVANCED WITH EVERY AMENDMENT IN THE DESIGN PHASE, AND THE
TWO **PRESERVED** IDENTITIES ARE THE FIXED POINTS: **THE FIRST IS THE TAG
`next1-prereg-18d787ff`, AND THE SECOND IS THE TAG `next1-prereg-submitted`**
— **BOTH IMMUTABLE, BOTH QUOTABLE, AND NEITHER MOVED. **NO AUTHORIZATION
EXISTS, SO NONE IS INVALIDATED — BUT THE RULE IS BINDING: **AN AUTHORIZATION
MUST NAME THE DIGEST EXACTLY, AND A CHANGED DIGEST REQUIRES A FRESH ONE. **THE
REVIEW IS CONDUCTED AGAINST **THE DIGEST THE HANDOVER CHECK AND THE MANIFEST
AGREE ON**, AND THE PACKAGE IS FROZEN FOR THE DURATION OF THE REVIEW.**

---

## 2. The 336-unit design and the determinism audit

**THE DESIGN: 96 CORE + 192 ARMS + 24 FLOOR + 24 AUDIT = 336 UNITS**, 24 seeds,
one run each, **thirteen cell-conditions**.

| Block | Cell-conditions | Units |
|---|---|---|
| Core | 4 cells × intact | 96 |
| Arms | 8 C3 arms | 192 |
| Dissociation floor | C1 × identity dissociation | 24 |
| **Reproducibility audit** | re-runs, stratified | 24 |
| **Total** | **13** cell-conditions | **336** |

**THE COUNT IS **THIRTEEN**, NOT TEN: 4 INTACT CELLS + 8 C3 ARMS + 1 C1 FLOOR.
THE PACKAGE PREVIOUSLY SAID "TEN" IN SEVERAL PLACES WHILE THE MATRIX USED
THIRTEEN, AND THE COLD REVIEW CAUGHT IT.**

**THE AUDIT's ALLOCATION, WHICH ADDS UP: ONE RE-RUN PER CELL-CONDITION (13) +
TWO EXTRA FOR EACH OF THE FOUR ATTRIBUTION-CRITICAL ARMS (8) + TWO EXTRA FOR THE
C3 INTACT CELL (2) + ONE EXTRA FOR THE C1 FLOOR (1) = 24.**

**THE AUDIT: 24 RE-RUNS — **ONE PER CELL-CONDITION (13), PLUS TWO EXTRA FOR
EACH OF THE FOUR ATTRIBUTION-CRITICAL ARMS (8: `full_content_shuffle`,
`scale_matched_noise`, `identity_dissociation`, `outcome_blind_drive`), PLUS TWO
EXTRA FOR THE C3 INTACT CELL (2), PLUS ONE EXTRA FOR THE C1 FLOOR (1) = 24.** **EACH AUDITED UNIT MUST
REPRODUCE ITS ORIGINAL'S ENDPOINTS AND RECEIPTS BIT-FOR-BIT.**

**THE AUDIT IS AN INTEGRITY GATE, NOT A STATISTICAL TERM** (protocol §7.2b,
criterion **A8**, incident rule 5):

1. A mismatch is an **incident**, and is **never absorbed into statistical
   variation** — not averaged, not a seed-level anomaly, never silently
   dropped.
2. A mismatch **suspends the affected execution**: the cell-condition's units
   are quarantined and the contrast they would support is **blocked, not
   degraded**.
3. **The determinism assumption is conditional on the audit passing.** If the
   audit fails, the removed restart dimension is **restored** for the affected
   conditions — **which is a scope change and therefore requires a fresh
   authorization.**
4. The allocation is fixed in advance and its outcome recorded in the package.
5. Nondeterminism found by the audit is a finding **about the harness**: a
   non-deterministic harness makes every preregistered per-seed contrast
   ill-defined.

**THE EVIDENCE FOR REMOVING THE RESTART DIMENSION, RECOMPUTED BY THE HANDOVER
CHECK: ALL 120 (CELL, CONTROL, SEED) GROUPS IN THE 240 HISTORICAL ARTEFACTS
HAVE BOTH RESTARTS, AND ALL 120 ARE BIT-IDENTICAL ON EVERY ENDPOINT
(`adaptation`, `learning`, `retention`) AND ON THE RECEIPTS.** A second run of
the same seed therefore added no information to any preregistered contrast
while doubling the cost.

---

## 3. The complete D8 implementation and its tests

**THE PIN:**

| | ICARUS | ALS |
|---|---|---|
| Commit | `d403a39d430c2b3eede459d2b0c2596ef72b5e30` | `1f2a403590bdd19ead1f4ac42494b92a18c73c7c` |
| Worktree | `C:\Users\user\.sir_next1_pins\icarus-d403a39d` | `C:\Users\user\.sir_next1_pins\als-1f2a4035` |
| Bound files | 4, by **blob** digest | 6, by **blob** digest |
| Modules that must resolve inside it | `fly`, `fly.api`, `fly.plasticity`, `fly.training`, `fly.dynamics.lif` | `artificial_system` |

**THE FIVE PROPERTIES AND WHERE EACH IS ENFORCED:**

| # | Property | Enforcement |
|---|---|---|
| 1 | The manifest identifies the exact pinned commit | `the_pinned_substrate` in the manifest; the verifier re-derives every blob digest |
| 2 | The execution resolves imports from that worktree | `run_with_pinned_substrate` purges cached substrate modules, puts the pinned roots first on `sys.path`, and **yields the loader kwargs that bind the frozen loaders to the pinned root** |
| 3 | No live path can silently override it | the guard **purges `sys.modules`** (a cached module is invisible to `sys.path`) and then checks **the path each loaded module came from** and **its digest** |
| 4 | The loaded implementation is recorded | `pin_record` reports the resolved module paths and digests, inside the identity record, hence inside the artefact's own digest |
| 5 | A mismatch hard-fails | `SubstratePinningError` → `IdentityEstablishmentError` → **the unit is not produced** |

**THE FROZEN LOADERS ARE NOT EDITED.** `src/integration/icarus_real.py` and
`src/integration/als_real.py` are **bound files of the closed SiR-ICE package**;
both loaders are **already parameterisable** (`load_real_icarus(repo=…)`, the
ALS loader's `repo=`), so the pin is passed **at the call site**. A test fails
if anyone edits a frozen loader to carry the pin.

**THE INTEGRITY TESTS** (all passing; none executes an experiment). **THE COUNT
IS **NOT WRITTEN HERE**: THE SECOND COLD REVIEW FOUND THIS TABLE CLAIMED 51
TESTS AGAINST A REAL 52, **SO THE NUMBER IS NOW READ FROM THE HANDOVER CHECK,
WHICH COUNTS THE TESTS, RATHER THAN TYPED IN A DOCUMENT THAT CAN GO STALE.**

| File | Tests | What they attack |
|---|---|---|
| `tests/test_sir_next1_execution_identity.py` | **the count the check prints** | every F7 rule by mutation: no dispatch, omitted evidence, a raising probe, a probe from another build, a malformed commit, a missing receipt binding, a tampered backend id, a tampered dispatch count, a swapped probe digest, a record bound to another artefact's receipts, a record from another configuration, and the digest's coverage of every field |
| `tests/test_sir_next1_substrate_pinning.py` | **the count the check prints** | the CRLF/LF equivalence, a missing file at the pinned commit, a worktree at the wrong commit, a manifest without a pin, **the purge of a cached live module**, a module loaded from outside the pinned root, a file edited in place, the recording of what was loaded, a tampered pin record, a never-imported module, **the frozen loaders not carrying the pin**, and the identity's fail-closed behaviour on a pin mismatch |
| `tests/test_sir_next1_substrate_compatibility.py` | **the count the check prints** | the declaration reader (which must **not** count a comment or a function-local assignment as a declaration), the two-tier screen, and the collector's derivation of the requirement set **from the code** |

---

## 4. All three pinned-suite measurements and the per-test classification

| Measurement | Live tree | Pinned worktree |
|---|---|---|
| Collection errors | **8** | **0** |
| Test failures | **20** | **11 stable** (+ up to 2 unstable members; 13 observed in two of three runs) |

**THE THREE PINNED RUNS:**

| | Run A | Run B | Run C |
|---|---|---|---|
| `test_sir_ice_successor_package::test_the_working_tree_is_clean` | FAILED (the tree held in-flight edits) | absent | absent |
| `test_reconnaissance::test_external_repositories_are_untouched` | FAILED | FAILED | PASSED (and passes in isolation) |
| `test_slic_s4::test_g4_cross_process_promotion_digest_is_stable` | absent | FAILED | absent |
| **count** | 13 | 13 | **11** |
| **stable membership** | 11 | 11 | 11 |

**THE PER-TEST CLASSIFICATION:**

| Category | Count | Tests |
|---|---|---|
| **1 · Pre-existing** | **7** | `test_m1_stage3_v3_preflight::test_preflight_v3_passes_on_frozen_package`; `::test_run_matrix_v3_dispatch_fail_closed`; `test_m1_v6_analysis::test_the_analysis_consumes_the_REAL_executor_records`; `test_m1_v6_execution_readiness::test_the_executor_writes_nothing_into_the_protocol_execution_dir`; `test_slic_r5_b1::test_b18…`; `::test_b19…`; `::test_b21…` — **the baseline is the clean-tree run recorded in the session's own history, not an estimate** |
| **2 · Newly collectible** | **1** | `test_m1_repeatability::test_the_group_candidates_match_the_frozen_G2_spec` — could not be collected at all before; it now fails on a **spec file the Icarus repository has moved**, so it is a live-tree dependency, not a new scientific defect |
| **3 · Intentionally inspect the live tree** | **4** | `test_reconnaissance::test_external_repositories_are_untouched`; `test_sir_ice_execution_gate::test_the_gate_status_generator_converges_to_pass_once_the_owner_grants`; `test_sir_ice_successor_package::test_every_bound_digest_verifies_against_the_live_file`; `::test_the_gate_status_agrees_with_the_live_gate` |
| **4 · Cross-process / nondeterministic** | **1** | `test_slic_s4::test_g4_cross_process_promotion_digest_is_stable` |

**A FAILURE MODE WAS RESTORED, NOT RELABELLED.** `scripts/v6_executor.py` also
reached into the live repository, so the two M1 v6 tests were failing with an
`ImportError` for `WINDOW_HOPS_LEG1` **instead of their own assertion**. That
file is unbound by any frozen package, so it was parameterised the same way,
and both now fail with `assert not True` — their original pre-existing mode.

---

## 5. The cross-process instability evidence

**`test_slic_s4::test_g4_cross_process_promotion_digest_is_stable` asserts that
a promotion digest is stable across processes, and it is not always stable:**

- **It failed in pinned run B and in an isolated re-run, and did not fail in
  pinned runs A or C.**
- **The session's own history records the same instability with the live tree:
  one failure in four runs, and 6/6 passes in isolation.**
- The failure is a **digest mismatch between two values computed in different
  processes** (`promotion_d…` vs `promotion_d…`), not an assertion about the
  substrate's behaviour.

**THE REVIEWER SHOULD TREAT THIS AS AN OPEN QUESTION, NOT A CLOSED ONE: A
GENUINE CROSS-PROCESS FLAKE IN BOTH CONTEXTS IS PROVEN, AND **A SUBSTRATE
INTERACTION CANNOT BE EXCLUDED** FROM ONE OBSERVATION.**

**A SECOND MEMBER IS UNSTABLE FOR A DIFFERENT REASON:**
`test_reconnaissance::test_external_repositories_are_untouched` asserts that
the ALS and Icarus repositories have zero modified or untracked files **at that
instant**. It failed in runs A and B and passed in run C and in isolation. **The
ICARUS-ARC programme was actively working in the Icarus repository throughout —
its HEAD advanced from `01ec2c4` to `62dffad` while this review was being
written — so the most likely cause is that the test caught the external
repository mid-operation. That is not a defect in the SiR repository, but the
cause was not isolated conclusively.**

---

## 6. The distinction between pinned-substrate integrity and live-repository cleanliness

**THESE ARE SEPARATE CHECKS, AND CONFLATING THEM IS THE ERROR THE AUDIT FOUND.**

| | **Pinned-substrate integrity** | **Live-repository cleanliness** |
|---|---|---|
| What it is | the digest of the **blob at the pinned commit**, compared against the loaded file **after its line endings are normalised** — therefore platform-independent | `git status` in `C:\Users\user\fly-cognition` at one instant |
| What it proves | **which implementation was bound**, and that the loaded file is that implementation | that a working directory is not currently mid-edit |
| What it does **not** prove | nothing about whether the live repository is clean | **nothing about which implementation any unit ran** |
| The state today | **satisfied** — the pin is reconstructible and the loader kwargs bind the frozen loaders to it | **not satisfied** — the live Icarus tree has advanced past the pinned commit and three bound files no longer match |

**AND THE SECOND SEPARATION, WHICH THE OWNER HAS STATED EXPLICITLY: **GIT-LEVEL
CLEANLINESS AND DIGEST-LEVEL INTEGRITY ARE SEPARATE CHECKS, AND THE BUILD
PROVED IT.** `git status` can be clean while a **CRLF/LF difference** breaks a
digest binding: an edit to `src/integration/als_real.py` — a bound file of the
closed package — silently rewrote its line endings, the 48-file binding broke,
**and `git checkout` could not repair it, because git normalises line endings
when it compares.** The exact bound bytes were reconstructed and the digest
verified. **The closed package's binding for that file is over CRLF bytes while
the repository's attribute says `eol=lf`, so it is checkout-dependent — the
same class of defect as the mixed external binding form, and the reason the
verifier compares blobs.**

**THE FROZEN STATE IS INTACT AND THE HANDOVER CHECK PROVES IT: 38/38 SIR-SIDE
BOUND FILES MATCH THEIR FROZEN DIGESTS, THE CLOSED PACKAGE'S DIGEST IS
`c3aef3b87c6566fc76a397caf7ffe64d8ff2827ad4b50d58abcf40252c664e20`, AND THE
LEDGER STILL VERIFIES AT 127 ENTRIES.**

---

## What the reviewer is asked to assess

1. **The scientific question**, and whether the design actually answers it.
2. **The acceptance criteria** (protocol §10.2, **A1–A8**) — are they the right
   criteria, and can each be evaluated from recorded evidence?
3. **The effect-size assumptions** (the power analysis and §7.1) — are the
   models M1/M2/M3 defensible, and is n = 24 justified?
4. **The attribution design** (§5.1–5.2) — are the controls adequate, and does
   any arm fail to isolate an alternative explanation?
5. **The execution architecture** (§6, §14, the F7 and D8 instrumentation) — can
   the integrity guarantees actually be defeated, and does a failure fail
   closed?
6. **The statistical analysis and multiplicity correction** (§9) — is the frozen
   plan internally consistent with the design, the determinism audit and A8?
7. **The technical review's three critical pin findings** (§H of the review
   report) — **is the fabricated-verdict bypass actually closed, is the
   verification genuinely **in front of** the dispatch, and does the schema
   genuinely reject a missing or null pin?** **THE REVIEWER SHOULD CONFIRM THE
   CLOSURE FROM THE CODE AND THE REGRESSION TESTS, NOT FROM THE BUILDER's
   RESPONSE MATRIX.**
8. **The two major implementation requirements** — **does the runner really read
   the pins from the manifest, purge the cached modules, pass the pinned roots
   to both frozen loaders, verify before dispatch and fail closed; and is the
   ledger anchor really written **before** the artefact is finalised, so that a
   coordinated rewrite is detected externally?**
9. **D3's and D5's operational criteria** — **are they exact, deterministic,
   pre-execution and fail-closed, and has any numerical threshold been invented?**
10. **Whether the package is suitable for eventual execution once the remaining
    implementation requirements are completed** — **and, SEPARATELY, whether it
    is suitable NOW, WHICH IT IS NOT.**

**AND SPECIFICALLY, RATHER THAN ASSUMED:** does the 336-unit count agree across
the protocol, the cost model and the manifest; does the manifest's digest equal
the protocol's; does the 120/120 restart claim hold; is the pin enforced or only
asserted; are E1 (exact/bitwise, Icarus) and E2 (behavioural + parameter hash,
ALS) kept distinct; does anything anywhere claim SiR is cognitively capable,
general, or Level 2, or that the 240 historical units' backend is known — those
claims are forbidden; can the F7 record be forged by editing an artefact after
the fact; and does the audit fail closed **in the written protocol**, not only in
prose elsewhere.

---

## The owner's decisions, as they stand

| | |
|---|---|
| **D1** | **SETTLED — 336 units**, with the audit-gate condition of §7.2b binding |
| **D9** | **THE E2 BEHAVIOURAL TOLERANCE.** **THE SOURCE IS LOCATED AND THE BASIS IS ESTABLISHED — `docs/sir_acceleration_tool/SIR_ACCELERATION_TOOL_REQUIREMENTS.md` §5, `### E2 — BEHAVIOURAL: the ALS's optimiser`, LINES 472–481, PLUS **R2** — AND THE FULL RECORD IS `docs/SIR_NEXT1_D9_TOLERANCE_SOURCE_RECORD.md`: **THREE NAMED ENDPOINTS (PROBE ACCURACY, THE CHANNEL's DELIVERED RATE, THE BEHAVIOURAL ADAPTATION), THE PARAMETER HASH RECORDED PER PATH, THE THREE-CLASS MISMATCH CLASSIFICATION, THE PAIRED FORM, AND THE RULE THAT THE TOLERANCE IS DECLARED BEFORE THE COMPARISON.** **THE NUMBER IS NOT IN THE SOURCE AND CANNOT BE DERIVED FROM THE PROGRAMME's ARTEFACTS: THERE IS NO GPU ALS PATH, SO THERE IS NO MEASURED DIVERGENCE DISTRIBUTION.** **THE TWO OPERATIVE ALS TOLERANCES THAT EXIST (`atol=1e-6`, `atol=1e-5`) ARE CANDIDATE ANCHORS, NOT A SELECTION.** **THE AGENT HAS NOT SELECTED A VALUE.** **AND NO NEXT-1 UNIT EXERCISES E2 ON THE CURRENT DESIGN — E1 IS THE CONTRACT ON THE CRITICAL PATH** | **OPEN — the owner's or the independent reviewer's declaration** |
| **D8** | **SUPPORTED BUT NOT APPROVED** — the approach and the call-site implementation are supported; **a mechanically implemented D8 is not an independently approved D8**, **AND THE TECHNICAL REVIEW's THREE CRITICAL FINDINGS ARE NOW CLOSED AND I1 IS WIRED — **BUT THE DECISION IS **NOT** MARKED COMPLETE HERE: **IT IS NOT COMPLETE UNTIL THE INDEPENDENT REVIEW ACCEPTS IT** so it remains open pending this review |
| **D2–D7** | **OPEN** — the control-compliance CI bound (D2, reviewer's), the identity-dissociation mapping policy (D3, **whose acceptance criterion is now operational and whose construction remains the reviewer's choice**), the published permutation seed (D4), the outcome-blind drive derivation (D5), the combined-tree equivalence re-proof's scheduling (D6), the register entry (D7) |
| **NEXT-1 execution** | **UNAUTHORIZED.** No grant exists; the manifest lives under `authorization/ungranted/`; nothing in this handover authorizes a single unit to run |

**THE REVIEW IS NOT AN AUTHORIZATION. THE REVIEW'S VERDICT IS A VERDICT.**
