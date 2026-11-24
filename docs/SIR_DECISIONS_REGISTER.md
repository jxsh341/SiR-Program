# SiR decisions register

**Purpose.** Four decisions are open. They are kept separate deliberately:
each has its own evidence, its own owner, and its own consequences, and
approving one is not approval of the others.

**Date opened:** 2026-11-20. **Status of each decision is stated below.
None of them is closed.**

---

## D1 — V5.1 reporting scope

**Question.** How should the historical v5.1 experiment be reported, given
that its A4 specificity control never ran and its acquisition phase never
encoded?

**Recommendation.** Retain the historical results in full, and narrow the
scientific conclusions explicitly: report what was measured, and withdraw
or mark unestablished the interpretations that the unexecuted control and
the failed acquisition phase do not support. The narrowing is written out
in `docs/M1_STAGE3_V51_CLAIM_NARROWING.md` — R1–R8 (reportable), W1–W6
(withdrawn or qualified), N1–N4 (the narrower claims that remain).

**What is being decided.** The *interpretation* of the historical
experiment. Nothing in the frozen package changes: the freeze is intact,
all 94 pins match, the historical execution is not reopened, and the
recorded results are untouched.

**Owner.** The programme owner.

**Status.** **CONFIRMED (2026-11-20).** The independent review states: *"I agree with the scope in M1_STAGE3_V51_CLAIM_NARROWING.md ... My position: confirm D1 as written."* The narrowing is adopted as written; the historical observations are retained and the unsupported causal interpretations are withdrawn.

---

## D2 — `window_hops=2` as the M1 learning candidate configuration

**Question.** Does the cue-gated leg-2 arm become the M1 candidate
configuration for the learning capability, with leg-1 retained as the
control?

**Recommendation.** Yes. The decision record is
`docs/M1_WINDOW_HOPS_2_PROTOCOL_DECISION.md`, with the evidence, the
rejected alternatives and the boundaries stated in full.

**Evidence, complete.** The full 16-cell window grid has been run under the
settled verifier contract: the five non-learning capabilities **16/16**;
learning **0/8** in the control and **8/8** in the arm; end-to-end task
success **0/8** control and **8/8** arm (Wilson 95% [0.280, 0.720]); **0
limit violations, 0 not-evaluated capabilities, 0 runs with a missing
prerequisite**; every cell's learning capability acquired the association
and every continuity and coordination capability reused it. The readouts
reproduce the committed values exactly. Artefact:
`results/m1_repeatability_contract_grid/repeatability-real-window-aggregate.json`.

**What is being decided.** The candidate configuration. It changes no
frozen artefact, no API version (`1.1.0`) and no historical result. The
next protocol version still requires its own preregistration, freeze,
independent review and execution authorization before any acceptance claim
rests on it.

**Owner.** The programme owner — the decision document's countersignature
line is deliberately unsigned.

**The independent review supports adoption** (2026-11-20): *"I support adopting window_hops=2 as the M1 learning candidate, retaining window 1 as the control. However, this remains your countersignature and protocol decision. My recommendation is not authorization to alter the harness or frozen evidence."* That boundary is respected: **no harness code and no frozen evidence was changed**, and the substrate's default window remains leg-1.

**Status.** Open — **unsigned**. The review's support is recorded; the countersignature is the owner's. Until it is signed, the candidate
configuration used by the M1 harness remains leg-1 and the arm is a
demonstration arm, which is how every number above was obtained. The grid
crosses both windows, so it is the evidence package whichever way the
decision goes.

**Note on the sample size.** Eight successes in the arm is a small sample,
and the Wilson interval [0.280, 0.720] is correspondingly broad. The
contrast between the arms is the finding; the interval bounds the arm's
rate, not the contrast. Formal M1 acceptance and Level 2 remain separate
decisions.

---

## D3 — the next protocol version's scope

**Question.** What must the next protocol version fix before it is
preregistered and frozen?

**Recommendation.** Incorporate, in this order (the audit's §6 list):

| # | Item | Why |
|---|---|---|
| 1 | **0a — a real donor manipulation**: construct and verify the donor state, **fail closed** if it cannot be applied, and add an endpoint requiring `applied == requested` | The v5.1 A4 control was a duplicate arm; the experiment could not distinguish content-specificity from "always answers the true cell" |
| 2 | **0b — a genuine acquisition phase**: give it enough budget to reach the resource, and record the acquisition facts as *observed* events, not declared configuration | The v5.1 acquisition phase never encoded, so the anti-circularity premise was never demonstrated |
| 3 | **0c — one canonical expected-class field**: a single key and representation throughout G2/G3, asserted non-empty before scoring | The expected-class gate was dead code and every G3 outcome collapsed to PREDICTIVE-INCONCLUSIVE |
| 4 | **F9 — the G3→G7 hand-off**: verify that the decoder G3 selected is the decoder G7 actually used | The gate that certifies "the same production pathway" has, in recorded runs, not checked the decoder it claims to check |
| 5 | **State identity in gate results**: every gate's evidence identifies the exact substrate state it evaluated | A gate verdict that cannot name its state cannot be audited |
| 6 | **The G7 plan must be the executor's plan**, and the G7 `GateResult` fields must match G1–G6 | G7 currently validates a configuration the executor never runs, and is the only gate whose `evidence` is a string |

**Also required:** the next protocol's integrity evidence must check that
the acquisition *happened*, that the manipulation *was applied*, that the
gate *used the state it claims to use*, and that the verdict's state is
identifiable — not only that the files were unchanged. The v5.1 package
passed every integrity check it carried; the defects were in whether it
executed the scientific design, which nothing was checking.

**Owner.** The programme owner (scope), then the protocol authors.

**Status.** **APPROVED (2026-11-20).** The independent review confirms the four production-observability requirements and the twelve integrity checks, and specifically supports the distinctness check in P2: *"F10 demonstrated why checking that a manipulation was requested is insufficient; the experiment must establish that the resulting state is genuinely different."* It also confirms the requirements-only boundary: *"Don't turn the requirements document into a prematurely frozen protocol."* That boundary is preserved — `docs/M1_STAGE3_V6_PROTOCOL_REQUIREMENTS.md` remains requirements, and the protocol design is a separate document (`docs/M1_STAGE3_V6_PROTOCOL_DESIGN.md`), not a frozen or preregistered protocol.

---

## D4 — the mutant ledger and the provenance reconciliation

**Question.** Can the new protocol's integrity evidence be treated as
complete yet?

**Recommendation.** No, until both are closed.

**D4a — ledger mutant 3. CLOSED (2026-11-20).** The G2/G3 mutation ledger
attributed mutant 3 (`aggregate_readmitted`) to
`test_package_split_is_byte_identical_on_regeneration`. A control run showed
that this test fails in **every non-faithful scratch copy**, with or without
a mutation, because the package build scans `results/` for measurement
artefacts the copy does not carry — so the attribution could not be
distinguished from a copy artefact. Mutant 3 was therefore re-run against a
**faithful** tree (the scratch tree's `results/` and `data/` junctioned to
the originals, so the package build regenerates exactly the split on disk):
the **control passes 115/115** and mutant 3 **fails exactly
`test_package_split_is_byte_identical_on_regeneration`** (1 failed, 114
passed). The original attribution was **correct**; what could not separate
it from the artefact was the *method*. The method is now: a faithful tree
plus a control run, with every mutant's evidence being the difference from
the control. The ledger records this.

**D4b — provenance.** **CLOSED (2026-11-20).** The review asked that the
five uncommitted pinned files be reconciled before another freeze, and that
neither version be silently treated as authoritative. The investigation
found the situation was not a choice between two versions: git HEAD
predated the **entire** v5/v5.1 package. Of the 94 files the v5.1 manifest
pins, 52 were modified-or-untracked and only 42 were tracked and unchanged;
across all five stage-3 manifests (138 distinct pinned files), 80 were
outside git. The working tree was therefore the **only** copy of the code
the manifests pin, and necessarily authoritative for it — the ambiguity was
"one version and a git history that did not contain it".

The reconciliation is now made: commits `7759fcd` and `26ef06b` put every
pinned file into git at the exact content its manifest hashes, across the
v5.1, v3, v4 and v5 packages. This changed **nothing** in the working tree.
Verified after the commits: the v5.1 freeze still matches all 94 pins, the
safeguards pass, 10/10 contract mutants are killed, and the full suite is
unchanged (only the two known pre-existing v3 preflight failures). The
consequence the review anticipated — a preregistration binding to
`git rev-parse HEAD` and recording a commit that does not contain the code
it freezes — can no longer occur.

`results/` remains gitignored by design: the artefacts live outside git and
the manifests are the file-level hash record that stands in for them.

**Owner.** The programme owner for D4a and D4b; both are now closed.

**The G2/G3 production-path remediation (2026-11-20).** The three defects — F9's hand-off substitution, F12's swapped result fields and the gate's plan divergence — live in files the v5.1 freeze pins, so the remediation is the corrected SUCCESSOR (`src/m1/g2g3_gate.py`), built on the V6 contract: one verification architecture, the frozen package unchanged. The engineering work consumed no seed, ran no experiment, and froze and authorized nothing.

**The 18 deliberately untracked files.** The review accepts the closure *"provided they remain outside the authoritative protocol and evidence package"*. That is the condition, and it is now explicit: the 18 files (the exploratory prototype outputs `prototypes/results/pyg_*.json`, the scratch probe `_probe_horizon.py`, and the `audit/` working directory) are **not pinned by any stage-3 freeze manifest**, are **not read by any gate, freeze, pre-flight or analysis path**, and are **not referenced by the V5.1 claim narrowing**. They are exploratory outputs and working files, outside the authoritative package by construction. The next protocol's package must contain the authoritative record — that is requirement I12's territory and is stated in the V6 design.

**Status.** D4a open (mutant 3 to be re-run). D4b **closed**.

---

## D5 — the V6 scientific specification

**Status.** **SETTLED (2026-11-20).** The owner answered all four forks:
**F1** the content question (does the read-back report the content that is
in the ALS, or the content that was in the world?); **F2** the four-arm
family (`intact`, `shuffled`, `blanked`, `no-als`); **F3**
`window_hops=2`, n = 8 per arm; **F4** the decision rule and the
conclusion vocabulary as drafted.

The preregistration is written and the gate suite passes 8/8. Two things
changed the design's implementation of the owner's answer, and both were
measured rather than assumed: the ALS's read-back is **deterministic**
given (cell, delay, budget), so the replicate unit is the **codebook
cell** rather than the seed; and the donor assignment was verified against
the real substrate (8/8 donors decode to their own cell) before it was
fixed.

**What the brief does.** `docs/M1_STAGE3_V6_SCIENTIFIC_DECISION_BRIEF.md`
sets out each of the six decisions as a question, states the options,
gives the measured evidence that bears on each, and says what each choice
would license and what it would not. It is the material for the owner's
decision, not a decision: it allocates no seed, runs no experiment, and
freezes nothing.

**The four forks only the owner can settle.**

* **F1 — the primary question.** The content question — *does the
  read-back report the content that is in the ALS, or the content that
  was in the world?* (recommended, and directly measurable at a 1/14
  chance rate) — or the task-level question, or both with the content
  question primary.
* **F2 — the arm family.** The recommended four (`intact`, `shuffled`,
  `blanked`, `no-als`), each arm a distinct control role, or the v5.1
  family of seven with the task-level endpoints retained at a smaller n.
* **F3 — V6's `window_hops` and n per arm.** `window_hops=2` — which
  depends on D2 being resolved, since window 2 is the configuration in
  which the M1 grid demonstrated learning — or `window_hops=1`, the
  substrate's default, which is what V6 must preregister if D2 stays
  unsigned. n = 8 per arm is recommended.
* **F4 — the decision rule and the conclusion vocabulary.** The three-way
  rule (≥ 6/8 and p < 0.01 → demonstrated; ≤ 2/8 → not demonstrated;
  3–5/8 → inconclusive), with the exact binomial and the Wilson interval
  always reported, and the permitted conclusions of each branch — accepted
  as drafted in §5–§6 of the brief, or amended.

**What happens once these are settled.** The brief's §1–§6 become the
preregistration's scientific sections, §7 becomes its constraints
section, the V6 gate suite is written against that preregistration, and
the run's permitted conclusions are fixed before it happens.

**What this decision does not do.** It does not countersign D2, does not
change the M1 harness or the substrate's default, and does not authorize
anything.

## D6 — the V6 freeze

**Status.** Done (2026-11-20), and re-frozen twelve times. `results/m1_stage3_v6/FROZEN_PROTOCOL_MANIFEST.json`,
with the seed manifest and the validation report beside it. The current manifest is the **twelfth**, `0f0943d1…`; the eleventh (`75a9dfba…`) was deleted deliberately and visibly after F-AN-2 and F-AN-3 were closed. The read-back binding is now independently grounded: `canonical_readback_identity()` computes ONE identity over the content the read-back is applied with, the executor MEASURES the identity of the read-back its adapter actually used, the protocol's identity is resolved independently from the pinned G3 record, and the analysis resolves it a second time and requires every read-back unit to match it. I7's gate hash now comes from the gate's own frozen result rather than from the executor. All five mutation suites are green (10/10, 11/11, 25/25, 17/17, 74/74) and the read-only executability probe passes 12/12, including the real adapter's measured identity equalling the protocol identity. `open_findings_blocking_execution` is empty; F-AN-5 remains open and is not a V6 blocker.

**What the freeze pins.** 30 files of this repository by content hash;
the substrate repository's four files by content hash, with its commit
recorded as metadata; and the delivered ALS checkpoint by its frozen hash.
The manifest records the git commit the package corresponds to.

**The ten preconditions it passed.** The V6 gate suite passes 8/8 and its
own results are uniform; the preregistration carries
`execution_authorized: false`; the tracked document binds the
preregistration's hash; the v5.1 package is intact (94 pins); no V6
execution has been run; no V6 authorization record exists; the substrate's
files match the hashes the preregistration declared; the checkpoint matches
its frozen hash; every pinned file is pinned by git or by a predecessor's
freeze manifest; and every pinned file's content equals what git has
recorded.

**Two errors the freeze caught, before anything was frozen.** The draft
seed band was 9,000,000 — the M1 `definition` grid's band start — and the
draft exclusions treated band starts as band ends; the band is now
10,500,000 and the exclusions state band ranges. And the seed script's
import path broke when it ran from `scripts/`.

**The re-freeze.** The first freeze was deleted deliberately and visibly,
because the frozen package could not execute its own preregistered
experiment: the preregistered arms did not exist in the executor, the CLI
ignored the seed manifest's per-replicate cells and seed bases, the
preregistered window was never passed, and the arm order was not
randomised. The gaps were found by running the package against the
preregistration — the review's first axis — not by reading it. The
correction, the readiness tests that answer the axis mechanically, and the
deletion are all in git, and the review packet records both manifests.

**What the freeze does not do.** It does not authorize anything. The
manifest carries `execution_authorized: false` and the note that this flag
is never to be flipped: the authority lives in a separate external record
bound to these hashes, and the execution CLI refuses to run without it. A
frozen package is not re-frozen — the script verifies an existing manifest
and refuses to rewrite it.

## Known historical exceptions — not open V6 defects

Two tests in the full suite fail: `test_preflight_v3_passes_on_frozen_package`
and `test_run_matrix_v3_dispatch_fail_closed`, both in
`tests/test_m1_stage3_v3_preflight.py`. They fail because the **v3-era
frozen package's content pins are stale** (`src/m1/real_icarus.py` is
pinned at `1bcec356c247…` but is now `a312a4437054…`; the preflight test
file is pinned at `f076ccf02f7c…` but is now `cd411d32302e…`).

**These are pre-existing and are recorded as known historical exceptions,
not as unresolved V6 defects.** The evidence: both mismatches existed at
the pre-round commit `1cabafa` (the two files already hashed to the values
reported today); neither file was modified by the commit that produced the
frozen V6 package (`503c8ff`, nine files); the V6 freeze (30 pins), the
V5.1 freeze (94 pins) and the safeguard consistency check all pass with
these failures present; and the v3 package is a superseded protocol stage.

**They were deliberately left alone.** Refreshing the stale pins or
editing the v3 preflight would have edited a superseded protocol's
integrity record to make a test pass, destroying the provenance the
exception rests on. The untracked historical artefacts (`audit/`,
`prototypes/results/pyg_*`, `_probe_horizon.py`) were left untouched too.

## Summary

| ID | Decision | Status |
|---|---|---|
| D1 | V5.1 reporting scope (narrow the conclusions) | **CONFIRMED** — adopted as written |
| D2 | `window_hops=2` as the M1 learning candidate | Open — **unsigned** (the review supports adoption; the countersignature is the owner's; no harness or evidence changed) |
| D3 | The next protocol version's scope | **APPROVED** — requirements-only boundary preserved; protocol design is a separate document; **the implementation is done** (the contract, the production execution path, I1–I12 and their mutation check — 20/20 killed against passing controls) |
| D4a | Ledger mutant 3 to be re-run against a faithful tree | **Closed** — CAUGHT on a faithful tree (control 115/115) |
| D4b | Provenance reconciliation | **Closed** — `7759fcd`, `26ef06b`; freeze intact, safeguards PASS |
| D5 | The V6 **scientific** specification: the hypotheses, the arms and controls, the acquisition and manipulation conditions, the outcome measures and thresholds, the statistical decision criteria, and the conclusion mapping | **SETTLED (2026-11-20)** — the four forks answered; the preregistration is written and the gate suite passes 8/8 |
| D6 | The V6 **freeze** — making the exact scientific package immutable | **DONE, then RE-FROZEN ELEVEN TIMES (2026-11-20 → 2026-11-22)** — the first freeze was deleted (commit `f193185`) because the package could not execute its own preregistered experiment; the second was deleted (commit `8a07146`) because the package could not complete its own declared procedure (the analysis step was specified but implemented nowhere, and the validation report carried a stale count); the third because a pending check was counted as a failure; the fourth because the focused assessment found the analysis could not be validated against the plan and the set-level distinctness check was dead for V6's arm family; the fifth because the re-assessment found that and two further defects — the execution CLI could not run the experiment at all, and the manifest and the executor disagreed about the expected class of the two NO-CONTENT arms. The sixth because the adversarial re-review found six further defects — a nameless failing check vanished, a duplicated non-primary criterion was accepted silently, the allocation check was optional, the units' plan hash was not bound to the preregistration's, the record's own seed base was not checked, and the set-level distinctness verdict never reached the analysis. The seventh because the failed reviewer's probe left one finding I had reported as fixed and was not: the analysis read which arms have a read-back from the **record's own scope guard**, so a forged read-back trace on a no-ALS unit entered the capability-level denominator as a success. The eighth because the no-ALS capability denominator read which arms have a read-back from the **record's own scope guard**. The ninth because the re-assessment of the sixth manifest returned **NOT READY** and two of its findings survived: a record set with **no seed bases** was accepted, and an **unimplemented derivation rule** was accepted for a verdict that was not DEMONSTRATED — which exposed that the non-primary criteria's derivations were never checked against their own verdicts. All four mutation scripts also gained the **vacuous-kill guard** (pytest's rc=5). The tenth because the surviving adversarial probes found two further defects after the ninth: **F-AM-1**, the analysis consulted the set-level distinctness report instead of requiring it, and **F-AM-2**, the gate and the executor hashed different representations of the plan. The twelfth because the owner made F-AN-2 the central priority and it is now CLOSED, with F-AN-3: the read-back binding is independently grounded rather than self-certifying (one canonical identity, the executor's identity MEASURED from the adapter it used, the protocol's identity resolved independently from the pinned G3 record, and the analysis resolving it a second time). **The twelfth freeze is current: manifest sha256 `0f0943d1564e50c9e62cb147a2fe2415e6d4568a14dc9eed9ef6e99976531b53`, 42 pinned files**, 10/10 preconditions passed, gate suite **8/8**, mutation suites **10/10, 11/11, 25/25, 17/17, 74/74** each against a passing control, `freeze-check` reporting **0 mismatched**, `execution_authorized: false`. The frozen validation report now carries the canonical read-back identity `08a9d2a70b2855dd…` and the 12/12 read-only executability probe, and `open_findings_blocking_execution` is **empty**. All twelve manifests stay on the record |
| D7 | The V6 **independent read-only review** of the frozen package | **CLOSED — PASS (2026-11-22), with the authorship-independence qualification attached** — the review packet is `docs/M1_STAGE3_V6_REVIEW_PACKET.md`; the independent panel was transport-blocked (7 child attempts, all HTTP 429 from the provider), so **no axis has a verdict**. The findings it produced are recorded in `docs/M1_STAGE3_V6_REVIEW_OUTCOME.md`: F-A (stale count) and F-B (no analysis path) are **REMEDIATED**, and the correction pass found and closed **F-C** (a vacuous kill in the M1 contract check). The correction pass then found **F-D** (the analysis counted a PENDING check as a failure, so on the real records it would have reported a null result for any experiment) — also remediated. **The focused assessment of the analysis implementation has now returned TWICE, and the second returned NOT READY.** The first (READY WITH CONDITIONS) produced nine findings (F-E … F-M), all remediated; the second, adversarial (NOT READY) produced two blocking MAJORs — **F-N**, the analysis never validated the record set against the frozen plan, and **F-O**, the set-level distinctness check was dead for V6's arm family and could never catch a copy of the control — plus six further findings, all now remediated, pinned and mutation-proven. Reproducing those two exposed two defects no reviewer could reach: the **execution CLI could not run the experiment at all** (it loaded the whole preregistration as the plan, and the plan dropped the preregistered `window_hops`), and the **seed manifest and the executor disagreed about the expected class of the two NO-CONTENT arms under one field name**. **The adversarial re-review of that sixth manifest FAILED on output truncation** rather than on a finding — but its probe script survived and had already found six more defects (a nameless failing check vanished; a duplicated non-primary criterion was accepted silently; the allocation check was optional; the units' plan hash was not bound to the preregistration's; the record's own seed base was not checked; and the set-level distinctness verdict never reached the analysis), plus two further gaps the same probes exposed (a placeholder recognised under only one spelling and scanned in only one field, and a forged read-back trace on a no-ALS unit). All eight are remediated, pinned and mutation-proven. The adversarial probes have since found two further defects — **F-AM-1**, the analysis CONSULTED the set-level distinctness report instead of REQUIRING it (a forger could omit the field entirely and obtain a content-specificity verdict over an arm family whose distinctness was never established), and **F-AM-2**, the gate hashed the RAW preregistration plan while the executor stamped the NORMALISED V6Plan projection — two answers for one plan, so the gate's "single-sourced" claim was about a hash nothing else used. Both are remediated, pinned, mutation-proven (analysis **65/65**, gate suite **17/17**) and re-frozen as the **tenth** manifest (`09ab26f4…`). **The assessment of the TENTH manifest was dispatched on 2026-11-22 and returned NO VERDICT** (8,163 s, 43 API calls, output truncation after four continuation attempts) — but its four probe scripts and transcript survived, and every result quoted was re-executed by the parent rather than taken from the reviewer's self-report. They confirmed both F-AM corrections (V6-G2 now names the normalised hash `c265546f68e1df3b…`) and eleven targeted mutants, and produced five further findings: **F-AN-1** (MAJOR, **remediated** — the distinctness report was required to EXIST, not to PASS: null, missing, NOT_EVALUATED and self-contradictory verdicts were each accepted, each yielding `demonstrated 8/8`), **F-AN-4** (MINOR, **remediated** — a malformed report crashed with AttributeError instead of refusing), **F-AN-2** (MAJOR, **OPEN** — the execution's read-back is never bound to the read-back the gate certified; I6 compares two fields the executor writes from one variable, and `load_g3_readback` hashes the decoder weights while `resolve_readback` hashes the whole selection, so a naive binding would refuse a correct execution), **F-AN-3** (MODERATE, **OPEN** — I7 compares two values the executor writes from one plan object, though the analysis's plan-hash binding enforces the substance) and **F-AN-5** (MINOR, **OPEN**, scoped — `run_gate(executor_plan=None)` passes with the plan comparison skipped; no production caller, and the v5.1 raw-hash acceptance is correct by construction and must not be 'fixed'). The F-AN-1/F-AN-4 corrections are pinned by four tests and five new mutants and frozen as the **ELEVENTH** manifest (`75a9dfba8e2aed5dd26716edb3781c802b3632904da8f173b6b23189e1398e39`), analysis mutation check **70/70** against passing controls. **F-AN-2 and F-AN-3 were then CLOSED on the owner's instruction** (one canonical read-back identity, two independent sides, and the gate's own plan hash for I7), with five contract tests, five analysis tests, seven new mutants, all five suites green (10/10, 11/11, 25/25, 17/17, 74/74) and a 12/12 read-only executability probe. **D7 IS NOW CLOSED — PASS (2026-11-22), against the TWELFTH manifest `0f0943d1564e50c9e62cb147a2fe2415e6d4568a14dc9eed9ef6e99976531b53`.** The final focused assessment (`docs/M1_STAGE3_V6_D7_FOCUSED_ASSESSMENT.md`) recomputed the manifest and all 42 pins on raw bytes, verified the substrate commit (the substrate repository's own HEAD) and the checkpoint, traced I6 and I7 end to end and exercised both on the real check functions with synthetic artefacts, verified all five mutation suites by provenance (137 mutants defined = 137 killed = 137 passing controls, every target test present), re-ran the eight synthetic refusal tests and re-ran the executability probe **12/12** — the real adapter yields exactly `08a9d2a70b2855dd…` while forged read-backs differ. **No execution-blocking findings identified.** F-AN-5 remains scoped and non-blocking. Two non-blocking observations: V6-G3's detail names the legacy identity rather than the canonical one (nothing in the binding consumes it), and one cosmetic test-label case mismatch in the M1 report. **QUALIFICATION PRESERVED:** the original D7 requirement reads 'the V6 independent read-only review of the frozen package' and does not explicitly demand independent AUTHORSHIP; the assessment satisfies technical independence (recomputation, adversarial synthetic probes, substitution tests, AST provenance) but NOT independent authorship — it was performed by the same agent that implemented the binding. On the owner's reading the PASS is therefore defensible, and this limitation remains **ATTACHED TO THE VERDICT** rather than discharged. No protocol unit was executed, no seed consumed, no freeze created, and the frozen package is unchanged. D8 remains a separate owner decision. Full record: `docs/M1_STAGE3_V6_REVIEW_OUTCOME.md` §7 and §9 |
| D8 | The V6 **execution authorization** | **CLOSED — GRANTED and EXECUTED (2026-11-22); outcome: DEMONSTRATED (positive)** — the owner authorized in writing ('authorize and execute') the exact twelfth manifest `0f0943d1…`; the external record is `authorization/v6_execution_authorization_2026-11-22.json` (sha256 `287ef9802c416cb2…`), bound to the manifest, preregistration, seed manifest, validation report, runner, executor, analysis and contract hashes, all recomputed and matched before the first unit, and accepted by the entry point's own `_authorized()` gate. **32 units ran unchanged** (4 arms × 8 replicates, `window_hops=2`, seed band 10,500,000–10,570,000 step 10,000, all 32 matching the frozen assignments), set integrity `all_passed: true` (I3 distinct across the four arms), **0 invalidated units**. The preregistered analysis returned **demonstrated 8/8** on the primary arm (shuffled), exact one-sided **p = 6.77603615458712e-10**, Wilson 95% **[0.6756, 1.0]**, both decision views agreeing; the intact control also returned the encoded cell in 8/8 and both NO_CONTENT arms met their expectation. The preregistered conclusion is that the read-back **tracked the ALS's content rather than the world**. It does NOT establish generalization beyond the trained checkpoint and the frozen 14-cell codebook, necessity for the task (a secondary, descriptive-only endpoint), task performance beyond the measured endpoints, M1 qualification or Level 2. Report: `docs/M1_STAGE3_V6_EXECUTION_REPORT.md`; evidence and hashes: `results/m1_stage3_v6/execution/` (`units.json`, `integrity_report.json`, `analysis.json`, `seed_consumption.json`, `execution_log.txt`, `EXECUTION_RECORD.json`). The frozen package is untouched (`V6 FREEZE_INTACT=True`, 42 pins); no post-hoc change to protocol, seeds, design or acceptance criteria; no re-execution. The authorization sentinel FIRED on the fourteenth record and was reconciled openly (`EXPECTED_AUTHORIZATION_RECORDS = 14`, grant named in the comment), and still fires on an ungranted record |
| D9 | The next research phase: **cognitive capability evaluation** on external reasoning benchmarks | **APPROVED (2026-11-23)** — ProofWriter and FOLIO from Ben Lipkin's LINC repository (commit `718dfe8`), with SiR-only, assisted and external-baseline conditions kept strictly separate so no external prover or language model is credited with SiR's reasoning. Reconnaissance and R0 dataset provenance are complete (`docs/REASONING_EVALUATION_LINC_RECONNAISSANCE.md`): the ProofWriter 360-sample balanced subset (60 per depth 0–5, 20 per label per depth) and the exact 182-sample FOLIO set reconstructed from the paper's Appendix C. **SiR has no natural-language front-end**, so the first measurement is a preregistered SiR-only SYMBOLIC capability probe at depth 0–1, not a leaderboard score. V6's interpretation is consolidated in `docs/V6_SCIENTIFIC_INTERPRETATION.md`: content-sensitive read-back demonstrated, general-purpose memory not established. **R1 COMPLETE (2026-11-23)** (`docs/R1_SYMBOLIC_ENCODER.md`): a deterministic, label-blind symbolic encoder in `prototypes/reasoning/`. FOLIO **1142/1142** expressions structurally identical to LINC's own converter (NLTK as normaliser, no prover); ProofWriter **360/360** samples fully encoded at every depth, with an EMPTY unsupported-construction inventory for this corpus and explicit reason-coded errors for everything outside it. 36/36 validation checks pass: hand-derived goldens, corpus invariants, determinism across two processes, and byte-identical output with labels and depths absent or permuted. The invariant suite caught plural negation (`they do not eat`) producing a bogus constant after coverage was already 100% -- the difference between parsing and encoding correctly. Encoded artefacts and digests in `C:/Users/user/recon/encoded/`. Encoding exclusions are structurally separated from SiR reasoning failures for R2's report. No benchmark executed and no capability claimed. Open owner decisions: whether an assisted front-end may be built; the R2 success criterion. Prover9 remains uninstalled and was not used |
| D10 | The **R2 preregistration**: can the existing SiR loop perform shallow formal reasoning? | **PREREGISTERED (2026-11-23), NOT EXECUTED** — `docs/R2_PREREGISTRATION.md`, sha256 `8e996fecf4b7e7977e7eb013ab731b688129698956be452c1b91c17eafc093b1`. Population: the 60 depth-0 and 60 depth-1 ProofWriter samples (120 units, encoding coverage 60/60 at each depth, zero exclusions). Feasibility-first criterion with thresholds fixed in advance: DEMONSTRATED requires completion ≥90% AND accuracy above the majority baseline with exact one-sided p < 0.01 and the Wilson 95% lower bound above it; NOT DEMONSTRATED if completion <50% or accuracy at/below majority; INCONCLUSIVE otherwise. **Design-driving finding: SiR has NO general logical-inference interface** (its 'reasoning' capacity is multi-cue XOR binding in a task domain), so R2 measures EXPRESSIVENESS before accuracy, and 'not demonstrated' is an explicit, acceptable outcome rather than a defect to repair mid-run. The presentation adapter must be INFERENCE-FREE (no chaining, unification, truth evaluation, proof search, labels, LLM or Prover9); a NULL-LOOP control on all 120 units must not score above chance or the run is invalid. Labels are sequestered until all answers are frozen. **Harness COMPLETE and null control PASS (2026-11-23)** (`docs/R2_HARNESS_VALIDATION.md`): **26/26 local checks pass**. The full 120-unit null loop goes through the same adapter, answer records, freeze path and evaluator, scoring exactly 1/3 at each depth and in aggregate (40/120 correct), never above majority, with byte-identical answers across two runs. Label access aborts the run with no artefact; tampered frozen answers are refused; invalid outputs are not coerced; the control verdict is proven able to FAIL. The explicit execution gate refuses validation writes to the official directory, a missing grant, authorized=false and a wrong protocol digest. The production SiR loop was only inspected, never called; `results/r2_proofwriter` does not exist and no feasibility label has been issued. **R2 remains NOT EXECUTED and no execution authorization is granted.** Harness sha256 `cb988d7e6e8baf5207b686de05422e936586ca074fea868549e0e252c28dba53` |
| D11 | Owner authorization and execution of the frozen R2 experiment | **AUTHORIZED 2026-11-24; ATTEMPTED AND BLOCKED BEFORE PRODUCTION UNITS** — external grant `authorization/r2_execution_authorization_2026-11-23.json` sha256 `1803042fbf82240bb3a5ae3a959dc7cee54afefe2f187f1f2f4db2b2e1b4ff64`, accepted by the execution gate. Null control PASS (exactly 1/3 at both depths and aggregate) and execution-time R1 label-blindness PASS. Production construction then failed at the existing real-ALS import: `ModuleNotFoundError: No module named 'torch'`. **Zero production units were presented; no production answers were frozen; `results/r2_proofwriter` does not exist; no evaluation or feasibility label was issued.** Execution stopped without interpreter substitution, dependency installation, architecture/protocol change or retry. See `docs/R2_EXECUTION_BLOCKER.md`; scientific conclusion remains pending. Resumption after an environment decision requires an explicit owner grant |
| D12 | Resumption and completion of R2 after the pre-production torch blocker | **CLOSED — EXECUTED 2026-11-24; PREREGISTERED OUTCOME: FEASIBILITY NOT DEMONSTRATED (negative expressiveness result)** — the owner's 'please resume' authorized the environment-only correction, recorded in `authorization/r2_execution_resumption_2026-11-24.json` (sha256 `0c400e9d5fc47dd4383dae765b0bcd36fd7ac61c759a6d442081d4ea25f87057`). The existing pinned Python 3.11.15 / torch 2.15.0+cpu stack was used; no dependencies or architecture/protocol content changed. The real `Coordinator` + `NativeALSWorkingMemory` production loop was constructed. **120/120 units were adapter/expressiveness failures** (`no_native_premise_interface`): 60 at depth 0 and 60 at depth 1; **0 valid ternary answers, 0 incorrect well-formed SiR answers, 0 invalid outputs and 0 per-unit execution failures**. End-to-end completion 0.0 < 0.50 triggers the frozen NOT DEMONSTRATED rule. The 0.0 formal accuracy is NOT a '0% reasoning score' because no answers existed to score. Null control PASS (exactly 1/3 at both depths and aggregate); execution-time R1 blindness PASS; labels joined only after answers were frozen. The wrapper's final console print failed on a `WindowsPath` after all artefacts were written; production was NOT rerun, the anomaly is disclosed in `results/r2_proofwriter/EXECUTION_ANOMALY.md`, and separate evaluation completed normally. **21/21 independent artefact checks pass.** Answers digest `ddb91cb3ff925507aa70807ad9846fb341babeec870c9b74346e994bbab3e02f`; manifest sha256 `5c57adde3eedb07d77b1a39614375fda1db95154c51c3ef23e1454eab6ca9afb`. Result and full evidence: `results/r2_proofwriter/R2_REPORT.md`, `analysis.json`, `artifact_manifest.json`. The next architectural problem is logical inference; no new reasoning mechanism was added |
| D13 | The post-R2 architectural investigation: **SiR Logical Inference Capability (SLIC)** | **INVESTIGATION COMPLETE 2026-11-24; B-then-C RECOMMENDED, IMPLEMENTATION NOT AUTHORIZED** — `docs/R2_SCIENTIFIC_INTERPRETATION.md` preserves R2 as a negative EXPRESSIVENESS result (not failed deduction), with V6 content-sensitive read-back bounded and Level 2/general reasoning unachieved. `docs/SLIC_ARCHITECTURE_INVESTIGATION.md` (257 lines, sha256 `31ce0f7dd0982145b15b2463507036290634c22855c2c09fd484ef1764ad5c4b`) compares substrate-emergent, native symbolic, hybrid and external-prover routes. Recommendation: a coordinator-owned native symbolic proof kernel + independent certificates FIRST, then measured substrate participation; external provers only as separately named baselines/oracles. Measured scope: ProofWriter 2,062 universally quantified rules (1,169 one-atom / 893 two-atom antecedents, ALL safe for finite grounding), 407 ground implications, 205 directly recursive rules, 91 rules with negated bodies; all R2 families OWA, so no negation-as-failure. FOLIO's 74 existential and 90 disjunction/biconditional/XOR samples require a separate semantics extension. Proposed gates S0–S6 require owner-approved semantics, hand-derived correctness, independent certificate checking, determinism, mutation-live guards, thin-adapter integration and separate substrate-attribution evidence before any new preregistered benchmark. **SLIC remains class 4 (proposed), not implemented or demonstrated; R2 is unchanged and not rerun. S0 specification/architecture approval remains an owner decision** |
| D14 | SLIC **S0**: architecture direction and formal semantics | **DESIGN DIRECTION APPROVED; FORMAL SPECIFICATION COMPLETE FOR OWNER ACCEPTANCE (2026-11-24); IMPLEMENTATION NOT AUTHORIZED** — B-then-C, ProofWriter-first scope and the four judgment categories True / False / Uncertain / Conflict are approved as the DESIGN direction; FOLIO remains deferred and ALS/Icarus reasoning attribution requires separate experiments. `docs/SLIC_S0_FORMAL_SEMANTICS.md` version `slic-s0-v1` (322 lines, sha256 `9fd7bc1e22c2917a6eaafcdda155e0dbc4daa40650919af03fe1592528bcf364`) specifies the finite function-free open-world explicit-negation language, complement derivation, local non-explosive Conflict, safe grounding and exact Herbrand/ground-program measures, cycle-safe least fixed point and rank-ordered proofs, canonical certificates and independent proof+saturation verification. True/False require a decision proof AND independently verified complement exclusion; Uncertain requires verified saturated closure; resource limits never become Uncertain. The owner's added cost requirement is normative: grounding, body-binding, derivation, closure, certificate, checker, CPU and memory measurements with worst-case identities, not just aggregate means. A delegated independent review stalled for ~55 minutes and was stopped; **no independent-reviewer verdict is claimed**. The parent completed a direct logical review, closing two ambiguities (unsafe rules are `malformed/unsafe_rule`; conjunctive bodies are flattened and sorted for semantic identity) and verifying the least-fixed-point/saturation argument and acyclic rank construction. 14/14 final mechanical checks pass. R2 is byte-unchanged and NOT rerun. No code, architecture, experiment or authorization was changed. Implementation requires a separate grant naming this S0 version and digest |
| D15 | Owner acceptance of the SLIC S0 formal semantics | **ACCEPTED 2026-11-24 — `slic-s0-v1`, no amendments; IMPLEMENTATION NOT GRANTED** — the owner accepted `docs/SLIC_S0_FORMAL_SEMANTICS.md` at commit `9612986`, sha256 `9fd7bc1e22c2917a6eaafcdda155e0dbc4daa40650919af03fe1592528bcf364`, which was reverified byte-identically before recording. Acceptance covers B-then-C, ProofWriter-first scope, open-world explicit negation, four outcomes including local non-explosive Conflict, least-fixed-point recursion, independent rank-ordered certificates, complement exclusion and saturated closure, resource-limit separation and computational-cost measurement. The accepted specification was NOT edited; `docs/SLIC_S0_ACCEPTANCE.md` is the separate decision record. **Qualification preserved: acceptance was based on the supplied description, not a claim that the owner independently inspected the complete committed document, and is not an independent technical-review verdict.** R2 and V6 remain unchanged. S1 native-kernel implementation and its independent checker require a separate explicit owner authorization naming the accepted S0 version and digest |
| D16 | SLIC **S1 implementation** of the native proof kernel and independent certificate checker | **COMPLETE 2026-11-24 (implementation-only; no experiment authorized or executed)** — authorized against accepted `slic-s0-v1` sha256 `9fd7bc1e22c2917a6eaafcdda155e0dbc4daa40650919af03fe1592528bcf364`; record `authorization/slic_s1_implementation_2026-11-24.json` has `execution_authorized=false`. Delivered `src/m1/slic/kernel.py` (strict S0 input contract, finite grounding, synchronous least fixed point, rank-ordered certificates, seven resource limits, full cost telemetry), `src/m1/slic/checker.py` (SEPARATE parser/grounder/closure implementation that never imports the kernel) and `src/m1/slic/__init__.py`. **36/36 S1 tests pass; 129/129 existing M1 regression tests pass; 6/6 source-level mutations applied and DETECTED; 360/360 label-free ProofWriter forms parse-complete with 0 rejections.** Four judgments, local non-explosive Conflict, complement exclusion, saturated closure, cycle termination, cross-process determinism and 14 adversarial certificate rejections are all verified by execution. **No benchmark labels read, no benchmark score computed, no R2/R3 run, no ALS/Icarus integration, no Coordinator integration, no external prover or LLM.** The failed-attempt chain (5 initial failures, all diagnosed and fixed without weakening an expectation) is preserved in `docs/SLIC_S1_IMPLEMENTATION.md`. **SLIC remains class 2 (implemented, not experimentally demonstrated): the kernel is implemented and locally validated, but no capability claim, benchmark result or substrate contribution is established. Next gates: independent implementation review, justified production resource limits, then S4 coordinator integration; any benchmark requires a NEW preregistration** |
| D17 | SLIC **S4 coordinator integration** contract | **CONTRACT PREPARED 2026-11-24; IMPLEMENTATION NOT AUTHORIZED** — `docs/SLIC_S4_INTEGRATION_CONTRACT.md` version `slic-s4-contract-v1`, sha256 `17861fe052d662c714aa2ea3e86763ea369d2a793a99f3b48c7c5e5fa8b7b8f6`. Objective: the existing coordinator submits a logical problem to SLIC, receives a four-valued judgment with an independently verified certificate, and preserves it as journal-backed cognitive state, under the owner's controlling principle that **the coordinator may orchestrate but must never turn an unverified kernel conclusion into a trusted cognitive result** (fail-closed TrustGate; unverified/rejected results produce no trusted result and are journalled as `promotion_refused`). **Key constraint discovered and verified mechanically: `src/m1/{coordinator,ports,state,journal,environment,planner,experiment}.py` are pinned by the v3, v4, v5 and v5.1 manifests (28 recorded pins) and all currently MATCH.** The V6 freeze-check verifies only its own 42 pins, so editing those files would NOT trip it while silently invalidating four earlier packages — therefore **S4 is specified as PURELY ADDITIVE** (new modules under `src/m1/slic/`; pinned files read and called, never edited; no re-freeze required). Gates S4-G0..G7 cover component contract, nine adversarial promotion refusals, journal/sidecar integrity, determinism, substrate isolation, non-interference across all five frozen packages, and honesty gates. **No ALS/Icarus reasoning contribution, no benchmark, no labels, no R2 rerun, no external prover or LLM.** Any benchmark requires a NEW preregistration and separate authorization. Implementation requires a separate explicit owner grant naming this contract digest |
| D18 | SLIC **S4 coordinator integration implementation** | **COMPLETE 2026-11-24 (additive only; no experiment executed, no substrate participation)** — Delivered new modules `src/m1/slic/{port,promoter,bridge,logical_state,integration}.py`, `tests/test_slic_s4.py`, `scripts/slic_s4_validate.py` and `results/slic_s4_validation/`. **24/24 S4 tests pass; 9/9 trust-boundary mutations applied and DETECTED; 28/28 historically pinned files still MATCH (all five frozen packages reproducible); 165/165 existing regression tests pass; S0 and R2 unchanged.** The coordinator submits a logical problem, receives a four-valued judgment, and the result is preserved in a journal-derived logical sidecar. **The trust boundary is fail-closed: promotion requires independent verification plus matching raw certificate digest, semantic certificate digest and semantic problem digest, an in-enum judgment and certificate/candidate agreement; every refusal is journalled with a reason code, carries `judgment=None`, and creates NO trusted state entry.** A verifier that raises is refused, never promoted; forbidden label-bearing fields are refused before inference. The logical path uses a coordinator with `working_memory=None` and `associative_memory=None`, and no ALS/Icarus import exists in the S4 modules. **Contract correction 1** (`docs/SLIC_S4_CONTRACT_CORRECTION_1.md`, contract file left byte-unchanged): G4's demand for a stable RAW certificate digest is unachievable because the S1 certificate embeds CPU/memory telemetry; determinism is therefore enforced over telemetry-normalized identity while raw identity remains enforced WITHIN a run — a strengthening of the trust property, not a weakening. The failed-attempt chain (21 initial failures, all diagnosed and fixed without weakening an expectation) is preserved in `docs/SLIC_S4_IMPLEMENTATION.md`. **NOT established: any benchmark result, accuracy, general reasoning, Level 2, or substrate reasoning contribution.** A benchmark requires a NEW preregistration and separate authorization; substrate participation remains a separate later workstream |
| D19 | SLIC **R1 capability-evaluation protocol + harness** | **PREPARED 2026-11-24, EXECUTED 2026-11-25 — verdict DEMONSTRATED on the preregistered criteria; protocol, manifest, probes, protocol document and executor unchanged throughout** — Population fixed at **373 units** (ProofWriter PW-D0…D5 = 60 each; FOLIO = 13) from the frozen R1 encodings; **169 FOLIO units excluded** because `or`/`xor`/`exists`/`iff` and non-SLIC-1 premise/conclusion shapes are OUTSIDE SLIC-1 per S0 §1 and MUST NOT be approximated. **An independent specification-driven screen and the kernel's own parser agree on all 542 units** (373 in / 169 out) — two paths, one agreement. Primary endpoint P1 = accuracy vs the population's own majority rate (exact two-sided binomial, α=0.05, Holm-Bonferroni across 7 strata, Wilson lower bound); hard criteria H1–H5 (certificate integrity, zero spurious Conflict, trust-boundary refusals with `judgment=None` and no trusted state, resource-limit classification, one causal class per unit); **both denominators always reported**; limits set from measured structural maxima ×4. Arms: SLIC (kernel→independent checker→TrustGate→journal), an uninformed null control through the same freeze path, and 8 synthetic recursion probes. **The production process cannot read a label** (AST-enforced module separation); answers frozen and digest-verified before a separate scorer joins labels. Preparation validation: **8/8 checks pass** (protocol byte-reproducible, label separation, **13/13 authorization refusal cases with no output directory**, population scope incl. drop/add/excluded-family/digest-drift, null control lands exactly on chance, synthetic end-to-end, screen/kernel cross-check, generator performs no inference); **40/40 R1 tests pass**; **no tracked experimental file modified**. EXECUTION (owner-authorized, `authorization/slic_r1_execution_authorization_2026-11-24.json`, one execution): **301/373 correct = 0.8070 capability accuracy = 0.8070 end-to-end accuracy**, Wilson95 [0.7639, 0.8438], chance 0.3351, **exact binomial p = 2.60e-15**, evaluated fraction 1.000 (minimum 0.90), **373/373 PROMOTED**, all units independently verified. Per stratum (capability = end-to-end): D0 1.0000, D1 0.8667, D2 0.8167, D3 0.7833, **D4 0.6333 (weakest)**, D5 0.7500, FOLIO 0.7692 (n=13) — **every stratum above its own chance rate**. **H1–H5 all PASS; 0 NOT EVALUATED.** Null control 0.3324 vs SLIC 0.8070 on the identical freeze path. **Error profile: all 72 errors are `Uncertain` where the answer was True/False; zero True→False, zero False→True, zero Conflict — a completeness failure, not a soundness failure.** Recursion probe **8/8 PASS** (cycle-safe termination, least-fixed-point closure, complement→False, open-world absence→Uncertain, local Conflict). Cost: grounding median 28.5→32.0 across D0→D5, kernel CPU flat at 0.0313 s median (total 10.42 s for 373 units), certificates ~11 KB, no unit near any limit. **TWO POST-EXECUTION DEFECTS RECORDED, NOT CONCEALED** (`results/slic_r1_run/INCIDENT_scorer_and_metric_defects.md`): INC-1 = an analysis-phase filename-stem mismatch between the executor's null-arm data file and its sidecar, caught by the scorer's fail-closed refusal before any label was joined; the fix touched only the **reader**, which is **not digest-bound by the authorization**, every authorization-bound digest was re-verified unchanged, and all seven pre-existing evidence files are byte-identical before and after (`.pre_scorer_fix_hashes.json`). INC-2 = the runner copied two cost counters under wrong metric names, so derivation counts are **NOT RECORDED** (grounding recovered from the frozen manifest). Neither defect changes a verdict; a declared test-coverage gap remains (the scorer's successful read path was untested) and is deferred to the next protocol version because the R1 package is frozen. **DECLARED LIMITATIONS: FOLIO contributes 13 of 182 units (7.1%); benchmark-level recursion accuracy is NOT ESTABLISHED (no consulted ProofWriter source has a recursion family); no ALS/Icarus, external prover or LLM, so this says NOTHING about neural-substrate contribution; one execution, one configuration, no repeatability axis; this is ONE integrated reasoning subsystem and is NOT proof of unified SiR cognition — memory, learning, planning, continuity and substrate cooperation remain separate workstreams.** The 4 pre-existing v3-related full-suite failures remain unrepaired and outside this authorization |
| D20 | SLIC **R2 completeness and derivation-failure analysis** | **PREPARED 2026-11-25 — protocol frozen, harness built and validated, EXECUTION NOT AUTHORIZED** — Central question: *what prevents SLIC from deriving logically supported conclusions, and can those limits be reduced without compromising the soundness R1 demonstrated?* Population = the **72 R1 failures** (R1 answer Uncertain while the benchmark label was True/False) + **72 matched controls** (one R1 success each, matched by stratum then family), drawn from the FROZEN R1 answers so the set cannot be re-selected to suit a result; plus a **16-case constructed suite**. The analyzer reads the certificate alone (rules, closure, proof steps, decision proofs, saturation) and assigns exactly ONE cause from a frozen taxonomy: **CHAIN_BROKEN** (multi-step chain), **UNSUPPORTED_LITERAL** (representation gap), **NO_CANDIDATE_RULE** (unreachable through the rule set), **MIXED_BLOCKERS**, and the two DEFECT causes **CLOSURE_INCOMPLETENESS** and **MISSING_FACT**, which must occur ZERO times because they would be soundness/consistency defects, not completeness limits. Endpoints: P1 cause decomposition with Wilson intervals; **P2 per-stratum cause mix with D4 and D5 compared** (D4 carries 22 of 72 failures, D5 15, and 60 of 72 sit in the two attribute families — both are hypotheses for the decomposition to test, not conclusions); P3 soundness preservation (R1's hard criteria re-verified: every answer derived, zero spurious Conflict, every certificate independently verified, every refusal carrying `judgment=None` with no trusted state, zero defect certificates); **P4 repeatability via three INDEPENDENT PROCESS executions** requiring 100% identical SEMANTIC certificate digests; P5 the constructed suite. Carry-forward: **INC-1 preserved** (R1's scorer fix and payload-to-arm check kept); **INC-2 corrected** (the R2 runner records the certificate's ACTUAL metric names — derived_literals, proof_steps, ground_rule_instances, body_matches, body_binding_candidates, closure_iterations, closure_size); **the scorer successful-read coverage gap is closed** by an explicit validation check; **repeatability introduced** as a preregistered axis. **RECURSION BENCHMARK COVERAGE REMAINS UNRESOLVED** after an exhaustive search: theoxo balanced (train+test), rlhf-and-friends OWA-depth-0, renma/ProofWriter (HF dev only, GitHub 404), hitachi-nlp processed OWA, **tasksource/proofwriter across ALL splits (854,496 rows, depths 0-7, ZERO recursion ids)** and the whole LINC corpus — the 16 constructed cases are a CONSTRUCTED SUITE, not a substitute benchmark. Validation: **9/9 checks pass** (protocol byte-reproducible, label separation, **14/14 authorization refusal cases**, population scope, **analyzer discrimination 7/7 with both defect causes detected when injected**, **INC-2 metric-capture regression**, **the R1 successful-read coverage gap closed**, suite validity, repeat mechanism); **32/32 R2 tests pass**; **no tracked experimental implementation file modified**. **TWO GATE DEFECTS were found by the validation suite before any execution and fixed in preparation**: the harness had a transitive path to labels (selection functions moved into the generator) and the authorization verifier reused R1's field list, which would have silently skipped the R2-specific digests and crashed instead of refusing (R2 now has its own verifier over the full R2 field list). **Nothing here re-opens any R1 verdict, and nothing establishes unified cognition, substrate contribution, autonomous learning or general recursive reasoning** | **PRE-AUTHORIZATION CLARIFICATION (2026-11-25):** the reviewer's resource-limit question exposed a REAL gap — a resource-limit certificate carries no `problem`, `closure`, `rules` or `saturation`, so the analyzer would have returned `NO_QUERY_IN_CERTIFICATE`, a cause OUTSIDE the frozen vocabulary; a limit could therefore have been misfiled rather than identified as computational exhaustion. **Fixed by construction, BEFORE any R2 execution and before any R2 result existed:** the analyzer now evaluates execution status and saturation FIRST (RESOURCE_LIMIT / STRUCTURAL_REFUSAL / EXECUTION_NOT_COMPLETE / SATURATION_INCOMPLETE), and **only a completed AND saturated unit can receive a completeness cause**. New endpoint **P6_RESOURCE_LIMIT_SEPARATION**. Evidence: a REAL kernel certificate under `max_derivations=1` and one under `max_cpu_seconds` are both classified RESOURCE_LIMIT with the limit counter preserved; an unsaturated closure is SATURATION_INCOMPLETE; **an exhaustive enumeration of the analyzer's decision space (40 states) yields only causes inside the frozen vocabulary with 0 exceptions**; no non-complete execution and no unsaturated closure ever receives a completeness cause. Population fact: **all 373 R1 units completed with execution_status 'complete' and zero resource-limit hits**, so no R1 failure was limit-affected. The taxonomy was corrected BEFORE execution as the reviewer required, not after seeing results. Validation now **10/10** (new check: resource_limit_separation); R2 tests **36/36**
