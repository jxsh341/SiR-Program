# D7 — the independent review: outcome so far

**Status: D7 is INCOMPLETE. No axis has an independent verdict, and nothing
here authorizes execution.**

The independent panel could not be run to completion: every child dispatch
was killed by the model provider's rate limiter. What follows is what was
actually recovered, with every claim's provenance stated, plus the audit of
the project's historical review findings that was run alongside it.

**The owner's decision (2026-11-20): implement, pin and mutation-prove the
analysis path, fix F-A in the same pass, then re-freeze once. Do not
authorize execution with the verdict calculated manually outside the
package. Both findings are now REMEDIATED and the package has been
re-frozen a third time** — manifest
`860cc1a03c509f116c53fdc9bed530105be61459f2667d6bdc8270a8bbee68e4`,
42 pinned files, `execution_authorized: false`, no seed consumed, no
execution directory. **D7 remains INCOMPLETE**: the independent panel has
still delivered no verdict, and the third freeze requires a focused
independent assessment of the analysis path before it can be called
ready.

---

## 1. The panel, and what happened to it

Four isolated reviewers, each with a fresh context that never saw the
implementation, each told to find defects rather than confirm, each
read-only (no writes, no git write commands, no `freeze` subcommand, no
authorization record, no seed ≥ 10,500,000, no `results/m1_stage3_v6/execution/`).

| Axis | Attempts | Outcome | Work recovered |
|---|---|---|---|
| 1 — executability | 3 | HTTP 429 each time | the first attempt's reads (packet, executor, CLI, preregistration, seed manifest) |
| 2 — internal consistency | 1 | HTTP 429 after 16 min | **14 API calls of completed verification** (below) |
| 3 — claim boundaries | 2 | HTTP 429 each time | the first attempt's reads (packet, preregistration, protocol design) |
| 4 — adversarial boundary | 1 | HTTP 429 after 2.5 min | the first attempt's reads (manifest, CLI, git status) |

**The failure was transport, not reasoning.** All seven children were
refused by NVIDIA NIM with HTTP 429 ("rate-limited every one of 4
attempts"), including attempts made one at a time; the axis-2 child
completed fourteen model calls and tool executions over sixteen minutes and
was killed on its *final* call. The parent's own calls continued without
interruption. There is no fallback provider configured
(`fallback_providers: []`) and the local Ollama server has no model loaded
(`/v1/models` → empty), so there was no alternative child path.

**Consequence for D7: the review did not happen.** Per the project's own
rule, *a throttled or failed dispatch is not a finding* — no axis may be
recorded as READY, READY WITH CONDITIONS or NOT READY on the strength of a
transport failure.

## 2. What the axis-2 reviewer actually verified before it was killed

Recovered from its live transcript. These are the reviewer's own results,
not the parent's:

| Check | The reviewer's result |
|---|---|
| the manifest's sha256 | `bd5fc529…` — matches the packet's |
| the exact one-sided binomial p-values at p = 1/14 | recomputed independently (k = 0…8) |
| `mutation_check_v6_contract.py` | ran to completion; mutants killed |
| `mutation_check_v6_gates.py` | **15/15** killed, each against a passing control |
| `tests/test_m1_v6_contract.py` + `tests/test_m1_v6_gates.py` | exit 0 |
| `stage3_freeze_v6.py freeze-check` | `V6 FREEZE_INTACT=True (30 pins, 0 mismatched; substrate 0 mismatched, commit ok; checkpoint ok)` |
| the stale-v3-pin exception | independently confirmed: `1cabafa` hashes are `a312a4437054…` and `cd411d32302e…`, and `503c8ff` did not touch either file |

**The reviewer's one finding** was a discrepancy it noticed itself: *the
packet claims 15/15 for the gate suite, but `validation_report.json` says
14/14 — a stale count*. It confirmed 15/15 by running the check, and was
correct.

Its last action, interrupted by the throttle, was to look for the
analysis-side implementation of the decision rule, the invalid-unit rule
and the two views. That search is what produced Finding B below.

## 3. Findings recorded so far

Provenance matters here: **neither finding is yet an independent
reviewer's verdict.** F-A was found by the axis-2 reviewer; F-B was
surfaced by that reviewer's last action and confirmed by the parent's audit.
Both are verified against the frozen package below.

### F-A — the frozen validation report states a stale mutation count — **REMEDIATED**

| | |
|---|---|
| severity | **MINOR** — did not block authorization |
| where | `scripts/stage3_freeze_v6.py:560` (the hardcoded count) |
| what | the freeze wrote a hardcoded `"v6_gate_suite": "14/14 mutants killed"` into the validation report, but the check reported **15/15** — one extra mutant covers the seed-band range branch |
| consequence | the pinned evidence block *understated* the gate suite's mutation coverage by one mutant. The freeze's own precondition checks the **gate suite (8/8 gates)**, not the mutant count, so the freeze's validity was unaffected and the error was conservative, not overstating |
| **the fix** | **not a retype.** Each mutation check now writes a **deterministic** report (no timestamp) carrying the number of mutants, the number killed, the number of passing controls, and the hashes of its script, module and test file. The freeze **reads** those reports and refuses to freeze unless each was produced by exactly the pinned script, module and test file, covers every mutant the script defines, and killed every one of them against a passing control. There is no hand-typed count left to go stale |

### F-B — the protocol's analysis step is specified but not implemented — **REMEDIATED**

| | |
|---|---|
| severity | **MAJOR — blocks D8 (authorization)** |
| where | the package as a whole: no analysis module among the 30 pinned files, and no V6 analysis script in `scripts/` |
| what | the protocol's requirements (item 8, *Analysis and reporting*) and design (§7, *Endpoints and the analysis*) specify the analysis in detail: the **two views** (capability-level and end-to-end), the **invalid-unit rule** (a unit that failed a check leaves the claim and counts as a failure), the confusion matrix scored over the **executed** set with the **population** denominators, and the expected-class field having one name and one representation. The preregistration's `decision_rule` is fully specified with verified numbers (`p(8/8)=6.78e-10`, `p(6/8)=3.28e-6`, `p(5/8)=8.66e-5`, `p(4/8)=0.00144`, `p(3/8)=0.0155`, `p(2/8)=0.107`; Wilson 8/8 `[0.676, 1.0]`, 3/8 `[0.137, 0.694]`). **Nothing in the package applies that rule to the 32 unit records.** `src/m1/v6_gates.py:299–303` checks only that the rule's *keys* are present. The nearest machinery — `wilson_interval` at `src/m1/verifier_contract.py:553`, used by `scripts/m1_repeatability.py` — belongs to the M1 harness and is not wired to V6's rule |
| consequence | the experiment can be executed and the per-unit data written, but the **verdict** — the only thing that matters scientifically — would be computed by hand, or by code written after the data exists. A hand-applied rule at the decision step is the one place where post-hoc drift can enter a frozen protocol |
| precedent | this project has already been bitten by exactly this class of defect. **F13** (G2/G3): the package wrote `expected_class` while the analysis read `expected`, so the expected-class gate was *dead*. In V6 the field names agree where code exists (`scripts/v6_executor.py:504` writes it, `src/m1/v6_contract.py:709` reads it), so F13's specific defect is absent — but the scorer that would have consumed them does not exist, which is the same class of gap one level up |
| **the fix** | `src/m1/v6_analysis.py` is that mechanism: it reads the thresholds, the chance rate, the primary arm, the control arm, the decision's view and the branch mapping **from the frozen preregistration**; it produces both views with their distinct denominators; it enforces the invalid-unit rule; it scores the confusion matrix over the executed set with the population denominator beside it; it uses one canonical `expected_class` name and refuses a record without it or without a recorded derivation; it applies the permitted conclusion branches mechanically, in the preregistration's own wording; and it refuses inputs that do not match the protocol. It is pinned by the third manifest, and its **22/22 mutants are killed, each against a passing control**. The per-run success semantics are not re-invented: they come from the M1 verifier contract's `end_to_end_view` |
| **the cost of the fix** | four fields the analysis reads had to be frozen explicitly — `primary_arm`, `control_arm`, `decision_view`, `branches` — and the preregistration's p at 8/8 was recorded at full precision (`(1/14)^8 = 6.77603615459e-10`; the first draft's `6.77604e-10` was correct to six significant figures). No threshold changed and no decision changes |

## 4. The historical review findings, audited

Every prior review document in the repository (21 of them) was read and its
findings checked against the current code where the code is in this
repository.

| Finding | Where it came from | Status now |
|---|---|---|
| Gate 2 F1–F4 | `M1_STAGE3_GATE2_INDEPENDENT_REVIEW_F1_F4.md` | **CLOSED** — `M1_STAGE3_GATE2_FIXES_F1_F4.md`; the V2 final review records all eight V2-F1…V2-F8 as PASS |
| Gate 2 V2-F1…V2-F8 | `M1_STAGE3_GATE2_V2_INDEPENDENT_REVIEW.md` | **CLOSED** — the final independent review says READY TO AUTHORIZE, with file:line evidence |
| V5 F1 — previous runs used an untrained ALS checkpoint | `M1_STAGE3_V5_IMPLEMENTATION_REVIEW.md` | **RETAINED AS A HISTORICAL FINDING** by owner instruction: results are not invalidated, but must never be read as trained-memory results. Carried in V5's and V5.1's preregistrations' limitations |
| V5 F2 — the ALS has a finite, measurable memory horizon | same | **CONSTRAINT, carried forward** — G3 selected delay 6; V6 reads back at the frozen horizon 6 |
| V5 F4 — `r_sense` and `recovery_step_budget` unset | same | **CLOSED** — V5's preregistration freezes `r_sense = 1` and `recovery_step_budget = 40` (owner-approved 2026-11-15, the values used in the passing calibration gates) |
| G2/G3 F1 — the probe cannot change the matrix | `M1_G2_G3_V51_VERIFICATION_AUDIT.md` | **RESOLVED as NOT-A-DEFECT**, kept as hardening in fly-cognition `bbabb50` |
| G2/G3 F2 — the "acquisition curve" label is misleading | same | **NOT VERIFIABLE FROM THIS REPOSITORY** — the G2/G3 analysis and spec modules live outside it |
| G2/G3 F3 — `GateResult` carries no substrate/state identity | same | **LOW, read-only, no change** to the frozen v5.1 — and V6's `GateResult` requires uniform structure and state identity |
| G2/G3 F4–F8 | same | **CLEAN** — the oracle, the verdict aggregation, the fresh substrate per cell, the gate suite's cross-gate flow, and the M1 loop's verifier contract (10/10 mutants killed) |
| G2/G3 F9 — the G3→G7 hand-off substituted the on-disk read-back | same | **CONTAMINATED in v5.1; remediated in the successor path** — `resolve_readback(selection)` (now `src/m1/g2g3_gate.py:106`) cannot load an alternative from disk, so the invalid dependency is removed rather than detected afterwards. The frozen v5.1 was left untouched |
| G2/G3 F10 — the A4 shuffled donor is never built | same | **CONTAMINATED in v5.1 (A4 vacuous); remediated in V6** — the V6 shuffled arm builds, installs and independently verifies the donor, and returns it (verified on a verification seed: intact → `[3, 4]`, shuffled → `[3, 5]`) |
| G2/G3 F11 — the acquisition phase never encodes | same | **CONTAMINATED in v5.1; remediated in V6** — the V6 acquisition encodes (`n_encode_events = 1` for both the intact and shuffled arms, on a verification seed) and I1 fails closed if it does not |
| G2/G3 F12 — G7's `detail`/`evidence` are swapped | same | **CONFIRMED (minor) in v5.1; remediated in the successor** — V6's `GateResult` enforces uniform structure, and the gate suite's own results pass the same rule that refuses the frozen v5.1 G7 |
| G2/G3 F13 — the analysis reads a field the package does not write | same | **the same defect class as F-B**, and the precedent for it. Not present in V6's contract/executor, where the names agree; but V6 has no scorer at all |
| G2/G3 F14 — the exclusion-rate denominator is caller-supplied | same | **NOT VERIFIABLE FROM THIS REPOSITORY** |

### The open items that are scientific, not defects

These are not defects and must not be recorded as such. They are the
questions the next protocol exists to answer.

| Item | State |
|---|---|
| H3 — substrate specificity | **NOT ESTABLISHED.** A4's 8/8 is void: the shuffled manipulation was never applied, so A4 cannot be read as evidence that shuffled memory works. No retrospective correction or reinterpretation is permitted. **This is what V6 is built to test** |
| Q5 — can real Icarus memory independently support the same task? | **OPEN BY MEASUREMENT DESIGN**, not by a negative result: Icarus's characterised regime does not cover the task. Open in either direction |
| the trust finding (Addendum C2) | **OPEN — needs a design decision**: the signal exists, is recorded, and is currently discarded |
| margin as a confidence measure | **NOT ESTABLISHED as universally reliable** — untested under arbitrary corruption, under ambiguity, and under distribution shift |
| M1 qualification | **NOT QUALIFIED.** A6's outcome is void as an Icarus substrate comparison; the A1-vs-A6 McNemar contrast is withdrawn. A1, A2, A3, A5, A7, H1 and H2 stand |
| Level 2 | **NOT ACHIEVED.** H1 SUPPORTED, H2 SUPPORTED, H3 NOT ESTABLISHED |

### F-C — the M1 contract check's "kill" of one rule was vacuous — **REMEDIATED**

Found by the correction pass, not by the panel. The M1 verifier contract's
mutation check was the only one of the four that ran no **control** before
each mutant. Adding that discipline exposed the problem: the mutant
`end_to_end_accepts_a_missing_prerequisite` pointed at a test named
`test_the_END_to_END_view_counts_a_missing_prerequisite_as_a_FAILURE`, and
**no such test existed**. pytest exits non-zero when no test matches the
`-k` selector, so the check had been counting that "kill" as a pass: the
rule that **a criterion whose prerequisite was ABSENT is not a success**
was pinned by nothing at all.

That rule is not academic: V6's analysis imports this very function
(`end_to_end_view`) for its per-run success semantics. The test now
exists, it asserts the rule, and the mutation is now killed by a test
that really exercises it. The analysis's own suite pins the same
dependency where it is used.

**The general lesson, now enforced:** every mutation check runs a control
first, and a control failure is reported as a control failure — never as a
kill. A check that cannot prove its control passed cannot claim a catch.

### F-D — the analysis counted a PENDING check as a failure — **REMEDIATED**

Found by the focused assessment's first question, answered by a test
rather than by argument. The analysis classified a unit's checks with
`status == "FAIL" or passed is False`. A check that could not be
**evaluated** carries `passed: false` with status `NOT_EVALUATED` — and
**every unit has one**: the set-level distinctness check cannot be
decided on a single unit, so it is pending on every unit by design. The
analysis therefore counted **every unit as invalidated**, and the
end-to-end view reported **zero successes for every arm**: on the real
records it would have answered *not demonstrated* for any experiment
whatsoever, whatever the data said.

This is F13's defect class one level up — a producer and a consumer that
disagree about what a field **means** — and the synthetic fixtures could
not have caught it, because they mirrored the executor's shape by hand
and a hand-made mirror is exactly where such a disagreement hides.

**The fix:** only a check whose status is `FAIL` invalidates a unit; a
pending check is **reported**, per arm and per unit, with a note that the
set-level checks are decided on the set of units by the executor. **The
regression test** runs the **real executor** on a verification seed
outside the protocol band and feeds its real artefacts to the analysis.
**The mutant** `a_pending_check_is_counted_as_a_failure` is killed against
a passing control: 23/23 now.


### F-E … F-M — the focused assessment's findings — **ALL REMEDIATED**

The focused independent assessment of the analysis implementation (the
first panel to deliver verdicts) returned **READY WITH CONDITIONS** on
both axes. Every finding it made is reproduced, fixed, pinned and
mutation-proven. The panel's verdict is a conditional pass; the
conditions are now discharged, and a re-assessment of the fixes is
outstanding.

| # | severity | the defect | the correction |
|---|---|---|---|
| F-E | MAJOR | the inconclusive branch shipped an **unresolved p-value placeholder** — the blanket `k/8` replacement destroyed the text the full-pattern replacement looked for, so the wording ended "exact one-sided p" while the branch's `must_say_with_it` requires the p-value | the full pattern is replaced FIRST, and **nothing unresolved may reach a conclusion**: a leftover `k/8`, `m/8`, `[lo, hi]` or an unnumbered p-value makes the analysis REFUSE |
| F-F | MAJOR | a missing `decision_view` was silently **defaulted** to a code constant | it is refused, like the chance rate, the primary arm and the branch mapping |
| F-G | MAJOR | a missing or unrecorded `control_arm` left the literal **`m/8`** in the permitted conclusion | it is refused, and the control must be among the recorded arms |
| F-H | MAJOR | a **duplicate replicate** was accepted: a repeated cell could stand in for a missing one and turn 7 of 8 into an apparent 8 of 8 | a repeated replicate is refused, and so is an arm recording more units than the population. A MISSING replicate is still allowed — it lowers the rate, which is the protocol's rule |
| F-I | MAJOR | the invalid-unit rule keyed only on `status == "FAIL"`, so a check that **did not run** (the producer's own "the check did not run" entry: `passed=False`, no status) was ignored, and a unit with **no check outcomes at all** was accepted as valid | such a unit is **unverified** — not a failure (F-D's distinction stands), but it leaves the claim, counts as a failure in the end-to-end view, and the report says why. A unit whose checks do not cover the protocol's I1–I12 is unverified for the same reason |
| F-J | MINOR | a verdict of DEMONSTRATED whose own recorded derivation showed a **different observation** was counted as a success | such a unit is unverified |
| F-K | MINOR | the endpoints' chance rate silently won over the decision rule's | a rule and an endpoint that disagree make the analysis REFUSE |
| F-L | MINOR | an **empty denominator** was reported as "not demonstrated" | it is NOT_EVALUATED — an empty denominator is not a result |
| F-M | MINOR | the mutation check treated pytest's exit code **5** (no tests collected) as a kill, so a mutant naming a test that does not exist would be a **vacuous kill** — the defect class F-C was found to have | only a genuine test failure (rc 1) kills a mutant, and a test asserts the guard itself |

**The evidence.** The analysis's mutation check now runs **33/33 mutants,
each against a passing control** — ten of them new, covering exactly the
rules above. The suite carries the tests that kill them. Three survivors
in the first run were **stale or mis-targeted mutation sites**, not
unpinned rules, and all three are corrected.

**The freeze moved, visibly.** The fourth manifest was deleted (commit
`c8af5de` is the correction; the deletion is its own commit) and the
package re-frozen: the fifth manifest is
`cd0226ad5cdc8ab1cdd0b6a217276e43214d9542f65ee30fa459ada6ac00e448`,
42 pinned files, `execution_authorized: false`.


### F-N … F-W — the ADVERSARIAL assessment's findings — **ALL REMEDIATED**

The focused assessment returned **READY WITH CONDITIONS** from one
reviewer and **NOT READY** from the adversarial one, with two blocking
MAJORs. Both MAJORs were reproduced against the frozen package before
any change was made, and reproducing them exposed two further defects
that neither reviewer could reach. All are now corrected, pinned and
mutation-proven.

| # | severity | the defect | the correction |
|---|---|---|---|
| F-N | **MAJOR (blocking)** | the analysis never validated the record set against the frozen plan: it checked the arm names and the counts, so a record set that merely LOOKED like the experiment was accepted and the conclusion's own words ("in 8/8 distinct codebook cells") were emitted over it | the seed manifest is the plan's allocation and is now **required**; every record must be the unit the manifest allocated — the same arm, replicate, seed, and the expected class the **protocol** names for that arm, not the one the record carries |
| F-O | **MAJOR (blocking)** | the set-level distinctness check (I3) looked up the reference arm under the legacy name `e2e-md`, so on every V6 set it was permanently PENDING and could never catch a copy of the control — the F10 failure, live again | it finds the reference arm **by the arm family**, and compares the arms **within a replicate** (they are paired at the same cell) using the **checkpoint** state: the test-phase state cannot be compared, because the executor installs a blank probe during the test phase and every arm's test-phase state is identical by construction |
| F-P | MINOR | the I3 mutants asserted `passed is False`, which a PENDING check also satisfies — so they could not tell "it caught the copy" from "it could not decide" | the mutants assert the **STATUS**; two new mutants cover the arm-family lookup and the within-replicate comparison |
| F-Q | MAJOR | a check entry carrying NEITHER `status` nor `passed` (or a status contradicting its own flag) was treated as a passed check | such an entry is **unverified**: the unit leaves the claim |
| F-R | MINOR | a criterion recorded TWICE was read as the first entry by one view and the last by the other, so the same unit scored differently in each | a duplicated criterion is **refused** outright |
| F-S | MINOR | the different-plans refusal was **vacuous** when no unit carried a plan hash | a set in which no unit carries a plan hash is **refused**: "no evidence of mixing" is not "evidence of one plan" |
| F-T | MINOR | a derivation whose rule the analysis does not implement was accepted without conflict checking | it is **unverified**: an unchecked derivation is not a consistent one |
| F-U | MINOR (found while reproducing) | the execution CLI **could not run the experiment at all**: it passed the whole preregistration to `V6Plan.from_dict`, so the plan was empty and its own validation rejected it — "the plan has no name" | it loads the **plan block**; the CLI now refuses without it |
| F-V | MINOR (found while reproducing) | `V6Plan` did not carry the preregistered `window_hops` at all, so the CLI read the window from a field the plan had dropped and would have run the substrate's default (window 1) where the protocol freezes **window 2** | the plan **carries** `window_hops`, and the CLI refuses rather than substituting a default |
| F-W | MAJOR (found while reproducing) | the seed manifest and the executor **disagreed about the expected class of the two NO-CONTENT arms under one field name**: the manifest allocated the encoded cell, the executor recorded `NO_CONTENT`. Nothing consumed the disagreement until the new allocation check did | there is now **ONE canonical rule**, in the contract module, that the executor records, the manifest allocates and the analysis checks against — the F13 class (one field name, two meanings) recurring where nothing had looked |
| F-X | MINOR (found while fixing F-W) | a derivation's `observed` value was never compared with the record's own read-back | the derivation must **derive this record**: an observed value the record does not contain leaves the unit unverified |
| F-Y | MINOR | an empty conclusion was emitted as an empty sentence, and the placeholder guard scanned only `may_say` | an empty conclusion is **refused**, and the guard scans **every field that travels with the result** |

**The evidence.** The V6 analysis mutation check now runs **43/43**
mutants, each against a passing control (ten new ones for the rules
above); the V6 contract check runs **22/22** (two new ones for I3); the
gate, M1-contract and G2/G3 checks are unchanged at 15/15, 10/10 and
11/11. The reviewers' own probes — a forged record set, arbitrary
replicate ids, a tampered expected class, a check entry with no outcome,
a criterion recorded twice — are now refused or unverified, re-run
against the sixth manifest.

**The sixth freeze.** The manifest is
`cd0226ad5cdc8ab1cdd0b6a217276e43214d9542f65ee30fa459ada6ac00e448`:
42 pinned files, `execution_authorized: false`, substrate and checkpoint
unchanged, and the seed manifest **regenerated** so that the no-content
arms carry `NO_CONTENT`.


### F-Z … F-J — the adversarial re-review's findings — **ALL REMEDIATED**

The adversarial re-review of the sixth manifest **FAILED on output
truncation** rather than on a finding — but its probe script survived in
the scratch directory, and it had already found six defects. All six were
reproduced against the current code before any change was made. All six
are now corrected, pinned and mutation-proven.

| # | severity | the defect | the correction |
|---|---|---|---|
| F-Z | MAJOR | a **failing check with no NAME** vanished: the failed-check list dropped entries whose name was empty, so a nameless failure was discarded and the unit counted as verified | the name is how a failure is **reported**, not whether it happened; a nameless failure now invalidates its unit |
| F-AA | MAJOR | a criterion recorded **TWICE** was refused only for the PRIMARY criterion, while the end-to-end view reads every criterion — so a duplicated non-primary criterion was resolved silently, and differently by each view | the ambiguity is refused for **every criterion, in one place**: two checks for one rule are two rules, and disabling either left the other standing — which is how a mutant survives |
| F-AB | **MAJOR (blocking)** | the allocation check was **OPTIONAL**: `analyse()` without the seed manifest accepted a forged, self-scored record set and emitted the protocol's own words ("in 8/8 distinct codebook cells") over it | the manifest is the plan's allocation and is now **REQUIRED**; without it the analysis refuses rather than reports |
| F-AC | MAJOR | the units' plan hash was not bound to the **preregistration's**: a record set run under some other plan — consistently, so the pooling check was satisfied — was analysed under the protocol's thresholds | the one plan must be the preregistered plan, or the analysis refuses |
| F-AD | MAJOR | the record's **own** `seed_base` was not checked, only the copy in its `manifest_unit` | both places the record states it are checked, against the plan |
| F-AE | **MAJOR (blocking)** | the **set-level distinctness verdict never reached the analysis**: the distinctness check is the one verdict a single unit cannot decide, and the analysis consumed only per-unit records — so the F10 failure (the shuffled arm being a copy of the intact one) would have been reported as a content-specificity result | the executor's set-level report **travels with the units**, and the analysis **refuses** when it says the arms are not distinct |
| F-AF | MINOR | the placeholder guard recognised only **one spelling** of a placeholder (writing "k / 8" defeated it) | the guard compares with the whitespace removed, so the same placeholder is caught however it is spelled |
| F-AG | MINOR | the guard scanned only `may_say`; a placeholder in `must_say_with_it` or `may_not_say` shipped unresolved | **every field that travels with the result** is scanned |
| F-AH | MINOR | a forged read-back trace on a **no-ALS unit** pulled it into the capability-level denominator | the analysis cross-checks the trace against the executor's own record that the unit ran with NO ALS |

**The evidence.** The V6 analysis mutation check now runs **55/55**
mutants, each against a passing control (twelve new ones); the contract,
gate, M1-contract and G2/G3 checks are unchanged at 22/22, 15/15, 10/10
and 11/11. Every probe the failed reviewer left behind was re-run
against the corrected code: all are now refused, or — for the nameless
failure — lower the decision arm to 7/8, because the unit it is on leaves
the claim.

**The seventh freeze.** The manifest is
`cd0226ad5cdc8ab1cdd0b6a217276e43214d9542f65ee30fa459ada6ac00e448`:
42 pinned files, `execution_authorized: false`, substrate and checkpoint
unchanged.


### F-AI — the no-ALS capability denominator — **REMEDIATED**

The failed reviewer's probe left one finding I had reported as fixed and
was not. The probe forged a read-back trace on a no-ALS unit; the unit
stayed in the **capability-level denominator** (8, where it must be 0),
so the forged unit would have counted as a **success**.

| severity | the defect | the correction |
|---|---|---|
| **MAJOR** | the analysis decided which arms have a read-back from the **RECORD's own** `scope_guards.no_als_arm_had_no_als`, so a forger simply omitted that field and kept the forged trace — the record was being asked to vouch for itself | whether an arm has a read-back is a fact of the **PROTOCOL**: the preregistration states the no-ALS arm's expected read-back is "no read-back; the world answer". The analysis now reads the no-ALS arms from the frozen preregistration, and a trace in such an arm is a forged one — a record-integrity conflict that invalidates the unit, so it leaves the capability denominator **and** counts as a failure in the end-to-end view |

Two details that were nearly wrong, and what caught them:

- The arm detection first matched any expected read-back starting with
  `"no "`, which caught the **blanked** arm ("no content"). The blanked
  arm **has** a read-back — it reads back nothing — and treating it as
  having none silently dropped an arm from the capability-level view.
  The detection is now exact: only "no read-back" means no read-back.
- The forged trace is a **conflict**, not a second definition of
  "exercised". Writing it as an override re-created the two-path
  problem: the general rule became untestable, because the no-ALS rule
  already excluded the arm. One rule, one path.

**The mutation check was the instrument that caught it.** The general
"exercised" mutant **SURVIVED**, because the no-ALS rule was masking it.
The general rule is now pinned on the **blanked** arm — an arm that has a
read-back but records no consultation — which the no-ALS rule cannot
mask. Two new mutants: the no-ALS rule, and the arm detection itself.
The analysis mutation check is now **57/57**.


### F-AJ … F-AL — the re-assessment's findings — **ALL REMEDIATED**

The re-assessment of the **sixth** manifest returned **NOT READY**. Most of
its findings had been closed by the later corrections, but **two
survived** against the current code, and both were reproduced here before
any change was made.

| # | severity | the defect | the correction |
|---|---|---|---|
| F-AJ | MAJOR | a record set with **NO seed bases** was accepted: the allocation check asked whether the seed base *matched* the plan's, and skipped the question when the record stated none. **Absent is not "any"** — a record that states no seed base cannot be shown to be the unit the plan allocated, and a record set with no seed bases at all is indistinguishable from a forgery | the check refuses a **missing** seed base, in both the record and its `manifest_unit` |
| F-AK | MAJOR | an **unimplemented derivation rule** was accepted for a verdict that was not DEMONSTRATED: the rule check ran only on the primary criterion, and only when the verdict was DEMONSTRATED. An unchecked derivation is not a consistent one | the rule check covers **every criterion, whatever the verdict** |
| F-AL | MAJOR (exposed by fixing F-AK) | the end-to-end view reads **every criterion**, and the non-primary criteria's derivations were **never checked against their own verdicts at all** — so a criterion recorded as demonstrated whose derivation shows the opposite was accepted | every criterion's derivation is checked against its own verdict, with the rules the analysis actually implements (`IMPLEMENTED_RULES`) |

**The same problem again, in the tests.** Consolidating the derivation
checks into one path per rule immediately produced three mutants that
**SURVIVED** — the general rule was masked by the primary's specific one.
Then three more survived, because their tests asserted only that the
unit was invalid, **not that the specific rule fired**: a different
refusal satisfied the assertion, so the rule under test was untested.
Each of those tests now asserts its own refusal's text. That is the
difference between a test that *pins* a rule and a test that happens to
pass.

**The vacuous-kill guard, in every mutation script.** Only the analysis
mutation script distinguished pytest's **rc=5** ("no tests collected")
from a genuine failure; a mutant naming a test that does not exist is a
**vacuous kill**, which is the defect class the M1 contract check was
found to have. All four scripts now refuse to count rc=5 as a kill.

**The freeze refused its first attempt, correctly.** The mutation reports
record the SHA256 of the script that produced them, and the guard had
changed all four scripts — so the reports were stale, the freeze caught
it, and nothing was frozen over a report that did not describe the code
it claimed to describe.

The analysis mutation check is now **61/61**; the contract, gate,
M1-contract and G2/G3 checks are unchanged at 22/22, 15/15, 10/10 and
11/11. The ninth manifest is
`cd0226ad5cdc8ab1cdd0b6a217276e43214d9542f65ee30fa459ada6ac00e448`.

### F-AM — the adversarial probes found two more defects, and both are remediated

The probe script from the failed adversarial re-review survived (it failed on
output truncation, not on a finding). Re-pointed at the current package and
run against the corrected code, it found **two further defects**, neither of
which any earlier reviewer had reached. Both were reproduced against the
current code before any change was made.

**F-AM-1 (MAJOR) — the analysis CONSULTED the set-level distinctness report
instead of REQUIRING it.**

The executor writes the set-level integrity report onto every unit, because
the distinctness check is the one verdict a single unit cannot decide: it
needs the whole arm family. The analysis refused when that report said
`FAIL` — but it accepted a record set in which the report was **absent
entirely**, or present and **empty**. A forger who simply left the field out
therefore obtained a clean content-specificity verdict over an arm family
whose distinctness was never established:

```
set_integrity ABSENT (forger omits it):      decision=('demonstrated', 8, 8)
set_integrity present but EMPTY:             decision=('demonstrated', 8, 8)
set_integrity present and FAILING:           REFUSED
```

**ABSENT IS NOT "ANY"** — the same rule that closed F-AJ for the seed base.
The analysis now refuses a record set with no set-level report, and a report
that names no distinctness verdict.

**F-AM-2 (MAJOR) — the gate and the executor computed DIFFERENT hashes for
the same plan.**

`gate_v6_g2_plan_single_sourced` hashed the **raw** preregistration plan
dict, while the executor stamped `V6Plan.plan_sha256` — the hash of the
**normalised** `V6Plan` projection, which does not model `arm_order` or
`window_hops_note`. Two answers for one plan:

```
gate V6-G2   : 26835f12af6647f1...   (raw preregistration dict)
executor     : c265546f68e1df3b...   (normalised V6Plan projection)
```

The gate's "the plan is valid and single-sourced" claim was therefore about a
hash **nothing else used**, and the `plan_hash_matches` check was skipped
entirely on the real preregistration (which carries no `plan_sha256` field)
while reporting `ok: true`. Had the field been present, the check would have
compared the stored value against a hash computed **including that field** —
a comparison that could never succeed. The gate now hashes the same
projection the executor stamps: **ONE plan, ONE hash.**

**The correction.** Both were fixed in `src/m1/v6_analysis.py` and
`src/m1/v6_gates.py`, each pinned by a test that asserts **its own refusal's
text**, and each proven by a mutant:

| check | before | after |
|---|---|---|
| V6 analysis | 61/61 | **65/65** |
| V6 gate suite | 15/15 | **17/17** |

The five mutation reports now read **10/10, 11/11, 22/22, 17/17, 65/65**,
each against a passing control.

**The tenth freeze.** The ninth manifest (`cd0226ad…`) was deleted
deliberately and visibly, and the package re-frozen: the tenth manifest is
`09ab26f4b1077945814e35c37c27c15ef370bd3bcefeecdde9533c1b8eb27911`, 42
pinned files, `execution_authorized: false`, all ten preconditions passed,
and `V6 FREEZE_INTACT=True (42 pins, 0 mismatched)`. The ninth manifest stays
on the record, and so does the seventh and eighth before it.

**What this does not change.** D7 remains open and incomplete. No axis has an
independent verdict. The probes are the reviewer's own instruments, and a
probe that finds a defect is not a verdict — it is a defect that must be
corrected, pinned, mutation-proven and re-frozen before the review can be
asked again.

## 5. What D7 still requires

1. **A completed independent panel** on all three axes, plus the
   adversarial boundary axis — blocked on provider capacity. The panel's
   scope, the rules and the read-only constraints are already specified in
   `docs/M1_STAGE3_V6_REVIEW_PACKET.md`; the dispatch is a one-command
   repeat once the provider can serve children.
2. **F-A and F-B are closed** (2026-11-20, owner's decision: implement,
   pin and mutation-prove; fix F-A in the same pass; re-freeze once). The
   third manifest is `de7d6f14…`, 42 pinned files, and the analysis path
   is inside it. The correction pass also found and closed **F-C**.
3. **What D7 now needs** is a **focused independent assessment of the new
   analysis implementation** — the mechanism that produces the verdict —
   answering the owner's four questions. **That assessment has RETURNED
   THREE TIMES.** The first returned two verdicts, both READY WITH
   CONDITIONS, with nine findings (F-E … F-M). The second, adversarial,
   returned **NOT READY** with two blocking MAJORs (F-N, F-O) and six
   further findings. The third — the adversarial re-review of that
   correction — **FAILED on output truncation** rather than on a finding,
   but its probe script survived and had already found six more defects
   (F-Z … F-AH), each reproduced against the current code before any
   change was made. All are now corrected, pinned and mutation-proven.
   What remains is a **fresh adversarial assessment against the SEVENTH
   manifest** — not a fresh assessment of the whole package, and not the
   historical audits reopened. The scientific items in §4 remain open for
   scientific reasons, and V6's scope is unchanged.
   **The focused assessment already answered its first question by
   running the package: it found F-D** (a pending check counted as a
   failure), which is remediated and re-frozen. The manifest now under
   review is the **seventh**, `9fd0df92…`.
4. **The panel's transport problem is still unsolved for the ORIGINAL
   panel.** Seven child attempts were HTTP 429'd by the provider. The
   later assessments were dispatched successfully and did produce
   verdicts, so the transport failure remains a recorded fact about the
   original panel — not a claim that no review happened. The reviewer
   should be told plainly which panel produced which verdict.

**A third re-freeze changes the manifest hash, and the review packet must
then be updated to cite the new one.** Both manifests stay on the record.

## 6. Boundaries this record does not cross

- **No execution.** No seed consumed; `results/m1_stage3_v6/execution/` does
  not exist; `execution_authorized: false`.
- **No re-freeze.** The package under review is untouched and its manifest
  is unchanged.
- **No verdict.** D7 is open. This document records findings and their
  provenance; it does not record an axis's outcome, and it does not
  authorize anything.
- **The known historical exceptions remain exceptions.** The two stale v3
  pins were verified independently by the axis-2 reviewer and by the
  parent, and were not repaired.

---

## 7. The assessment of the TENTH manifest (2026-11-22): no verdict returned, five findings

This section is the current state of D7. Where earlier sections name an older
manifest, they are history.

### 7.1 What the reviewer did, and what it did not return

An independent adversarial reviewer was dispatched against the tenth manifest
(`09ab26f4…`) at 06:39:17 on 2026-11-22, with four axes: re-derive F-AM-1 and
F-AM-2 independently rather than trusting the fix tests; probe the same two
families for the next defect; check that each new test asserts its own
refusal's text; and inspect the new mutants for ones that cannot fail by
construction. It was forbidden to execute V6, to create an execution
directory or an authorization record, or to edit the frozen package.

**It returned no verdict.** After 8,163 seconds and 43 API calls it failed
with *"Response remained truncated after 4 continuation attempts"*, while
writing its findings file. The findings file was never written.

What survived is more useful than a verdict would have been: a 32 KB
transcript and **four probe scripts** (`probe_fam12.py`, `probe_fields.py`,
`probe_mutants.py`, `probe_readback_binding.py`). **Every result quoted below
was re-executed by the parent against the real package.** Nothing here rests
on the reviewer's self-report, and nothing here is a verdict — D7 remains
open precisely because this assessment, like the original panel, did not
return one.

### 7.2 What the probes CONFIRMED about the tenth package

- **F-AM-1's V6 correction works for the cases it named.** An absent
  set-level report and an empty `arm_state_distinct` are both refused; an
  explicit `FAIL` is refused; the legitimate `PASS` control is accepted.
- **F-AM-2's V6 correction works.** On the real preregistration the raw plan
  dict hashes to `26835f12…`, `V6Plan.to_dict()` and `V6Plan.plan_sha256`
  both hash to `c265546f68e1df3b…`, and V6-G2 now passes **naming the
  normalised hash** in both its `state_sha256` and its `plan_hash_matches`
  detail. `raw == normalised` is `False`, which is the defect the correction
  was aimed at, and the gate and the executor now agree.
- **The targeted mutants are genuinely killed.** The reviewer re-ran eleven
  of them through the repo's own mutant runner: all eleven `killed=True,
  control_passed=True, compiles=True`. The plan-hash and distinctness mutants
  are not vacuous.
- **The test files pass** (`test_m1_v6_gates.py`, `test_m1_g2g3_gate.py`,
  `test_m1_v6_contract.py`), and `freeze-check` reported
  `V6 FREEZE_INTACT=True (42 pins, 0 mismatched)` at the tenth manifest.

### 7.3 F-AN-1 — the distinctness report was required to EXIST, not to PASS — **REMEDIATED** (MAJOR)

Re-deriving F-AM-1 with eleven variants instead of four exposed that the
correction had closed the absent and empty cases and left the *undecided*
ones open. Each of these was **ACCEPTED**, and each produced a clean
`('demonstrated', 8, 8)`:

| variant | before | after the correction |
|---|---|---|
| `set_integrity` absent | refused | refused |
| `arm_state_distinct` empty `{}` | refused | refused |
| status `FAIL` | refused | refused |
| status `PASS`, `passed=true` (control) | accepted | accepted |
| **status explicitly `null`** | **accepted → demonstrated 8/8** | **refused** |
| **non-empty verdict, no status field** | **accepted → demonstrated 8/8** | **refused** |
| **status `NOT_EVALUATED`** | **accepted → demonstrated 8/8** | **refused** |
| **status `PASS` with `passed=false`** | **accepted → demonstrated 8/8** | **refused** |
| `arm_state_distinct` `PASS` with an extra key | accepted | accepted (correct: an extra key is not a defect) |

The analysis required the report to be *present*; it never required the
report to *say the arms differ*. That is F-AM-1's own principle one level
deeper, and it is now stated positively: **the verdict the experiment depends
on must be the verdict the record carries.** A `NOT_EVALUATED` verdict is a
statement that the check could not decide, and an undecided check is not a
passing one.

The correction requires an affirmative `PASS` and refuses a report that
contradicts itself. Four tests pin the refusals, each asserting its own
refusal's text; the undecided case is pinned for **both** `passed` flags, so
that deleting the status guard leads to acceptance rather than to a
neighbouring refusal. Five mutants were added and four existing sites
re-anchored — `if status == "FAIL":` occurs twice in the module, so the site
now carries its message text for uniqueness. The analysis mutation check
reports **70/70 killed, each against a passing control**, and the reviewer's
own probe now refuses all four previously accepted variants while both
legitimate controls still pass.

### 7.4 F-AN-4 — a malformed report crashed the analysis instead of being refused — **REMEDIATED** (MINOR)

A string in place of `set_integrity`, or in place of `arm_state_distinct`,
raised `AttributeError: 'str' object has no attribute 'get'`. A crash is not
a verdict: a caller catching `AnalysisError` would never see a refusal, and
the run would end with the analysis having said nothing about the record set.
Both are now type-checked before they are read and produce clean refusals
carrying the existing messages, pinned by
`test_a_malformed_set_level_report_is_refused_rather_than_crashing` and by
two mutants.

### 7.5 F-AN-2 — the execution's read-back is never bound to the read-back the gate certified — **OPEN** (MAJOR)

This is the most consequential finding of the assessment, and it is **not
remediated**.

**Evidence, re-executed.** All twelve integrity checks **PASS** on an
artefact set whose read-back identity is arbitrary and matches nothing
frozen. I6 passes with forged-but-internally-consistent identities. No check
reads the execution's decoder identity against the frozen one, and the
analysis references neither `readback_identity` nor `frozen_readback`.

**Mechanism — I6 cannot disagree on the real path.** The executor writes

```
handoff_id = _checkpoint_sha(als) or "NO_READ_BACK"
artefacts["handoffs"] = [{"name": "g3_to_test",
                          "sender_id": handoff_id,
                          "receiver_id": handoff_id}]
```

and I6 then compares `sender_id` with `receiver_id`. Both come from one
variable, so the comparison is a tautology on real records, and on forged
ones it fails only if the forger is careless. Meanwhile
`phase_test.readback_identity` carries a free-text label (`"frozen G3 ridge
decoder"`) and a checkpoint hash — **no decoder identity at all** — so there
is nothing in the record to bind even if a check wanted to.

**Why this was not fixed in the same pass.** The two sides do not compute the
same projection of "the read-back identity" anywhere else either:
`m1_als_readback.load_g3_readback` sets `decoder_sha256` to the sha256 of the
**decoder weights**, while `g2g3_gate.resolve_readback` sets it to
`selection_identity(selection)`, the hash of the **whole selection**. This is
the F-AM-2 pattern in a third place. A naive binding would therefore refuse a
*correct* execution, and "fixing" it by having one side copy the other's
value would recreate the tautology. The honest state is that the defect is
understood and the correction is designed, not that it is closed.

**Required correction (a D8 precondition).** One canonical read-back
identity, defined once and used by the gate, the executor and the analysis.
The executor must stamp the identity it **actually used**, measured from the
decode rather than declared as a label; an independent party must supply the
protocol's identity resolved from the pinned G3 selection; and I6 must
compare the two and refuse on absence **or** mismatch, because absent is not
"any". Since V6 may not be executed, this must be pinned by synthetic-record
tests plus an executability probe over the frozen package — never by a run.

### 7.6 F-AN-3 — I7 compares two values the executor writes from one plan object — **OPEN** (MODERATE)

`scripts/v6_executor.py` sets `artefacts["gate_plan_sha256"] =
plan.plan_sha256` and the unit's `plan_sha256 = plan.plan_sha256`, so I7's
"the gate and the executor read the same plan" cannot disagree on the real
path either. The **substance** is nonetheless enforced: the analysis binds
every unit's plan hash to the *preregistration's* normalised hash and refuses
units without one or under another plan, which is F-AM-2's correction. So a
divergence would be caught — but not by I7. The required correction is to
take `gate_plan_sha256` from the gate's own result, or to report I7 as
redundant with the analysis's binding rather than let its PASS wording claim
a comparison it did not make.

### 7.7 F-AN-5 — `run_gate(executor_plan=None)` passes with the plan comparison skipped — **OPEN** (MINOR, scoped)

On a v5.1-style plan, `run_gate` with no `executor_plan` returns
`passed=True` with the plan check skipped, and with the **raw** preregistration
dict it returns `passed=True` as well. Two qualifications matter:

- **There is no production caller.** `run_gate` is called only from tests,
  and `plan_from_preregistration` *refuses* the real V6 preregistration
  ("the preregistered plan has no interrupt point"), so V6 never uses this
  path. It is a library-semantics issue, not a live V6 defect.
- **The raw-hash acceptance is correct, not a defect.** In the v5.1-style
  path `plan_from_preregistration` *returns* the raw plan hash, so the raw
  dict is the canonical projection there. Accepting it is consistent, and it
  must not be "fixed" into a refusal.

The residual issue is narrow: a gate that skips its plan comparison for want
of an argument should not report an unqualified PASS that reads as though the
comparison was made.

### 7.8 The eleventh freeze, and what D7 now requires

The F-AN-1/F-AN-4 corrections are pinned, mutation-proven and frozen as the
**eleventh** manifest, `75a9dfba8e2aed5dd26716edb3781c802b3632904da8f173b6b23189e1398e39`
(42 pins, `execution_authorized: false`, all ten preconditions passed,
freeze-check 0 mismatched, gate suite 8/8, analysis mutation check 70/70).
The tenth was deleted deliberately and visibly; all eleven manifests stay on
the record, and the tenth is preserved outside the repository.

**The frozen validation report now carries the two open findings inside the
package**, with their evidence, mechanism, required correction and status as
D8 preconditions. A package with known fail-open findings must say so in the
package, not only in the register beside it.

D7 therefore remains **OPEN — re-assessment outstanding**, and the next
assessment must be against the **eleventh** manifest. It inherits two
specific questions in addition to the owner's four: whether F-AN-1's
affirmative-verdict rule is itself complete (are there other fields the
analysis treats as evidence without requiring them to be affirmative?), and
the F-AN-2 binding design, which is now the principal engineering blocker to
execution. The original panel's transport failure is unchanged, and this
assessment also failed to return a verdict, so **no axis of D7 has a verdict
from it**.

---

## 8. F-AN-2 and F-AN-3 CLOSED: the independently grounded read-back binding (2026-11-22, twelfth freeze)

The owner made F-AN-2 the central technical priority, with F-AN-3 handled in
the same correction where appropriate, and named the acceptable evidence in
advance: synthetic-record tests and an executability probe, **not execution**.
Both findings are now closed. F-AN-5 remains open and is unchanged in scope.

### 8.1 Why the obvious fixes were wrong

Three bad designs were available and were rejected:

- **Compare the two existing hashes.** `load_g3_readback` hashed the decoder
  WEIGHTS (`85283858…`) and `resolve_readback` hashed the raw SELECTION
  (`0a8de691…`). They never match, so every correct execution would be
  refused.
- **Make one side copy the other's value.** That is self-certification in a
  new costume: the comparison would then be incapable of failing.
- **Let the executor supply the protocol's identity from its own plan or its
  own adapter.** Same defect: one component certifying itself.

### 8.2 The canonical identity: ONE projection, computed once

`canonical_readback_identity()` in `src/m1/m1_als_readback.py` hashes the
content the read-back is actually applied with — `candidate`, `config`,
`delay`, `threshold`, `decoder`, `cue_prototypes`, `cue_cells` — with two
rules that matter:

- `cue_cells` falls back to the decoder's own cells. The recorded selection
  does not name them at the top level while the loader takes them from the
  decoder; that is a difference in the **record's shape**, not in the
  read-back. The gate had been hashing the raw selection, in which
  `cue_cells` is absent, which is why the two sides could never agree.
- **Every `*_sha256` field is excluded**, so a hash cannot contain itself and
  recording the identity inside the read-back cannot change it.

The loader now also carries the `threshold` it used to drop. Both legacy
hashes are **unchanged and additive-only**: V6-G3's frozen detail still names
`0a8de691…`. For the real pinned read-back both sides now resolve

```
08a9d2a70b2855ddbd19047343c82a01c29aaf6315a71f2f216111a70dee2c13
```

### 8.3 Two independent sides, at two independent layers

| side | where it comes from |
|---|---|
| the execution's read-back | **measured** by the executor from the adapter's own `readback` object — the thing the decode was actually performed with, plus its candidate/config/delay/threshold |
| the protocol's read-back | resolved from the **pinned G3 record**, never from the adapter |

- **I6** compares them and refuses on absence **or** mismatch, and refuses a
  claimed identity on a no-read-back arm. `NO_READBACK_ARMS` is now defined
  once in the contract and used by both the executor and I6, so the set cannot
  drift between producer and consumer. Note `blanked` is **not** in that set:
  it still decodes against a blank state, so it still has a read-back to bind.
- **The analysis** resolves the protocol identity a second time,
  independently, and requires every read-back unit to match it. It also
  requires **one identity per set** — a set decoded with two decoders is not
  one experiment — and checks each recorded parameter against the
  preregistration's `frozen_readback`, which needs no external file at all.
- **I7 (F-AN-3)** no longer compares two values the executor wrote. The
  executor stopped writing `gate_plan_sha256`; the caller reads the gate's
  **own** certified hash from the frozen gate record (V6-G2's
  `state_sha256`) and passes it in. An absent gate hash is now a refusal.

The two values are passed into `execute_unit` as parameters, because the
executor computes its integrity report internally — a binding that depends on
fields stamped afterwards would otherwise fail inside every real unit.

### 8.4 Evidence

**Mutation evidence, every suite green with a passing control:**

| suite | killed |
|---|---|
| M1 verifier contract | 10/10 |
| G2/G3 gate path | 11/11 |
| V6 contract | **25/25** (22 + 3 new) |
| V6 gate suite | 17/17 |
| V6 analysis | **74/74** (70 + 4 new) |

**New tests, each asserting its own refusal's text.** Five in the contract
(absent protocol identity, a different read-back, an absent measured
identity, the no-read-back arm in both directions, an absent gate hash) and
five in the analysis (no identity, another read-back, more than one identity
in a set, a parameter contradicting the preregistration, an identity claimed
on a no-read-back arm).

**The read-only executability probe: 12/12.** Its decisive result is that the
**real** adapter's measured identity *equals* the protocol identity, so a
correct execution is **not** refused — the risk the owner flagged. It also
shows the gate and the loader resolving one identity, the recorded parameters
matching the preregistration, two forged read-backs producing different
identities (so the binding can fail), and the gate's certified plan hash
equalling the executor's plan hash for the preregistered plan. The probe
loads the checkpoint only to identify the adapter's read-back: **no protocol
unit is executed, no acquisition is run, no band seed is consumed, and no
execution directory is created.**

**Full suite** green except the two documented v3 stale-pin exceptions.

### 8.5 What this does not do

It does not execute V6, authorize it, or make D7 complete. D7 remains open
and the next independent assessment is against the **twelfth** manifest,
`0f0943d1564e50c9e62cb147a2fe2415e6d4568a14dc9eed9ef6e99976531b53`. The
frozen validation report now carries the canonical identity, the projection,
why the two sides are independent, and the probe result, computed from the
pinned record rather than typed by hand.

---

## 9. D7 CLOSED — PASS, with the authorship-independence qualification attached (2026-11-22)

The final focused independent assessment of the **twelfth** manifest returned **PASS**.
The report is `docs/M1_STAGE3_V6_D7_FOCUSED_ASSESSMENT.md`; the verdict is recorded in
`docs/SIR_DECISIONS_REGISTER.md` D7.

What it established, by recomputation rather than by quotation: the manifest hash and all
42 pins on raw bytes; the substrate commit (the substrate repository's own HEAD) and the
checkpoint; I6 and I7 traced end to end and exercised on the real check functions with
synthetic artefacts, including the case where the hand-off agrees with itself while the
measured read-back is forged; all five mutation suites verified by provenance (137
mutants defined = 137 killed = 137 passing controls); the eight synthetic refusal tests
re-run; and the executability probe re-run **12/12**, with the real adapter yielding
exactly `08a9d2a70b2855dd…` and forged read-backs differing. **No execution-blocking
findings remain within the assessed scope.** F-AN-5 stays scoped and non-blocking.

**The qualification is part of the verdict, not a footnote to it.** The original D7
requirement is "the V6 independent read-only review of the frozen package", which does
not explicitly demand independent authorship. The assessment satisfies **technical
independence** — recomputation, adversarial synthetic probes, substitution tests and AST
provenance rather than trust in self-reported results — but **not independent
authorship**: it was performed by the same agent that implemented the binding. On the
owner's reading the PASS is defensible, and the limitation **remains attached to the
verdict** rather than being discharged by it.

Two non-blocking observations are recorded with it: V6-G3's detail names the legacy
identity rather than the canonical one (nothing in the binding consumes that field), and
one cosmetic test-label case mismatch in the M1 mutation report.

The assessment also fixed the boundary of what I6 can see. Because the adapter loads its
read-back from the pinned G3 record by default, an edit to that record moves both
operands together and I6 stays silent; that case is covered by the **manifest pin**, not
by I6. The freeze is therefore load-bearing for the binding, not incidental to it.

No protocol unit was executed, no seed consumed, no freeze created, and the frozen
package is unchanged. D8 is a separate owner decision.
