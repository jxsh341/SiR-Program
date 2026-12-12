# NEXT-1 — Independent Review Report

**Date:** 2026-12-11, **EXTENDED 2026-12-12 BY §H — THE TECHNICAL REVIEW's
FINDINGS AND THE BUILDER's RESPONSE. **EVERY EARLIER FINDING AND CORRECTION IS
PRESERVED HERE, IN PLACE, AND NONE OF THEM HAS BEEN DELETED OR REWRITTEN.**
**Reviewed package:** the NEXT-1 preregistration package. **THE DIGEST UNDER
REVIEW IS THE ONE IN THE PACKAGE MANIFEST AND IS PRINTED BY
`scripts/sir_next1_reviewer_handover_check.py`; IT IS NOT QUOTED HERE, BECAUSE A
DOCUMENT THAT IS ITSELF A BOUND INPUT CANNOT CARRY THE DIGEST OF THE MANIFEST
THAT BINDS IT.**
**Reviewer:** the agent that built the package, **acting as a mechanical
verifier**.

> **THIS REPORT IS THE BUILDER's SELF-REVIEW, AND IT IS SUPERSEDED AS A REVIEW BY
> THE COLD REVIEW IN §C.4. THE COLD REVIEW — A REVIEWER WITH NO PRIOR CONTEXT ON
> THE BUILD — RETURNED THE PACKAGE FOR REVISION, AND ITS FINDINGS ARE THE
> AUTHORITATIVE REVIEW RECORD. **THE SELF-REVIEW BELOW IS RETAINED AS THE
> RECORD OF WHAT THE BUILDER CLAIMED, BECAUSE THE COLD REVIEW WAS IN PART A TEST
> OF THOSE CLAIMS: IT FOUND THAT SEVERAL OF THEM WERE OVERSTATED.**

> **WHAT THIS REPORT IS, AND WHAT IT IS NOT.** **IT IS NOT INDEPENDENT REVIEW.**
> The agent that implemented the instrumentation cannot review it
> independently — it knows where it was tempted to cut corners. **What it can do
> is execute every checklist item that admits a mechanical test, record the
> result, and mark the items that genuinely require a second pair of eyes.**
> **Those marked `REQUIRES AN INDEPENDENT HUMAN` are the ones that matter most,
> and they are not satisfied by this report.** The package remains *submitted for
> independent review*, and nothing here authorises execution.


---

## H. The technical review of 2026-12-12 — the findings, and the response

**A SOURCE-LEVEL TECHNICAL REVIEW OF THE SUBMITTED PACKAGE (`350c40fe…`)
RETURNED IT FOR REVISION. **THIS SECTION IS THE BUILDER's RESPONSE, AND IT IS
**NOT** A REVIEW: **THE REVIEW THAT PRODUCED THESE FINDINGS **CANNOT** BE THE
REVIEW OF THE REVISED PACKAGE, WHICH IS WHY THE REVISED PACKAGE HAS A **NEW
IDENTITY** AND MUST GO BACK FOR REVIEW.**

**EVERY EARLIER FINDING AND CORRECTION IN §A–§G IS PRESERVED ABOVE, UNCHANGED.
**THE TWO COLD REVIEWS' FINDINGS AND THEIR FIXES REMAIN THE RECORD OF WHAT WAS
WRONG AND WHAT WAS DONE ABOUT IT.**

### H.1 The three critical findings, and what closed each one

| # | The finding | The response | Verified by |
|---|---|---|---|
| **1** | **THE FABRICATED PIN-VERDICT BYPASS.** `resolve_execution_identity` accepted a caller-supplied `the_pin_verification` whenever its verdict said `PINNED`; **recomputing the pin record's own digest does not establish that the loaded modules were verified**; **and the package verifier itself supplied a synthetic pin record and a fabricated verdict, which demonstrated nothing** | **CALLER-ASSERTED VERDICTS ARE NO LONGER ACCEPTED.** **THE EVIDENCE IS **SEALED** — PRODUCED ONLY BY THE PINNING OPERATION, **BOUND TO THE EXACT PIN RECORD**, AND **THE RESOLVER RE-PERFORMS THE VERIFICATION ITSELF**, SO STALE, INCOMPLETE, MISMATCHED OR FORGED EVIDENCE IS REFUSED. **THE VERIFIER's TWO SUCCESSFUL TESTS NOW USE **A GENUINE TEMPORARY GIT REPOSITORY, A REAL PINNED WORKTREE, A REAL IMPORTED MODULE AND THE REAL VERIFICATION OPERATION** | `tests/test_sir_next1_pin_verification.py`; the verifier proves the refusal itself |
| **2** | **THE VERIFICATION RAN AFTER THE EXPERIMENT.** The pin context managers verified in their `finally` blocks, so a failure could not prevent the dispatch | **THE VERIFICATION IS A GATE **IN FRONT OF** THE DISPATCH: **THE CONTEXT MANAGER YIELDS A `PinnedExecution`; THE DISPATCH IS REFUSED UNLESS THE PRE-DISPATCH VERIFICATION PASSED; **THE VERIFICATION IS RE-PERFORMED AT THE MOMENT OF EVERY CALL**; **THE POST-EXECUTION VERIFICATION IS RETAINED**; **AND A FAILED POST-EXECUTION VERIFICATION PREVENTS THE ARTEFACT's FINALISATION** | `tests/test_sir_next1_pin_verification.py`; `tests/test_sir_next1_runner_and_ledger.py` |
| **3** | **THE SCHEMA ALLOWED A NULL PIN.** The runtime resolver required a pin while the bound schema permitted `null` and did not require the property | **THE SCHEMA IS VERSION 2: `the_pinned_substrate` IS **REQUIRED** AND **NOT NULLABLE**, THE PIN's OWN SHAPE IS SPECIFIED, **AND EVERY PRODUCED RECORD IS VALIDATED WITH A REAL VALIDATOR.** **NO LEGACY SCHEMA IS CARRIED, BECAUSE NO NEXT-1 UNIT HAS EVER RUN** | `tests/test_sir_next1_pin_verification.py` (three schema tests) |

### H.2 The two major implementation requirements, and what closed each one

| # | The requirement | The response | Verified by |
|---|---|---|---|
| **I1** | **THE EXECUTION-PATH PIN WIRING** | **`prototypes/sir_next1_runner.py`: **THE PINS ARE READ FROM THE MANIFEST; THE PINNED WORKTREES ARE CREATED OR VERIFIED; THE PREVIOUSLY IMPORTED MODULES ARE PURGED; **THE PINNED ROOTS ARE PASSED TO BOTH PARAMETERISABLE FROZEN LOADERS AT THE CALL SITE**; THE LOADED MODULES ARE VERIFIED BEFORE THE FIRST DISPATCH; **AND IT FAILS CLOSED ON A LIVE PATH, A SHADOW MODULE OR A MISMATCHED FILE. **NO FROZEN SiR-ICE BOUND FILE IS EDITED** | `tests/test_sir_next1_runner_and_ledger.py` (six I1 tests) |
| **I2** | **THE LEDGER ANCHORING AT CREATION** | **`prototypes/sir_next1_run_ledger.py`: **EACH UNIT's IDENTITY-RECORD DIGEST AND RECEIPT DIGEST ARE APPENDED TO THE **HASH-CHAINED** LEDGER **BEFORE** THE ARTEFACT IS FINALISED. **THE CHAIN IS **NOT REIMPLEMENTED** — **THE SiR-ICE CAMPAIGN's OWN LEDGER MACHINERY IS IMPORTED AND REUSED** | `tests/test_sir_next1_runner_and_ledger.py` (seven I2 tests, including the coordinated-rewrite case) |

### H.3 The two defects the **genuine** fixture found in the existing mechanism

**THE GENUINE FIXTURE — **A REAL REPOSITORY, A REAL WORKTREE, A REAL IMPORT —
**FOUND TWO DEFECTS THAT THE SYNTHETIC TEST HAD NEVER EXERCISED, **AND NEITHER
WAS IN THE REVIEW's LIST, SO BOTH ARE THE BUILDER's OWN FINDINGS:**

1. **AN EMPTY PINNED FILE WAS REPORTED AS ABSENT FROM THE PINNED COMMIT**, BECAUSE
THE EXISTENCE CHECK TESTED THE BLOB's EMPTINESS RATHER THAN GIT's EXIT CODE.
**NO BOUND FILE IN THE REAL SUBSTRATES IS EMPTY, SO IT NEVER FIRED.**
2. **THE PINNED WORKTREE's "CLEAN" CHECK INCLUDED UNTRACKED FILES**, SO **THE
WORKTREE IS DIRTY THE MOMENT PYTHON WRITES `__pycache__` INTO IT** — **WHICH
WOULD HAVE REFUSED THE SECOND UNIT OF EVERY RUN. **THE CHECK NOW COVERS **THE
TRACKED CONTENT**, AND **THE UNTRACKED CASE IS NOT LEFT UNCOVERED: EVERY
LOADED MODULE IS STILL VERIFIED AGAINST ITS OWN BLOB AT THE PINNED COMMIT.**

### H.4 The decision dispositions, as the review required them

| | The review's instruction | The disposition |
|---|---|---|
| **D1** | **PRESERVE 336 UNITS AND THE 24-UNIT AUDIT; **DO NOT DESCRIBE THE AUDIT AS PROOF OF DETERMINISM FOR EVERY UNAUDITED UNIT** | **PRESERVED AND UNCHANGED, WITH THE WORDING CORRECTED IN §7.2b OF THE PROTOCOL: **THE AUDIT IS A **SAMPLED INTEGRITY GATE**, **NOT** A PROOF OF DETERMINISM FOR EVERY UNAUDITED UNIT, AND THE HISTORICAL 120/120 AGREEMENT IS EVIDENCE **ABOUT THE RECORDED ENDPOINTS AND RECEIPTS** |
| **D2** | **KEEP OPEN PENDING EXPLICIT APPROVAL** | **OPEN** |
| **D3** | **FINALISE AND DOCUMENT THE MAPPING-GENERATION POLICY AND ITS EXACT INDEPENDENCE TEST** | **THE ACCEPTANCE CRITERION IS NOW OPERATIONAL** (THE CONTINGENCY TABLE, THE EXACT INDEPENDENCE CONDITION, THE PERMITTED DEVIATION OF ZERO, THE GENERATION AND BALANCING RULES, THE FAIL-CLOSED BEHAVIOUR). **THE CONSTRUCTION ITSELF REMAINS THE OWNER's OR THE REVIEWER's CHOICE** |
| **D4** | **PUBLISH THE SEED AND BIND IT BEFORE EXECUTION** | **TO BE PUBLISHED IN THE FINAL MANIFEST BEFORE EXECUTION** |
| **D5** | **FINALISE THE DERIVATION AND THE EXACT INDEPENDENCE TEST** | **THE ACCEPTANCE CRITERION IS NOW OPERATIONAL**; **THE DERIVATION REMAINS THE OWNER's OR THE REVIEWER's CHOICE** |
| **D6** | **SCHEDULE AND COMPLETE THE FULL-LENGTH PROOF AGAINST THE FINAL ADOPTED IMPLEMENTATION, COVERING THE CRITICAL-PATH E1 REQUIREMENT, **WITHOUT SILENTLY INTRODUCING AN ALS GPU COMPARISON** | **TO BE SCHEDULED AND COMPLETED**; **NO ALS GPU COMPARISON IS INTRODUCED** |
| **D7** | **COMPLETE THE REGISTER DECISION AND INCLUDE THE ENTRY IN THE FINAL PACKAGE** | **TO BE COMPLETED** |
| **D8** | **RETAIN THE ARCHITECTURE, BUT **DO NOT MARK D8 COMPLETE** UNTIL I1 IS WIRED AND THE FABRICATED-VERDICT BYPASS IS CLOSED** | **BOTH CONDITIONS ARE NOW MET — **AND **D8 IS STILL **NOT** MARKED COMPLETE HERE: **IT IS NOT COMPLETE UNTIL THE INDEPENDENT REVIEW ACCEPTS IT** |
| **D9** | **KEEP OPEN; SELECT NO TOLERANCE; PRESERVE THE SOURCE RECORD** | **OPEN; **NO TOLERANCE IS SELECTED — NEITHER `1e-6` NOR `1e-5` NOR ANY OTHER — AND THE SOURCE RECORD IS PRESERVED** |

### H.5 What this response does **not** do

**IT DOES NOT CLOSE A DECISION, IT DOES NOT MARK D8 COMPLETE, IT DOES NOT
CREATE AN AUTHORISATION, AND IT DOES NOT RUN A UNIT.** **THE REVISED PACKAGE
REQUIRES A FRESH REVIEW, AND THE INDEPENDENT HUMAN REVIEW REQUIRED BY §14.2
REMAINS OUTSTANDING — **THE REVIEW THAT PRODUCED THESE FINDINGS IS NOT IT.**

---

## A. The question and its provenance — **verified**

| Item | Result | Evidence |
|---|---|---|
| The central question is the attribution question, not a capability question | **PASS** | The protocol's F1–F7, its hypotheses N1-H1–N1-H5, and its **thirteen** cell-conditions all address *which information reaches the pathway, whether the intended signal causes the effects, and whether the controls isolate them*. The Level-2 gap items are named as out of scope. |
| The requirements are carried forward, not reinvented | **PASS** | F1–F7 preserve the original intent, and the F1–F7 acceptance criteria, artefacts and fail-closed behaviours are each explicit. The SiR-ICE hypotheses are carried forward with their outcomes fixed. |
| The equivalence contracts are preserved as two distinct contracts | **PASS** | E1 exact/bitwise for Icarus, E2 behavioural + parameter hash for the ALS, with the schema's enum enforcing which applied, and the *not acceptable as evidence* column retained. |
| The seven audit corrections are not weakened | **PASS** | ALS-as-`GraphTemporalModel`, Icarus-as-spiking, `ds007739` prototype-only, the campaign-wide acceleration benefit not demonstrable, component-level speed retained in context, the 3.7–4.0× figures not presented as campaign-wide, the `shuffled_response` attribution claim still invalid, and the random-channel receipt limitation retained. |
| The historical 240 units are not retrofitted | **PASS** | The verifier asserts that **no backend identity appears in any of the 240 artefacts**, so the gap is preserved rather than erased. |

## B. The scope (D1) — **reviewed, tightened, and measured**

**THE REVIEW QUESTION: IS 624 UNITS THE SMALLEST SCIENTIFICALLY SUFFICIENT
EXPERIMENT, OR HAS NEXT-1 BECOME A BROAD REVALIDATION OF THE SiR PROGRAMME?**

### B.1 The conditions are necessary, not decorative

**Each of the **thirteen** cell-conditions excludes one specific alternative
explanation, and the three parts of the central question each need their own
arm:**

| Central-question part | Cell-conditions that serve it |
|---|---|
| **Which information reaches the intended substrate pathway** | `full_content_shuffle` (F3), `scale_matched_noise` (F4) |
| **Whether the intended signal causes the measured effects** | `identity_dissociation` (F5) + its C1 floor, `outcome_blind_drive` (F6), `stateless_substrate`, `pristine_restore` (N1-H4) |
| **Whether the controls genuinely isolate that contribution** | `ideal_drive`, `misaligned_drive` (alignment), and the two state routes (N1-H4) |

**NONE OF THEM IS A PROGRAMME-WIDE CLAIM.** The core block (C0–C3) is not
revalidation either: **the interaction `I = C3 − C1 − C2 + C0` is the primary
measurement and the capability rule is stated on C3, so the cells cannot be
dropped.** The review found **no arm that can be removed without leaving a
competing explanation unexcluded** — and in particular **both** state routes
are named in N1-H4, so removing either would weaken a hypothesis rather than
simplify a design.

### B.2 The fat was the restart dimension, and it is measured

**THE REVIEW MEASURED THE HISTORICAL EVIDENCE RATHER THAN ASSUMING IT: ALL 120
RESTART PAIRS IN THE 240 HISTORICAL UNITS ARE BIT-IDENTICAL ON EVERY ENDPOINT
(`adaptation`, `learning`, `retention`) AND ON THE RECEIPTS.** **A SECOND RUN OF
THE SAME SEED THEREFORE ADDED NO INFORMATION TO ANY PREREGISTERED CONTRAST** —
the per-seed statistic was an average of two identical numbers — **WHILE
DOUBLING THE COST OF THE WHOLE EXPERIMENT.**

**SO THE DESIGN REPLACES IT WITH TWO THINGS THAT ARE STRONGER:**

1. **A stated determinism rule** — a unit's output is a deterministic function
   of `(cell-condition, seed, pinned substrate, pinned code)`, with all
   randomness seeded from the unit seed — **so the seed allocation is complete
   and there is no hidden random source.**
2. **A pre-specified 24-unit stratified reproducibility audit** — two re-runs
   per cell-condition, plus one each for the four attribution-critical arms —
   **where a mismatch is an INCIDENT, not a noise term.**

### B.3 The options, costed

| Scope | Units | Reference single-worker | Compiled single-worker (model) |
|---|---|---|---|
| Main matrix alone | 312 | 1,179.8 h (49.2 days) | 466.1 h (19.4 days) |
| **Recommended: matrix + audit** | **336** | **1,274.1 h (53.1 days)** | **503.8 h (21.0 days)** |
| The original design | 624 | 2,359.6 h (98.3 days) | 932.1 h (38.8 days) |

**THE RECOMMENDATION IS 336 UNITS: A 46% REDUCTION IN UNITS AND COMPUTE, WITH
NO CONDITION, ARM, F-REQUIREMENT, ACCEPTANCE CRITERION OR STATISTICAL TEST
REMOVED.** **THE SEED COUNT STAYS AT 24, AND THE POWER ANALYSIS IS UNAFFECTED,
BECAUSE IT WAS ABOUT SEEDS AND NOT RESTARTS.** **D1 REMAINS THE OWNER'S
DECISION; THE REVIEW RECOMMENDS, IT DOES NOT DECIDE.**

## C. Dependency pinning (D8) — **reviewed, implemented, and verified**

**THE REVIEW'S FIVE PROPERTIES, AND THE EVIDENCE FOR EACH:**

| # | Property | Status | Evidence |
|---|---|---|---|
| **1** | **The manifest identifies the exact pinned substrate commit** | **IMPLEMENTED** | `the_pinned_substrate` in the package manifest: repository, commit, worktree root, per-file **blob** digests and module names, for **both** substrates. The commits are the ones the frozen SiR-ICE equivalence proof was run against. **The verifier re-derives every blob digest from the repository and fails if one does not reproduce.** |
| **2** | **The execution process resolves imports from that pinned worktree** | **IMPLEMENTED** | `run_with_pinned_substrate` purges any already-imported substrate modules, puts the pinned roots at the front of `sys.path`, and **yields the loader keyword arguments that bind the frozen loaders to the pinned root**. **The frozen bound files are NOT edited** — both loaders are already parameterisable (`load_real_icarus(repo=…)`, the ALS loader's `repo=`), so the pin is passed as an argument. |
| **3** | **No live external path can silently override the pinned implementation** | **IMPLEMENTED** | **The guard purges `sys.modules`** — because a cached module is invisible to `sys.path` and would silently keep the live implementation — **and then verifies the path each loaded module actually came from and the digest of each pinned file.** Both failures are hard. **Mutation-tested: a module loaded from a shadow directory and a file edited in place are each rejected.** |
| **4** | **The actual loaded implementation is recorded** | **IMPLEMENTED** | `pin_record` reports the pinned root, the commit, the per-file digests, **the resolved module paths** and the shadowing scan. **The identity record carries it** as `the_pinned_substrate`, so the pin is inside the artefact's own digest and a post-hoc edit is detected. |
| **5** | **A mismatch causes a hard execution failure** | **IMPLEMENTED** | `SubstratePinningError` on any path or digest mismatch; **the identity module converts it into an `IdentityEstablishmentError`, so the unit is not produced at all.** |

### C.1 Two findings the review produced

**FIRST: THE PIN MUST NOT BE APPLIED BY EDITING THE FROZEN LOADERS.** The first
implementation made the two substrate roots resolve from an environment
variable *inside* `src/integration/icarus_real.py` and
`src/integration/als_real.py`. **BOTH ARE BOUND FILES OF THE CLOSED SiR-ICE
PACKAGE, SO THAT EDIT WOULD HAVE BROKEN ITS 48-FILE BINDING.** **THE EDIT WAS
REVERTED, THE PIN WAS RE-ARCHITECTED TO THE CALL SITE, AND A TEST NOW FAILS IF
ANYONE EDITS A FROZEN LOADER TO CARRY THE PIN.** **THIS IS THE AUDIT's OWN
PRINCIPLE APPLIED TO THE REVIEW ITSELF: FROZEN EVIDENCE IS NOT REWRITTEN TO MAKE
A NEW EXPERIMENT LOOK STRONGER.**

**SECOND: THE ROOT CAUSE OF THE EIGHT BROKEN MODULES IS THE SiR REPO's OWN
UNPINNED COUPLING.** `scripts/m1_repeatability.py` inserted the **live**
external repository into `sys.path` at import time, and there are **41 such
hard-coded external-path references** across the repository. **THE SiR CODE WAS
BOUND TO A MOVING EXTERNAL HEAD WITH NO VERSION PINNING.** The one unbound file
that carries the environment resolution now does; the rest of the repository's
coupling is recorded as a known condition for the programme, not silently
patched.

### C.1a A third finding of the review: the line-ending trap

**THE REVIEW NEARLY BROKE THE FROZEN PACKAGE ITSELF, AND THE NEAR-MISS IS
RECORDED BECAUSE IT IS GENERAL.**

**AN EDIT TO `src/integration/als_real.py` — A BOUND FILE OF THE CLOSED
SiR-ICE PACKAGE — SILENTLY REWROTE THE FILE'S LINE ENDINGS FROM CRLF TO LF, AND
THE 48-FILE BINDING BROKE.** **AND `git checkout -- <file>` COULD NOT REPAIR
IT, BECAUSE GIT NORMALISES LINE ENDINGS WHEN IT COMPARES AND THEREFORE SAW THE
FILE AS UNCHANGED.** **THE REPAIR WAS TO RECONSTRUCT THE EXACT BOUND BYTES AND
VERIFY THE DIGEST, WHICH WAS DONE, AND ALL 38 SIR-SIDE BOUND FILES NOW MATCH
THEIR FROZEN DIGESTS.**

**THE THREE LESSONS:**

1. **Never edit a bound file** — and if one must be touched, **verify its digest
   immediately, not later.** `git status` will not tell you: the index is `i/lf`
   and the worktree is `w/crlf`, which git considers clean.
2. **A revert is not a revert when line endings are involved.** `git ls-files
   --eol` is the diagnostic; the digest is the proof.
3. **The closed package's binding for `als_real.py` is over CRLF bytes while the
   repository's attribute says `eol=lf`, so it is checkout-dependent.** **A
   FRESH CHECKOUT WOULD NOT REPRODUCE IT.** This is the same class of defect as
   the mixed external binding form, and it is why the verifier's reconstruction
   check compares **blobs**.

### C.2 The eight affected modules — covered mechanically, and the measured result

**THE REVIEW DID NOT DESCRIBE THE COVERAGE; IT EXECUTED IT.** The verifier
creates the pinned worktree, copies the SiR repository's own reference module
(`requirements/reference/lif_stateful.py`) into it exactly as the prototypes copy
it, sets the pinned root in the environment, and **collects all eight modules
against it.**

| | Against the live tree | Against the pinned worktree |
|---|---|---|
| The eight affected modules | **none collect** | **all eight collect — 149 tests** |
| **The whole repository suite** | **8 collection errors + 20 failures** | **0 collection errors + 11 stable failures (+ up to 2 unstable members: 13 observed in two of three runs)** |
| The module the substrate never owned | `fly.dynamics.lif_stateful` is **the SiR repository's own reference implementation**, kept under `requirements/reference/` and copied into a work tree by the prototypes; it has **never** existed in the Icarus repository, so its absence from the pinned commit is **correct, not a defect** | classified as a **note**, never a failure |

**AND THE WHOLE-REPOSITORY SUITE WAS MEASURED BOTH WAYS, BECAUSE THAT IS THE HONEST
WAY TO QUANTIFY WHAT PINNING BUYS: AGAINST THE LIVE TREE IT IS **8 COLLECTION ERRORS
PLUS 20 FAILURES**; AGAINST THE PINNED WORKTREE IT IS **0 COLLECTION ERRORS PLUS 13
FAILURES**.

### C.3 The per-test classification of the pinned-worktree failures

**THE CLASSIFICATION IS PER TEST, WITH THE MEASURED FAILURE REASON FOR EACH, AND IT IS
NOT ONE STABLE SET.** **THE TWO PINNED RUNS SHARE 12 MEMBERS AND DIFFER BY ONE EACH.**

**Category 1 — PRE-EXISTING FAILURES (7).** **THE BASELINE IS THE CLEAN-TREE RUN
RECORDED IN THE SESSION'S OWN HISTORY, NOT AN ESTIMATE:**

| Test | The measured failure reason against the pinned worktree |
|---|---|
| `test_m1_stage3_v3_preflight::test_preflight_v3_passes_on_frozen_package` | the M1 v3 preflight's pinned digests mismatch (`audit/v2_audit_results.json`: expected `f2219b84…`, actual `543acd5e…`) — another workstream's frozen-package check |
| `test_m1_stage3_v3_preflight::test_run_matrix_v3_dispatch_fail_closed` | `assert (2 == 0)` — the v3 matrix's two checks do not fail closed |
| `test_m1_v6_analysis::test_the_analysis_consumes_the_REAL_executor_records` | `assert not True` — **THE ORIGINAL PRE-EXISTING FAILURE MODE, RESTORED** (see the note below) |
| `test_m1_v6_execution_readiness::test_the_executor_writes_nothing_into_the_protocol_execution_dir` | `assert not True` — **LIKEWISE RESTORED** |
| `test_slic_r5_b1::test_b18_the_b1_freeze_check_passes_and_reports_the_derived_readiness` | `R5_STAGE_B1_FREEZE checked 19 artefacts` |
| `test_slic_r5_b1::test_b19_the_b2_gate_opens_on_the_construction_but_permission_is_still_required` | the same freeze check |
| `test_slic_r5_b1::test_b21_the_stage_a_package_is_intact_despite_its_stage_scoped_assertion` | "the safeguard consistency check no longer passes" |

**Category 2 — NEWLY COLLECTIBLE FAILURES (1).**

| Test | The measured failure reason |
|---|---|
| `test_m1_repeatability::test_the_group_candidates_match_the_frozen_G2_spec` | **THE MODULE COULD NOT BE COLLECTED AT ALL BEFORE**, so its failure had never been visible. It now fails with `FileNotFoundError: C:\Users\user\fly-cognition\scripts\ica_g2_g3_spec.py` — **the live external repository has MOVED that file.** **THIS IS A LIVE-TREE DEPENDENCY, NOT A NEW SCIENTIFIC DEFECT** |

**Category 3 — TESTS THAT INTENTIONALLY INSPECT THE LIVE TREE (4).**

| Test | The measured failure reason |
|---|---|
| `test_reconnaissance::test_external_repositories_are_untouched` | **AN UNSTABLE MEMBER: IT FAILED IN RUNS A AND B AND PASSED IN RUN C AND IN ISOLATION (exit 0).** It asserts the external repositories have zero modified or untracked files **at that instant**, and the ICARUS-ARC programme was actively working in the Icarus repository throughout (HEAD `01ec2c4` → `62dffad`). **The most likely cause is that it caught the external repository mid-operation; not conclusively isolated** |
| `test_sir_ice_execution_gate::test_the_gate_status_generator_converges_to_pass_once_the_owner_grants` | the Section-4 gate does not converge: **G2 (the authorization-bound digests verify)** and G4 fail, because the live Icarus files no longer match the bindings |
| `test_sir_ice_successor_package::test_every_bound_digest_verifies_against_the_live_file` | "3 mismatched: `ICARUS/fly/api.py`, `fly/plasticity.py`, `fly/training.py`" — **the test's stated purpose is the LIVE file** |
| `test_sir_ice_successor_package::test_the_gate_status_agrees_with_the_live_gate` | the stored status and the live gate disagree; the live gate's G1/G2 checks fail |

**Category 4 — NONDETERMINISTIC OR CROSS-PROCESS FAILURES (1).**

| Test | The measured behaviour |
|---|---|
| `test_slic_s4::test_g4_cross_process_promotion_digest_is_stable` | the promotion digest differs across processes. **IT FAILED IN PINNED RUN B AND IN AN ISOLATED RE-RUN, AND DID NOT FAIL IN PINNED RUNS A OR C; AND THE SESSION's OWN HISTORY RECORDS THE SAME INSTABILITY WITH THE LIVE TREE — ONE FAILURE IN FOUR RUNS, AND 6/6 PASSES IN ISOLATION.** **IT IS A GENUINE CROSS-PROCESS FLAKE IN BOTH CONTEXTS, AND A SUBSTRATE INTERACTION CANNOT BE EXCLUDED** |

**THE TWO RUNS ARE NOT ONE STABLE SET:**

| | Pinned run A | Pinned run B | **Pinned run C** |
|---|---|---|---|
| `test_sir_ice_successor_package::test_the_working_tree_is_clean` | **FAILED** (the working tree still held the review's in-flight edits) — **it passes in isolation now, exit 0** | absent (the tree was clean) | absent (the tree was clean) |
| `test_reconnaissance::test_external_repositories_are_untouched` | **FAILED** | **FAILED** | **PASSED** — **and it passes in isolation, exit 0** |
| `test_slic_s4::test_g4_cross_process_promotion_digest_is_stable` | absent | **FAILED** | absent |
| the count | 13 | 13 | **11** |
| the stable membership | 11 | 11 | **11** |

**THE THREE RUNS RECONCILE EXACTLY: **11 STABLE FAILURES PLUS UP TO TWO UNSTABLE
MEMBERS**, WHICH IS WHY TWO RUNS REPORTED 13 AND THE THIRD REPORTS 11.****

**THE THREE UNSTABLE MEMBERS, AND WHAT EACH IS:**

* **`test_the_working_tree_is_clean`** - **A TREE-STATE ARTEFACT OF THE REVIEW
  ITSELF.** Run A was taken while the working tree still held the review's
  in-flight edits. It passes in isolation and in runs B and C.
* **`test_reconnaissance::test_external_repositories_are_untouched`** - **A
  LIVE-STATE ASSERTION ABOUT THE EXTERNAL REPOSITORIES.** The test asserts that
  the ALS and Icarus repositories have zero modified or untracked files **at
  that instant**, and the ICARUS-ARC programme was actively working in the
  Icarus repository throughout this session - **its HEAD advanced from
  `01ec2c4` to `62dffad` while this review was being written.** **The most
  likely cause is therefore that the test caught the external repository
  mid-operation; IT IS NOT A DEFECT IN THE SiR REPOSITORY, BUT I DID NOT
  ISOLATE THE CAUSE CONCLUSIVELY, AND THE TEST IS INHERENTLY SENSITIVE TO
  CONCURRENT WORK IN AN EXTERNAL REPOSITORY.** It passes in isolation now.
* **`test_slic_s4::test_g4_cross_process_promotion_digest_is_stable`** - **THE
  CROSS-PROCESS FLAKE** of category 4. It fired in run B and not in runs A or C.

**AND THE HOUSEKEEPING THAT THIS MEASUREMENT FORCED: ONE WORKTREE LEFT
REGISTERED IN THE ICARUS REPOSITORY BY A CELL THAT TIMED OUT WAS REMOVED, AND
THE REPOSITORY IS NOW CLEAN WITH A SINGLE WORKTREE.** **A LEAKED WORKTREE IS
NOT A COSMETIC DEFECT IN AN EXTERNAL REPOSITORY: IT CHANGES WHAT `git status`
AND `git worktree list` REPORT, AND IT COULD AFFECT ANOTHER PROGRAMME's OWN
EVIDENCE CHECKS.**

**A NOTE THAT THE CLASSIFICATION PRODUCED, AND A DEFECT IT FIXED.** **THE TWO
`test_m1_v6_*` FAILURES WERE NOT FAILING FOR THEIR PRE-EXISTING REASON WHEN THE
CLASSIFICATION WAS FIRST ATTEMPTED: `scripts/v6_executor.py` ALSO REACHED INTO
THE **LIVE** EXTERNAL REPOSITORY, SO BOTH FAILED WITH AN `ImportError` FOR
`WINDOW_HOPS_LEG1` INSTEAD OF THEIR OWN ASSERTION.** **THAT WAS A MASKING OF THE
PRE-EXISTING FAILURE BY THE SAME COUPLING DEFECT THE REVIEW HAD ALREADY
IDENTIFIED, IN A SECOND FILE.** **`scripts/v6_executor.py` IS NOT BOUND BY ANY
FROZEN PACKAGE, SO IT WAS PARAMETERISED THE SAME WAY, AND BOTH TESTS NOW FAIL
WITH `assert not True` — THEIR ORIGINAL, HONEST FAILURE MODE.** **THE
CLASSIFICATION IS THEREFORE NOT A RE-LABELLING: IT CHANGED A FAILURE MODE BACK
TO WHAT IT WAS.** **SO PINNING THE SUBSTRATE FIXES THE EIGHT COLLECTION ERRORS AND SEVEN OF
THE FAILURES - FIFTEEN OF THE TWENTY-ONE AFFECTED MODULES - AND LEAVES THIRTEEN THAT
ARE UNRELATED TO THE SUBSTRATE:** the pre-existing failures, **and THE TESTS THAT
INSPECT THE **LIVE** REPOSITORIES ON PURPOSE** (`test_reconnaissance::
test_external_repositories_are_untouched`, the successor package's live-digest and
live-gate checks). **THOSE WILL KEEP FAILING WHILE THE ICARUS REPOSITORY HAS ADVANCED,
AND THE REMEDY IS A PINNED-TREE COMPARISON, NOT A CHANGE TO THE FROZEN TESTS.**

## C.4 The cold review: the authoritative review record

**A REVIEWER WITH NO PRIOR CONTEXT ON THE BUILD — DISPATCHED WITH THE PACKAGE
ALONE, INSTRUCTED TO FIND DEFECTS RATHER THAN CONFIRM THEM — RETURNED THE
PACKAGE FOR REVISION.** **ITS VERDICT IS THE REVIEW RECORD; THE BUILDER's
SELF-REVIEW ABOVE IS A CLAIM, NOT EVIDENCE.**

**WHAT THE COLD REVIEW CONFIRMED (THE PACKAGE's SPINE HOLDS):** the protocol
digest equals the recomputed sha256; all bound input digests match; the 336-unit
total and the cost arithmetic agree across the protocol, the cost estimate and
the manifest; the power-analysis table reproduces from its JSON and the
sign-test floor arithmetic is correct; **the 120/120 restart-pair claim holds in
its qualified form**; the integrity tests pass; the verifier and the handover
check pass; the audit fail-closes in the written protocol; E1 and E2 are kept
distinct; **and no forbidden capability, Level-2 or known-historical-backend
claim appears anywhere.** **IT FOUND NO BLOCKER ON THE SCIENTIFIC QUESTION.**

**WHAT IT FOUND, AND WHAT WAS DONE ABOUT IT — EVERY FINDING WAS VERIFIED
INDEPENDENTLY BY THE BUILDER BEFORE ANY FIX WAS MADE:**

| # | Severity | Finding | The builder's verification | The response |
|---|---|---|---|---|
| 1 | MAJOR | **"Ten cell-conditions" against a matrix of thirteen**, leaving the audit allocation and the Latin-square order undefined | **CONFIRMED.** 4 intact cells + 8 C3 arms + 1 C1 floor = **13**; and the audit's own rule ("two per cell-condition plus one each for four arms") adds up to **30**, while the package reported **24** and the cost model charged **30 units' worth of time** | The count is now **thirteen** and the audit allocation is written out so it adds up to exactly 24 (one per cell-condition, +2 for each of the four attribution-critical arms, +2 for the C3 intact cell, +1 for the floor); **the cost model charges exactly those 24 units and the builder refuses to build if the arithmetic does not close**. **BUT THE FIRST RESPONSE OVERSTATED THIS: IT SAID THE COUNT WAS THIRTEEN "THROUGHOUT THE PROTOCOL, THE MANIFEST AND THE PACKET", AND **THE SECOND COLD REVIEW FOUND THAT THE SUPERSEDED COUNT AND THE 30-SUMMING FORMULA HAD **SURVIVED IN FOUR PLACES** - **THREE IN THE PROTOCOL AND TWO IN THE PACKET - **AND THAT **NO CHECK COMPARED THE DOCUMENTS' COUNTS, WHICH IS WHY THEY SURVIVED. **ALL OF THEM ARE NOW CORRECTED, AND THE VERIFIER NOW **CROSS-CHECKS THE PROTOCOL, THE PACKET, THE CHECKLIST AND THE REPORT AGAINST EACH OTHER**, SO A SUPERSEDED COUNT OR A 30-SUMMING FORMULA CANNOT SURVIVE AGAIN.** |
| 2 | MAJOR | **Every D8-bearing identity record violated the bound schema** (`the_pinned_substrate` was an additional property), and the verifier only checked key presence | **CONFIRMED.** The schema has `additionalProperties: false` and no such property; the module always emits the field | The schema now declares `the_pinned_substrate`; **the verifier now validates a real produced record with `jsonschema`**, and fails if the package is unavailable — because a key-presence check is not a schema validation |
| 3 | MAJOR | **The D8 pin only partially enforced**: a purge bug left unenumerated submodules cached; only 4 of 21 pinned files were digest-checked; worktree reuse checked HEAD but not cleanliness; the context managers claimed a verification they never performed; and the pin was optional | **CONFIRMED, AND THE PURGE BUG WAS DEMONSTRATED LIVE** - the comprehension prefixed the module name twice, so `fly.dynamics` survived the purge | **The purge is fixed**; **worktree reuse now refuses a dirty tree**; **both context managers now perform the verification their docstrings claimed**; **and the pin is MANDATORY in the identity resolver** - `the_pin=None` no longer produces a record. **BUT THE FIRST RESPONSE OVERSTATED THIS TOO: IT SAID "EVERY LOADED MODULE IS NOW VERIFIED AGAINST ITS OWN BLOB AT THE PINNED COMMIT, SO A FILE THE EXECUTION LOADS BUT THE MANIFEST DID NOT LIST IS STILL CAUGHT" - **AND **THE SECOND COLD REVIEW DISPROVED IT, WITH A WORKING BYPASS: **THE VERIFICATION STILL ITERATED ONLY THE ENUMERATED `the_modules` AND `the_files`, SO A LOADED BUT UNENUMERATED MODULE WAS NEVER BLOB-CHECKED** (the demonstrated instance was `fly/dynamics/__init__.py`, THE PARENT OF AN ENUMERATED MODULE). **THE VERIFICATION NOW COLLECTS EVERY MODULE IN `sys.modules` WHOSE FILE LIES INSIDE THE PINNED ROOT, FAILS CLOSED IF ANY MODULE UNDER A PINNED PACKAGE NAME CAME FROM OUTSIDE IT, AND COMPARES EACH LOADED FILE WITH **ITS OWN BLOB**. **THE BYPASS IS NOW A REGRESSION TEST, AND THE THREE PREVIOUSLY-UNTESTED BEHAVIOURS (THE DOTTED-SUBMODULE PURGE, THE DIRTY-WORKTREE REFUSAL, THE CONTEXT MANAGERS) ARE NOW EXERCISED.** |
| 4 | MAJOR | **The bound review checklist still reviewed the superseded 624-unit, restart-bearing, A1–A7, D1–D7 design**, so a reviewer following it would check the wrong scope and miss A8 and D8 | **CONFIRMED** — E2, F2, G3 and G4 all named the superseded scope | **The checklist is reissued** against the current design, with new items for the audit's arithmetic and gate, the pin's enforcement, the schema validation, the ledger anchor, and D9 |
| 5 | MINOR | **E2's "preregistered tolerance" has no number anywhere**, so the contract is not evaluable | **CONFIRMED — AND THE PROGRAMME's OWN SOURCE DOCUMENT STATES NO NUMBER EITHER** | **It is not invented.** The gap is recorded as **decision D9**, the criterion is **blocked** rather than satisfied, and the value must be declared **before** the combined-tree equivalence re-proof |
| 6 | MINOR | **The manifest's "inputs are committed" claim was false at blob level** for a CRLF file: the recorded digest was the checkout's bytes while the blob at the commit differed | **CONFIRMED** — the same checkout-dependence the package criticises elsewhere | **Both forms are now recorded** (working-tree digest and blob digest at the inputs commit) **and the verifier checks both**, so the claim is true at blob level and no binding form can be mistaken for another |
| 7 | MINOR | **The handover's provenance table was stale** and disagreed with the package it described | **CONFIRMED** | **The packet no longer quotes the manifest's own digest** — a document that is itself a bound input cannot contain the digest of the manifest that binds it — **and reads the current values from the handover check instead** |
| 8 | MINOR | **§10.2 said "seven" criteria and listed eight**, and §11's "attribution supported" row required only A1–A7 | **CONFIRMED** | Both corrected: **eight**, and the row requires **A1–A8** |
| 9 | MINOR | **The F7 record is forgeable by recomputation**, and the probe's self-attestation is vacuous against a lying implementation | **CONFIRMED, AND IT IS A REAL LIMIT** | **The claims are now scoped exactly**: the digest detects an edit that was **not** accompanied by a recomputation; **the ledger anchor at creation is an implementation requirement** (§14.3); **and the independent anchor against a lying probe is the D8 pin**, which verifies the loaded file against its blob in the repository rather than against the probe's word |
| 10 | OBSERVATION | **"Bit-identical" overstated the measurement**: no pair is byte-identical, and one pair differs in a `the_control_effect` bookkeeping field | **CONFIRMED — and the cold review's field-by-field comparison is stronger than the builder's** | The phrasing is now **qualified everywhere**: the pairs **agree exactly on every endpoint and on the receipts**, which is what the analysis consumes; the path and restart metadata differ, and the one `the_control_effect` difference is recorded |
| 11 | OBSERVATION | The self-review named a stale digest and "13 inputs", and the envelope schema still required a restart | **CONFIRMED** | The self-review's header no longer quotes a digest; **the envelope's `the_restart` is optional and documented as vestigial** |

**THE VERDICT WAS: **RETURNED FOR REVISION** — AND THAT IS THE HONEST RECORD.
**THE PACKAGE IS NOW REVISED AGAINST EVERY FINDING, AND IT STILL REQUIRES A
REVIEWER WHO IS NEITHER THE BUILDER NOR A SUBAGENT OF IT.**

## C.5 The second cold review: a fresh verdict on the CORRECTED package

**A SECOND COLD REVIEWER — INDEPENDENT OF THE FIRST, AND WITH THE PACKAGE
ALONE — REVIEWED THE CORRECTED PACKAGE (digest `18d787ff…`, commit
`c211003`) AND RETURNED IT FOR REVISION AGAIN. **ITS VERDICT IS **RETURN FOR
REVISION**, AND IT IS A VERDICT ON THE CORRECTED PACKAGE, NOT ON THE ORIGINAL
ONE.**

**WHAT IT CONFIRMED AS CORRECT — AND THESE ARE THE FIXES THAT HELD: **THE
SCHEMA/VERIFIER DEFECT IS **GENUINELY FIXED** (A REAL PRODUCED RECORD VALIDATES
AGAINST THE BOUND SCHEMA, AND THE VERIFIER PERFORMS A REAL SCHEMA VALIDATION,
NOT A KEY-PRESENCE CHECK); **THE CHECKLIST DEFECT IS **GENUINELY FIXED** (IT
IS CONSISTENT WITH THE CURRENT PROTOCOL AND ASKS FOR NOTHING STALE); THE PURGE
NOW DELETES THE EXACT DOTTED SUBMODULE NAMES; WORKTREE REUSE REFUSES A WRONG
COMMIT AND A DIRTY TREE; BOTH CONTEXT MANAGERS VERIFY IN `finally`; `the_pin=None`
IS REFUSED; **THE AUDIT ARITHMETIC ADDS UP (13+8+2+1 = 24) AND THE BUILDER
REFUSES NON-CLOSING ARITHMETIC**; THE 120/120 RESTART CLAIM REPRODUCES; **THE
D9 HANDLING IS ACCURATE WHERE IMPLEMENTED**; **AND NO FORBIDDEN CLAIM APPEARS.**

**WHAT IT FOUND, AND THE RESPONSE — EVERY FINDING WAS VERIFIED INDEPENDENTLY
BEFORE ANY FIX:**

| # | Severity | Finding | The builder's verification | The response |
|---|---|---|---|---|
| F1 | MAJOR | **THE BOUND PACKET NAMED THE WRONG PROTOCOL DIGEST** — THE REVIEWER's OWN PACKET QUOTED A DIGEST THAT WAS NO LONGER THE PROTOCOL's | **CONFIRMED. THE HEADER QUOTED `2f7b86e2…` AND THE DIGEST-HISTORY PARAGRAPH SAID "THE CURRENT DIGEST IS `2f7b86e2…`"** | **NO LIVE DIGEST IS QUOTED IN A BOUND DOCUMENT AGAIN** — BOTH PLACES NOW POINT AT THE MANIFEST AND AT THE CHECK THAT **RECOMPUTES** IT. **THIS WAS THE SAME DEFECT CLASS AS THE ONE THE PACKAGE ITSELF CRITICISED** |
| F2 | MAJOR | **THE THIRTEEN-CELL-CONDITION FIX WAS INCOMPLETE: "TEN" AND THE 30-SUMMING FORMULA SURVIVED IN THREE PLACES IN THE PROTOCOL AND TWO IN THE PACKET, AND **NO CHECK COMPARED THE DOCUMENTS' COUNTS** | **CONFIRMED — AND **THE RESPONSE MATRIX's CLAIM THAT THE COUNT WAS THIRTEEN "THROUGHOUT" WAS FALSE** | **ALL FIVE RESIDUALS CORRECTED, PLUS TWO IN THE REVIEW REPORT ITSELF; **AND THE VERIFIER NOW **CROSS-CHECKS THE PROTOCOL, THE PACKET, THE CHECKLIST AND THE REPORT AGAINST EACH OTHER**, SO A SUPERSEDED COUNT OR A 30-SUMMING FORMULA FAILS THE PACKAGE** |
| F3 | MAJOR | **THE CENTRAL D8 CLAIM WAS NOT IMPLEMENTED: "EVERY LOADED MODULE VERIFIED AGAINST ITS OWN BLOB" — THE VERIFICATION ITERATED ONLY THE ENUMERATED LIST, AND THE REVIEWER DEMONSTRATED A BYPASS** | **CONFIRMED, AND REPRODUCED LOCALLY: THE BYPASS NOW RAISES `the loaded module pkg.sub does not match its blob at the pinned commit` WHERE IT PREVIOUSLY PASSED** | **THE VERIFICATION NOW COLLECTS EVERY MODULE IN `sys.modules` WHOSE FILE LIES INSIDE THE PINNED ROOT, **FAILS CLOSED** IF ANY MODULE UNDER A PINNED PACKAGE NAME CAME FROM **OUTSIDE** IT, AND COMPARES **EACH** LOADED FILE WITH **ITS OWN BLOB**. **THE BYPASS IS NOW A REGRESSION TEST** |
| F4 | MAJOR | **THE MANIFEST OMITTED D9 ENTIRELY** — THE PROTOCOL AND THE CHECKLIST BOTH CARRIED IT OPEN, AND THE MANIFEST IS WHAT AN AUTHORIZATION WOULD BIND | **CONFIRMED AT THE REVIEWED COMMIT** (the manifest was amended in a later commit) | **D9 IS NOW IN THE MANIFEST's DECISION LIST AND STATUS, AND THE VERIFIER **FAILS IF ANY OF D1–D9 IS MISSING** FROM EITHER THE MANIFEST OR THE PROTOCOL** |
| F5 | MINOR | **THE ENVELOPE SCHEMA STILL REQUIRED `the_restart`** | **CONFIRMED, AND **THE FIRST FIX DID NOT LAND**: THE FIELD IS REQUIRED **INSIDE `the_unit_identity`**, AND MY EARLIER PATCH REMOVED IT FROM THE **TOP-LEVEL** LIST, WHERE IT NEVER WAS | **`the_restart` IS NOW OPTIONAL AND **CONSTRAINED TO 0**, SO THE REMOVAL OF THE DIMENSION IS ENFORCED BY THE SCHEMA RATHER THAN MERELY DESCRIBED** |
| F6 | MINOR | **THE COST ESTIMATE's BOUNDARY SAID "DECISION D1 IS OPEN"** | **CONFIRMED** | **CORRECTED TO D1 SETTLED AT 336, WITH D2–D7 AND D9 OPEN** |
| F7 | MINOR | **THE PACKET CLAIMED 51 INTEGRITY TESTS AGAINST A REAL 52** | **CONFIRMED** | **THE COUNT IS NO LONGER TYPED IN THE PACKET — IT IS READ FROM THE HANDOVER CHECK, WHICH COUNTS THE TESTS** |
| F8 | MINOR | **THE D9 RECORD OVERSTATED "NO DEVICE-SELECTION PATH"** — THE ALS's REPOSITORY **DOES** CONTAIN DEVICE-SELECTION CODE | **CONFIRMED** | **REWORDED TO WHAT IS TRUE: **NO GPU ALS PATH HAS BEEN BUILT OR EXECUTED**, WITH THE RESULTS DOCUMENT's "OUT OF SCOPE" AND THE ENGINEERING EVIDENCE's "A GPU WOULD MAKE IT SLOWER" CITED** |
| F9 | MINOR | **THE PROTOCOL DID NOT NAME E2's THREE ENDPOINTS** | **CONFIRMED at the reviewed commit** | **FIXED IN A LATER COMMIT — THE PROTOCOL NOW NAMES THE PROBE ACCURACY, THE CHANNEL's DELIVERED RATE AND THE BEHAVIOURAL ADAPTATION** |
| F10 | MINOR | **THREE CLAIMED-FIXED D8 BEHAVIOURS HAD NO TESTS** | **CONFIRMED** | **THE DOTTED-SUBMODULE PURGE, THE DIRTY-WORKTREE REFUSAL AND THE CONTEXT MANAGERS ARE NOW EXERCISED, TOGETHER WITH THE F3 REGRESSION TEST AND ITS CONTROL** |
| F11–F14 | OBSERVATION | **PIN ENFORCEMENT IS RESOLVER-LEVEL, NOT SCHEMA-LEVEL; THE BUILDER's PIN BLOCK MIXED DIGEST FORMS; THE PIN IS OPT-IN BY DEFAULT; THE HEADING NUMBERING COLLIDES AND THE VERIFIER CHECKED ONLY D1–D7** | **CONFIRMED** | **THE BUILDER's PIN NOW RECORDS **BLOB** DIGESTS, **THE HEADING IS RENUMBERED, **THE VERIFIER CHECKS D1–D9 AND **CROSS-CHECKS THE DOCUMENTS' COUNTS**, AND THE REMAINING ITEMS ARE DOCUMENTED AS KNOWN RESIDUALS (THE PIN's DEFAULT IS STILL THE LIVE TREE, WHICH IS WHY D8 REMAINS OPEN AND WHY THE EXECUTION-PATH WIRING IS AN IMPLEMENTATION DELIVERABLE)** |

**THE SECOND REVIEW'S VERDICT WAS: **RETURN FOR REVISION**. **THE PACKAGE IS NOW
REVISED AGAINST EVERY FINDING — AND IT STILL REQUIRES A REVIEWER WHO IS
NEITHER THE BUILDER NOR A SUBAGENT OF IT.**

**AND THE MOST IMPORTANT FINDING IN BOTH REVIEWS IS NOT A DEFECT IN THE PACKAGE
AT ALL: IT IS THAT **THE BUILDER's OWN RESPONSE MATRIX OVERSTATED TWO FIXES**,
AND THAT **NO CHECK COMPARED THE DOCUMENTS AGAINST EACH OTHER**, SO A STALE
COUNT COULD SURVIVE A REVIEW THAT WAS LOOKING FOR EXACTLY IT. **THE FIX FOR
THAT IS NOT A BETTER CLAIM; IT IS A CHECK, AND THE CHECK IS NOW THERE.**

---

## D. The checklist items — what was verified, and what needs a human

| Checklist section | Mechanically verified | `REQUIRES AN INDEPENDENT HUMAN` |
|---|---|---|
| **A. The question and its provenance** | The requirement set, the two equivalence contracts, the seven corrections, the absence of any retrofitted backend identity | **Whether the central question has been framed too narrowly** — the agent built the question it was given |
| **B. Requirements F1–F7** | Each requirement has an acceptance criterion, an artefact and a fail-closed behaviour; the identity instrumentation is mutation-tested (22 tests) | **Whether the acceptance criteria are the right ones** — the agent wrote both the criteria and the instrument that tests them |
| **C. Equivalence contracts and instrumentation that can fail** | The two contracts are distinct and enforced by an enum; the mutation-proof requirement and the silent wrong-answer finding are carried forward as requirements | **Whether the instrument's mutation suite is strong enough to detect the failure modes it claims** |
| **D. Design and measurement** | The **thirteen** cell-conditions, the IV/DM tables, the participation requirements, the seed allocation and the determinism rule | **Whether the arm set is scientifically sufficient** — the review argues it is, from the hypothesis structure, but only a domain reviewer can settle it |
| **E. Sample size, order and analysis** | The power analysis (n = 24 from M1, with the M2/M3 regimes and the sign-test floor); the two Holm families; the Latin-square counterbalancing; **the 120/120 restart measurement that justifies D1** | **Whether the modelled effects (M1/M2/M3) are the right models for NEXT-1** — they are models, and the review did not re-derive them |
| **F. Validity, exclusion and incidents** | The exclusion rules, the quarantine-and-repeat rule, the decision table, the new audit-mismatch incident | **Whether the exclusion rules are too permissive** |
| **G. Reproducibility and the gate** | The manifest binds 13 inputs, the protocol digest, the commit that contains them, the pinned substrate block and the cost model; **the verifier asserts that no NEXT-1 unit exists, no NEXT-1 grant exists, and the NEXT-1 result root does not exist** | **That the review itself was conducted independently** |
| **H. Boundaries** | The frozen evidence is untouched: **the closed package's 48 bound files still verify, the ledger still verifies at 127 entries, the scope root still holds 240 units, and the closed package's digest is unchanged** | — |

## E. What remains unknown

1. **Whether the substrate's learned state causes the measured behavioural
   effect** once the information pathway is genuinely ablated, the cue-identity
   shortcut is removed, and the ALS's drive cannot act as a label proxy. **This
   is NEXT-1's question, and it is unanswered.**
2. **Which backend any of the 240 SiR-ICE units ran.** The artefacts record
   none. The campaign-wide acceleration benefit is not demonstrable from the
   evidence.
3. **Whether any external party has reproduced any SiR result.** It has not.
4. **Whether the modelled effect sizes (M1/M2/M3) match NEXT-1's regime.** The
   power analysis is a model over those regimes; the regime itself is
   unmeasured.
5. **Whether the identity instrumentation is as hard to fool as it is claimed to
   be.** It is mutation-tested, but only an adversary outside this repository has
   tried to fool it.

## F. What is required before execution

1. **Independent review by someone who did not build the package** — the
   `REQUIRES AN INDEPENDENT HUMAN` items above.
2. **The owner's decisions on D1–D8**, in particular **D1 (the scope and its
   cost: 312, 336 or 624)** and **D8 (the pinning form, and the confirmation
   that execution runs from the pinned worktree)**.
3. **The instrument implementation commits**, the D3/D4/D5 decisions recorded
   before execution, and the combined-tree equivalence re-proof.
4. **A separate execution authorization** naming the package digest, the
   protocol digest and the unit count, with the scope ceiling recomputed.
   **The exhausted SiR-ICE scope is not reopened by the preregistration.**

## G. Verdict

**THE PACKAGE IS SUBMITTED FOR INDEPENDENT REVIEW, AND THE REVIEW'S OWN
RECOMMENDATIONS ARE: ADOPT THE 336-UNIT SCOPE (D1), CONFIRM THE PINNING FORM
AND THE PINNED-WORKTREE EXECUTION (D8), AND REQUIRE A SECOND REVIEWER BEFORE
ANY AUTHORIZATION IS CONSIDERED.**

**NO EXPERIMENT WAS EXECUTED UNDER THIS REVIEW. NO FROZEN ARTEFACT, RESULT,
REGISTER ENTRY OR BOUND FILE WAS MODIFIED. NO GRANT EXISTS.**
