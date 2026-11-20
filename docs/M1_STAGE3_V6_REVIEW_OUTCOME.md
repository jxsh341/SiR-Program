# D7 — the independent review: outcome so far

**Status: D7 is INCOMPLETE. No axis has an independent verdict, and nothing
here authorizes execution.**

The independent panel could not be run to completion: every child dispatch
was killed by the model provider's rate limiter. What follows is what was
actually recovered, with every claim's provenance stated, plus the audit of
the project's historical review findings that was run alongside it.

**The package under review is unchanged.** Manifest
`bd5fc52924711f18d27630609ca91b59064669b0cde2b2c906d3dda0852fcfa2`;
`execution_authorized: false`; no seed consumed; no execution directory.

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

### F-A — the frozen validation report states a stale mutation count

| | |
|---|---|
| severity | **MINOR** — does not block authorization |
| where | `scripts/stage3_freeze_v6.py:560` |
| what | the freeze writes a hardcoded `"v6_gate_suite": "14/14 mutants killed"` into the validation report, but the check now reports **15/15** — one extra mutant was added for the seed-band range branch |
| consequence | the pinned evidence block *understates* the gate suite's mutation coverage by one mutant. The freeze's own precondition checks the **gate suite (8/8 gates)**, not the mutant count, so the freeze's validity is unaffected and the error is conservative, not overstating |
| fix | update the string and re-freeze — see §5 |

### F-B — the protocol's analysis step is specified but not implemented

| | |
|---|---|
| severity | **MAJOR — blocks D8 (authorization)** |
| where | the package as a whole: no analysis module among the 30 pinned files, and no V6 analysis script in `scripts/` |
| what | the protocol's requirements (item 8, *Analysis and reporting*) and design (§7, *Endpoints and the analysis*) specify the analysis in detail: the **two views** (capability-level and end-to-end), the **invalid-unit rule** (a unit that failed a check leaves the claim and counts as a failure), the confusion matrix scored over the **executed** set with the **population** denominators, and the expected-class field having one name and one representation. The preregistration's `decision_rule` is fully specified with verified numbers (`p(8/8)=6.78e-10`, `p(6/8)=3.28e-6`, `p(5/8)=8.66e-5`, `p(4/8)=0.00144`, `p(3/8)=0.0155`, `p(2/8)=0.107`; Wilson 8/8 `[0.676, 1.0]`, 3/8 `[0.137, 0.694]`). **Nothing in the package applies that rule to the 32 unit records.** `src/m1/v6_gates.py:299–303` checks only that the rule's *keys* are present. The nearest machinery — `wilson_interval` at `src/m1/verifier_contract.py:553`, used by `scripts/m1_repeatability.py` — belongs to the M1 harness and is not wired to V6's rule |
| consequence | the experiment can be executed and the per-unit data written, but the **verdict** — the only thing that matters scientifically — would be computed by hand, or by code written after the data exists. A hand-applied rule at the decision step is the one place where post-hoc drift can enter a frozen protocol |
| precedent | this project has already been bitten by exactly this class of defect. **F13** (G2/G3): the package wrote `expected_class` while the analysis read `expected`, so the expected-class gate was *dead*. In V6 the field names agree where code exists (`scripts/v6_executor.py:504` writes it, `src/m1/v6_contract.py:709` reads it), so F13's specific defect is absent — but the scorer that would have consumed them does not exist, which is the same class of gap one level up |
| what it needs | an implemented, pinned and mutation-proven analysis path: per-unit records → counts, invalid-unit handling, both views, the confusion matrix with both denominators, the exact one-sided binomial p-values, the Wilson intervals, the three-branch verdict, and the conclusions block's `may_say` / `must_say_with_it` / `may_not_say` mapping — written and pinned **before** execution is authorized |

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

## 5. What D7 still requires

1. **A completed independent panel** on all three axes, plus the
   adversarial boundary axis — blocked on provider capacity. The panel's
   scope, the rules and the read-only constraints are already specified in
   `docs/M1_STAGE3_V6_REVIEW_PACKET.md`; the dispatch is a one-command
   repeat once the provider can serve children.
2. **A decision on F-B.** It is the one finding that blocks authorization:
   the protocol's analysis step is specified in prose and numbers but
   implemented nowhere. The owner's options are (a) implement, pin and
   mutation-prove the analysis path, then re-freeze, then review; or (b)
   record a deliberate decision to authorize execution with the verdict
   computed outside the frozen package, with that limitation stated in
   every conclusion. Option (a) is what this project's own history argues
   for: F13 was exactly this failure, and it was invisible to every hash
   check.
3. **A decision on F-A.** Fixing the hardcoded count means a third
   freeze — the same visible delete-and-re-freeze sequence as the second
   one (commit `f193185`). It should be done in the same pass as F-B if
   F-B is remediated, so the package is frozen once more rather than twice.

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
