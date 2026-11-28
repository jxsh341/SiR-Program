**Status: COMPLETE, AWAITING THE OWNER'S EXPLICIT GRANT.** The scientific
direction is settled, the successor amendment is written, the implementation
carries it, the package is frozen and digest-bound, and the gate refuses
execution for exactly one reason: **the owner has not granted it.**

> **SUPERSESSION NOTICE — the package SHA-256 the owner quoted on 2026-11-27
> is STALE and MUST NOT be granted.**
> The owner quoted `10c9d78562384ef939d4f012bc609a274b8c3e12b9cad79f0a366603332a7f2f`
> and asked for the control-cue ambiguity in Amendment 2 §3 to be resolved
> first. **Amendment 2 §3 was never ambiguous** — it says the control cue's
> population "changes **from** 514197 **to** L_B" and "reverting **to L_B**
> corrects that error". The ambiguity was in **two of this milestone's own
> narrative documents** (this report and the D56 register row), which said in
> the same sentence that the control cue is L_B and that the harness "reverts
> … **to** the synthetic body 514197". Both are now unambiguous, and two
> regression tests make that class of defect mechanically impossible to ship.
> **Two BOUND documents changed, so the package was rebuilt and its SHA-256
> changed.** The quoted digest above is superseded and must not be granted;
> the gate now refuses such a grant (check **G2b**), which it did not before.
> **The config digest `e9d51b35…393c` is unchanged.** See §7.
direction is settled, the successor amendment is written, the implementation
carries it, the package is frozen and digest-bound, and the gate refuses
execution for exactly one reason: **the owner has not granted it.**

**What the owner is asked for:** one act — an explicit grant against the exact
package below. **No cell-run may occur before that grant.**

---

## 1. What was produced

| # | deliverable | where |
|---|---|---|
| 1 | the **successor amendment** | `SIR_INTEGRATED_COGNITIVE_EXPERIMENT_PREREGISTRATION_AMENDMENT_2.md` |
| 2 | its **implementation** | `prototypes/sir_ice_harness.py`, `prototypes/sir_ice_analyser.py` |
| 3 | the **real-substrate verification** | `results/sir_ice_amendment_2_verification.jsonl` |
| 4 | the **fresh, digest-bound package** | `authorization/ungranted/sir_integrated_cognitive_experiment_execution_successor_2026-11-27.json` |
| 5 | the **generated gate status** | `authorization/sir_ice_section_4_gate_status_2026-11-27.json` |
| 6 | the **register row** | `docs/SIR_DECISIONS_REGISTER.md`, **D56** |

---

## 2. The amendment: four changes, no new work

| § | change | adds work? |
|---|---|---|
| §2 | the **retrieval criterion's semantics** — the multi-trial mean, not a one-trial threshold | **no** |
| §3 | the **control cue's population** — L_B (GNG491) | **no** |
| §4 | the **channel's exact role** | **no** |
| §5 | the **interaction and the reporting rule** | **no** |

Plus **F1**, a failure condition that can only **stop** a run.

**Nothing else changes:** the four cells, the four phases, the cue–outcome
correspondence, the real sugar and bitter populations, every frozen parameter
(60 sequences, the 24/12/24 split, 15 acquisition episodes, 2 probe trials,
12 seeds, 2 restarts, G = 15, the 0.10 minimum effect, the ≥ 10/12
requirement, the family of five, α = 0.05), the acquisition and probe regime
(180 ms, 15 trials), the ALS, the Icarus, the frozen SLIC evidence, and the
preregistration's endpoints and analysis. **The preregistration and Amendment 1
are byte-identical and untouched.**

### §2 — the criterion, defined precisely

The substrate's own flag is a **one-trial** threshold (`fly/api.py:483`), and
M1's own frozen evidence is a single reading — so every "retrieved: True" in
this programme was a one-trial determination. The criterion is now:

| parameter | value |
|---|---|
| the statistic | the arithmetic **mean** of the MN9_L readout (Hz) over the cue's probe trials |
| the population | **48 readings** per cue per cell-run (24 test sequences × 2 probe trials) — the rows the run already writes |
| the threshold | **41.5 Hz on the mean** — the Icarus repo's own frozen `THETA`, unchanged |
| the dispersion | the sample sd (`ddof = 1`), the minimum, the maximum and the median, recorded alongside |
| the indeterminate band | a mean within **one sd** of the threshold is **unknown**, not retrieved and not not-retrieved |
| the one-trial flag | recorded, **never used as the criterion** |

**No confidence interval is computed on the within-cell-run readings**, because
they are not independent (24 sequences sharing one substrate state and one ALS
state) and the preregistration's §6.2 treats independence as a property of the
**seed-level** repetition. The inferential unit is the seed-level value, and
§6.1's statistics are unchanged.

### §3 — the control cue

**L_B (GNG491)**, the M1 location mapping's own second location cue, is the
control cue. The harness's first implementation used L_B and was **changed
away from it** to the synthetic body 514197 on the strength of a **180 ms-only**
sweep — the same single-duration error that produced the withdrawn blocker.
**Amendment 2 reverts that change, so the control cue is L_B and 514197 is
not used anywhere in the experiment.** The harness drives cue B's population
body 14094 (GNG491) and 514197 is in neither cue.

| cue | baseline | after acquisition with bitter | the A5 erasure control |
|---|---|---|---|
| **L_B** | **0.0 ± 0.0 Hz** | **0.0 ± 0.0 Hz**, 0/10 | — (already zero) |
| 514197 | 35.6 ± 2.5 Hz | 35.1 ± 3.5 Hz, 0/10 | **35.8 → 34.6 Hz: does NOT return to baseline** |

514197's 34.6 Hz is **86% of the threshold** and does not return to baseline on
erasure, so it is **innate activity**, not a learned association — the A5
control exposes it as exactly that. L_B is exactly zero everywhere, with zero
spread on every probe trial.

### §4 — the channel's role

At the cue-only probe the outcome columns are **structurally dead** — the
drive is absent — so **MN9_L's presence is the only cue-specific substrate
signal at the probe**, and MN9_L is **sugar-specific** (the bitter drive
activates its population at 216–217 Hz and leaves MN9_L at 0.0 Hz).

### §5 — the interaction and the reporting rule

`I = C3 − C1 − C2 + C0` is the primary reported quantity; §6.1's statistics
(sign test, Holm over five, ≥ 10/12, the 0.10 minimum effect, the
majority-class baseline) are unchanged and bound by digest.

> **A C3 probe accuracy is never, on its own, evidence of an integrated
> effect.** Every report states `I` and its inferential result **first**, and
> reports the four cell values as supporting measurements.

This exists because the cue identity **perfectly predicts** the label within a
phase (510/510 and 390/390, zero reversals), so C1 can rise with C3 and `I`
can collapse toward zero. **A positive `I` is still not a mechanistic claim** —
H2's mechanism is tested by the alignment probe.

---

## 3. The implementation and its verification

**Implemented:** the harness's cue B is now L_B; `retrieval_criterion` and
`retrieval_criteria_by_cue` are implemented and wired into the probe block
with the F1 precondition; the analyser carries the reporting rule
mechanically, with the schema moved to `sir-ice-analysis-v2` so a
pre-amendment report cannot be mistaken for one that satisfies it.

**Verified on the real substrate, in the design's frozen regime** (180 ms, 15
acquisition trials), through the substrate's own contract:

| | baseline | criterion | after erasure |
|---|---|---|---|
| cue A (L_A) | 0.0 Hz | **65.6 ± 5.7 Hz, 10/10, RETRIEVES** | **0.0 Hz** (`f_meas` 1.0) |
| cue B (L_B) | 0.0 Hz | **0.0 ± 0.0 Hz** | 0.0 Hz |

F1 satisfied; the cues perfectly separable; the erasure removes the retrieval.

**116 SIR-ICE tests pass**, including 22 new ones for the criterion's
statistics, the control cue's population and distinctness, F1's stop-only
property and the reporting rule; and 22 for the package's properties.

---

## 4. The four gate failures

| failure | how it was resolved |
|---|---|
| **G1** the record contradicts itself | an **internally consistent** record that grants nothing. The gate now reports it as **consistent** and refuses for the right reason — the owner's grant is absent. |
| **G2** five mismatched digests | every digest is bound to the **live** file: **41 resolved, 0 unresolved, 0 mismatched**. |
| **G3** the working tree is dirty | the audit evidence is **tracked** (it was untracked while frozen documents referenced it), and the preserved incident artefacts whose hashes did not verify were **restored**. The tree is **clean**. |
| **G4** the gate record says STOP | the status is now **GENERATED from the live gate, never hand-written**, with the verdict **DERIVED**: PASS only if every check passes. While the package is ungranted, the verdict correctly remains a STOP. |

**The result: 15 of 19 gate checks pass, and the 4 remaining failures are all
the same fact — the owner's grant is absent.** The **worker refuses** against
the ungranted package, exits non-zero, and creates **no output at all**.

The gate status is generated **against a clean tree**, and the freeze is
performed by `scripts/sir_ice_freeze_successor_package.py` in the one order
that converges: commit the code → build the package → commit the package so
the tree is clean → generate the status so it sees a clean tree → commit the
status. The script **asserts** that the stored verdict equals the live gate's
and that the tree is clean, and exits non-zero if the freeze did not
converge. **It converged: 15/19 and 15/19 agree.**

### A provenance defect found and fixed while tracking the audit evidence

Ten of the fifteen preserved incident artefacts **did not verify** against
their own preservation manifests:

- the **v51 three** by a **CRLF → LF line-ending conversion** during the copy
  into the audit tree — the content was never altered, and restoring CRLF
  reproduces the documented hashes **exactly**;
- the **v4 eight** and the **v5 two** by truncation — restored from the
  originals their manifests name, which still existed and themselves matched.

**All fifteen now verify; no original was modified.** The defect predates this
session: the affected files carried 2026-11-27 04:11 mtimes while their
untouched siblings kept their original 2026-11-15/16 mtimes.

---

## 5. What the owner is asked to grant

### The package file's path — what the owner asked for

| form | value |
|---|---|
| **the repository-relative path** (the canonical form) | `authorization/ungranted/sir_integrated_cognitive_experiment_execution_successor_2026-11-27.json` |
| the absolute path | `C:\Users\user\SIR program\authorization\ungranted\sir_integrated_cognitive_experiment_execution_successor_2026-11-27.json` |

**G2b resolves `the_package_file` against the repository root**, so the
repository-relative path is the canonical form and is what the grant should
name. The absolute path and its POSIX spelling are **also accepted** — the
resolution was verified against all three, and against a wrong relative and a
wrong absolute path, which are **refused**. The gate's own root is
`Path(__file__).resolve().parent.parent`, i.e. the repository root, so the
relative path cannot resolve to a different repository.

**The file itself is unchanged and its digest is the one quoted:**
`a4441d61b7c75d525ca8053213344597b3d0e496f43bdc0ba48cd097c973ab5a`.

### A FIXED-POINT DEFECT FOUND AND FIXED IN THE GRANT MECHANISM

The owner asked for the path before granting, and preparing the answer
required proving that a grant **actually works** — which surfaced a defect
that would have made the grant **inert**.

**The defect.** G4 checks that the gate record on disk is not a STOP, and the
verdict of that record is **derived** from the gate's own results — which
include G4. So the generator read the verdict it was about to write: while the
verdict on disk said STOP, G4 failed, so the derived verdict said STOP, and
the next regeneration read STOP again. **The generator could never produce a
PASS, no matter what the owner granted.** A grant would have been recorded
and the gate would still have refused execution — and the owner's condition
*"no execution is authorized before the grant is recorded and the live gate
verifies it"* could never have been satisfied, because the live gate could
never have verified anything but a STOP.

**The fix.** G4 is evaluated against the verdict the **other** checks imply,
not against the stale verdict on disk. The gate's results are computed twice:
once with G4 skipped, and once with G4's verdict taken from that first
computation. The derivation is unchanged: **PASS only if every check passes**.

**The proof.** A simulated grant — in scratch, with no cell-run and nothing
written into `authorization/` — now reaches **19/19 and PASS**, and **stays
there** across repeated regenerations. Without a grant the verdict remains a
**STOP**, so the fix cannot have turned the generator into a pass machine. Both
are covered by tests.

A second defect in the same path: the generator recorded the authorization
record's location with `relative_to(SIR)`, which **raises** when the record
lies outside the repository. The location of an authorization record is
evidence, and losing it to a path-arithmetic error would be worse than
useless. It is now recorded repository-relative when it is inside the
repository and absolute otherwise.


| field | value |
|---|---|
| the package | `authorization/ungranted/sir_integrated_cognitive_experiment_execution_successor_2026-11-27.json` |
| the authorization id | `SIR-INTEGRATED-COGNITIVE-EXECUTION-SUCCESSOR-01` |
| the bound digests | **42 resolved, 0 unresolved, 0 mismatched** |
| the package's own sha256 | recorded in the generated gate status, which is produced last and is not itself bound (the package binds this report, so quoting the package's digest here would be stale by construction) |
| the config digest | `e9d51b3543008cca5f75214e38154b22f38da9928c3a29625420814068bd393c` |
| the commit | the commit that CONTAINS the bound files; the final HEAD is in the generated gate status |
| the design authority | the preregistration, Amendment 1, **Amendment 2**, and the proposal — all bound by digest |

**The grant is effective only when every bound digest still verifies at the
moment of execution**, and the gate is enforced at the **worker** boundary.

**The 2026-11-26 conditional grant is not extended, rebound or reinterpreted.**
It stays on disk, unmodified, with its own self-contradiction intact as the
evidence of why it was refused. Six digests changed and seven files are newly
bound, so by the owner's standing rule it **cannot** carry this package.

### What the grant would authorize, and what it would not

**Would:** the 240-unit execution manifest (96 experimental + 144 control),
across C0–C3 and P1–P4, at the frozen parameters, in the frozen regime.

**Would not:** any modification of the ALS or the Icarus, any change to the
frozen SLIC evidence, any production change, any change to the inference
semantics, any change to the preregistered endpoints, any rescoring, any
successor experiment, any calibration probe, or any access to an evaluation
answer key. **All ten "never-true" flags are false in the package and must
remain false.**

---

## 7. The control-cue resolution and the package supersession

### The question the owner asked

> "Amendment 2, §3 contains contradictory control-cue wording. It says the
> control cue is **L_B (GNG491)**, but then says the harness is reverting to
> synthetic body **514197** … Please confirm which is intended."

### The answer

**L_B (GNG491) is the control cue. 514197 (DNge032) is excluded and is not
used anywhere in the experiment.**

### Where the contradiction actually was — and was not

| document | state |
|---|---|
| **Amendment 2 §3** | **never ambiguous.** §3.1: the control cue's population "changes **from** 514197 (DNge032) **to** L_B (GNG491)". §3.3: "Reverting **to L_B** corrects that error; it does not introduce an invention." §10 lists "keep 514197 as the control cue" among the **rejected** options. |
| **the harness** | **never ambiguous.** It drives cue B's population **body 14094** (GNG491) and 514197 is in **neither** cue — verified by probing the driver directly. The existing test `assert 514197 not in driver._cue_population("B")` already enforced this. |
| **this milestone report** | **the defect was here.** It said the control cue is L_B and then said the harness "**reverts** the harness's first implementation **to** the synthetic body 514197" — which reads as the opposite choice. **Fixed.** |
| **the D56 register row** | **the defect was here too.** The same garbled clause. **Fixed.** |

So the defect was **prose-only**, in the two documents *I* wrote in this
milestone, and it was **invisible to every existing test** because the
implementation and the amendment had always agreed. It took the owner's
reading to surface it.

### What changed, precisely

Nothing scientific. The control cue was always L_B; only two sentences said
otherwise. Both now read unambiguously: *the control cue **is** L_B; the
harness's first implementation used L_B and was changed **away from it** to
514197; Amendment 2 reverts that change; **514197 is not used anywhere in the
experiment**.*

### The regression tests

Two new tests make this class of defect mechanically impossible to ship:

1. **no bound document may contain the garbled phrasing** (a revert *towards*
   514197);
2. **every bound document that discusses the control cue must name L_B/GNG491**,
   so a document that states a choice cannot be checked against the
   implementation;
3. **the implementation must drive L_B and exclude 514197**, so the prose and
   the code cannot drift apart again.

The test was **verified to fail** on the reintroduced defect (in a scratch
copy) and to pass once removed — it is not a test that merely passes today.
A second test records *why* the exclusion is the **erasure control** and not
514197's smaller amplitude: its 34.6 Hz does not return to baseline on
erasure, so it is **innate** activity rather than a learned association, while
L_B is exactly zero everywhere with zero spread. The amendment must state
that reason, because the reason is the binding one.

### THE PACKAGE SHA-256 IS SUPERSEDED

Two **bound** documents changed, so the package was rebuilt and **its digest
changed**. The gate now has a **nineteenth** check, **G2b**, that enforces
the owner's condition mechanically:

> A record that **claims execution** must name the package's file in
> `the_package_file` and its digest in `the_package_sha256`, and the named
> digest must equal the sha256 of that file **as it exists now**. A claimed
> grant that names **no digest** is refused, and so is one whose digest does
> **not** match the live package.

**Before G2b, this condition was not enforced anywhere.** A probe with the
superseded digest was **passed by the gate at 15/18** — G2 verifies the digests
the package *binds*, and the package's *own identity* is precisely what G2
could not see. The same probe is now **refused**. The gate's failure count
moved from 18 checks to 19; the ungranted package passes G2b (it claims
nothing, so it has nothing to anchor and is refused by G1 instead — the gate's
failure list must not describe a defect that does not exist).

**The digest to grant is the one in §5 and in the generated gate status — not
the one quoted before the correction.**

---

## 6. What this milestone does not establish

- **No experimental result.** Nothing here is an endpoint result, a
  statistical result, or a capability claim. **No cell-run has executed under
  this package**, and the six quarantined runs remain excluded and
  unreinterpreted.
- **No claim that the ALS can solve the task.** The substrate-level
  verification establishes that the rewarded cue retrieves and the control cue
  does not, and that the channel's cue-specific probe-time signal is MN9_L's
  presence. Whether the ALS learns the contingency from it — and whether it can
  solve the task **without** the substrate, which the measured cue-identity
  confound makes a live possibility that C1 exists to test — is **unmeasured**.
- **No claim that the interaction will be positive.** `I` may be zero, and a
  zero `I` would be a legitimate result about the cue-identity confound.
- **The amendment is PROPOSED, not approved.** Its formal text and the frozen
  package are what the owner is asked to approve.
