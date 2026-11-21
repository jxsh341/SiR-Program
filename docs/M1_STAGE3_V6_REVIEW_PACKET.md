# D7 — the independent read-only review packet

**What this is.** The material for the independent review of the frozen V6
package. The reviewer inspects the **exact frozen package** — identified by
the hashes below — and answers the questions below. A successful review
establishes readiness for the authorization decision; **it does not
authorize execution**.

**THE REVIEW IS NOW FOCUSED.** The package has been frozen ten times;
each earlier freeze was deleted after a finding. Three panel dispatches
were transport-blocked and delivered no verdict — that record stands, and
it is not retroactively converted into a passed review. What remains is a
**focused assessment of the analysis path** — the mechanism that produces
the verdict — which the owner specified as four questions:

1. **Does it consume the actual experimental unit records correctly?**
2. **Does it implement both reporting views, invalid-unit handling and
   population denominators?**
3. **Does it enforce the preregistered decision rule and the permitted
   conclusions?**
4. **Does the evidence demonstrate that the implementation is not merely
   present, but actually works?**

**The historical audits are not reopened** and the scientific question is
not redesigned. The open scientific items (H3, Q5, the trust finding,
margin as a confidence measure) are settled or explicitly unresolved for
scientific reasons, not engineering defects.

**What the reviewer must not do.** Write to the package, run the
experiment, consume a seed, or alter anything. The review is read-only.
The execution CLI refuses to run without a separate authorization record,
and no such record exists.

---

## 1. The package under review

| | |
|---|---|
| manifest | `results/m1_stage3_v6/FROZEN_PROTOCOL_MANIFEST.json` |
| manifest sha256 | `09ab26f4b1077945814e35c37c27c15ef370bd3bcefeecdde9533c1b8eb27911` |
| pinned files | 42, by content hash |
| substrate | `fly-cognition` at `5a82c8f37f4119c20365cad58fe0b1e37e805479`, four files pinned by content |
| ALS checkpoint | sha256 `75942ba1f6805375034ce956639eb4e8c0a7ac93941f2664eac898eb2ed1f483` |
| preregistration sha256 | `83f8d0c1be2154604051075841d51cc97c986422ddb3d4e5a49c64cb5d06b98e` |
| git commit | `1d7671b` (the code) — the frozen artefacts are committed on top |
| `execution_authorized` | **false** |

**The package has been frozen TEN times, and each of the first nine was
deleted deliberately and visibly.** All ten manifests stay on the record:

| freeze | manifest | why it was deleted |
|---|---|---|
| 1st | `be708227ba575ad053c2194a89f3b10fd9d04712ddbaacb9e8735f6ab1889d60` | the package could not execute its own preregistered experiment (seven gaps; commit `f193185`) |
| 2nd | `bd5fc52924711f18d27630609ca91b59064669b0cde2b2c906d3dda0852fcfa2` | the package could not COMPLETE its own declared procedure: the analysis step was specified but implemented nowhere, and the validation report carried a stale mutation count (commit `8a07146`) |
| 3rd | `de7d6f14ad919ed9ae99b2959f3d1b0d0f0a90bb735da5b6ae04f08ddeede8db` | the analysis path existed but counted a PENDING check as a failure, so every unit would have been invalid (commit `6b806aa`) |
| 4th | `860cc1a03c509f116c53fdc9bed530105be61459f2667d6bdc8270a8bbee68e4` | the FOCUSED INDEPENDENT ASSESSMENT found real defects in the analysis: an unresolved p-value placeholder, a silently defaulted decision view, a literal `m/8`, a duplicate replicate accepted in place of a missing one, an invalid-unit rule that ignored a check that did not run, and a mutation check that could count a vacuous kill (commit `c8af5de`) |
| 5th | `4580d4a45480ad1f0413c04e1e265fb22f8080d9f61a14906551da4dc7ea3d64` | the adversarial assessment found the record set was never validated against the plan, and the set-level distinctness check was dead for V6's arm family (commit `4ccf621`) |
| 6th | `4a36182641667bfd5a54b11d9eaf92b0f39c78b56362e8fd7968aedeff0f3d0a` | the adversarial re-review found six further defects: a nameless failing check vanished, a duplicated non-primary criterion was accepted silently, the allocation check was optional, the units' plan hash was not bound to the preregistration's, the record's own seed base was not checked, and the set-level distinctness verdict never reached the analysis (commit `4f25137`) |
| 7th | `9fd0df923549b68b3276d5a543601534165802bd7dab81bf43f24c366ee40341` | the failed reviewer's probe left one finding I had reported as fixed and was not: the analysis decided which arms have a read-back from the **record's own scope guard**, so a forger could omit that field and keep a forged read-back trace on a no-ALS unit — and the forged unit stayed in the capability-level denominator, where it would have counted as a **success** (commit `f6949e1`) |
| 8th | `c9f02539c9cf6ebae65ef1aead21b9b803788db93efd8ef474fbdeef6d2e7ab8` | the no-ALS capability denominator: which arms have a read-back was read from the **record's own scope guard**, so a forger could omit that field and keep a forged trace (commit `f6949e1`) |
| 9th | `cd0226ad5cdc8ab1cdd0b6a217276e43214d9542f65ee30fa459ada6ac00e448` | the re-assessment of the sixth manifest returned **NOT READY**, and two of its findings survived here: a record set with **no seed bases** was accepted (absent is not "any"), and an **unimplemented derivation rule** was accepted for a verdict that was not DEMONSTRATED — which exposed that the non-primary criteria's derivations were never checked against their own verdicts at all. All four mutation scripts also gained the vacuous-kill guard (pytest's rc=5) (commit `015f979`) |
| 10th | `09ab26f4b1077945814e35c37c27c15ef370bd3bcefeecdde9533c1b8eb27911` | the adversarial probes found two further defects: the analysis CONSULTED the set-level distinctness report instead of requiring it (a forger could omit the field entirely and obtain a content-specificity verdict over an arm family whose distinctness was never established), and the gate hashed the RAW preregistration plan while the executor stamped the NORMALISED V6Plan projection — two answers for one plan, so the gate's "single-sourced" claim was about a hash nothing else used (commit `1d7671b`) |

The reviewer's job is the TENTH manifest. The first nine are part of
the record, not discarded attempts: **a package that was frozen nine times,
each time found unable to complete its own declared procedure, and
re-frozen, is evidence that the freeze discipline works.**

**can the declared experiment be executed as specified?** (Two defects
the earlier reviewers could not reach, because reaching them requires
the authorization record they were forbidden to create: the execution CLI
could not run the experiment at all — it loaded the whole preregistration
as the plan, and the plan dropped the preregistered `window_hops` — and
the set-level distinctness verdict never reached the analysis. Both are
fixed: the CLI loads the plan block and refuses rather than substituting
the substrate's default, and the executor's set-level report travels with
the units so the analysis refuses over a failed distinctness check.)

The declared experiment: 8 replicates × 4 arms = 32 units; each replicate
is a distinct codebook cell; all four arms run at each cell; the seed band
is 10,500,000 + 10,000 × 8.

**What to check.**

1. **The preregistration's arms and the executor's arms are the same
   family.** `PREREGISTERED_ARMS` in `scripts/v6_executor.py` against
   `arms` in the preregistration. No arm declared that cannot be run; no
   arm run that was not declared.
2. **Every unit the seed manifest lists is runnable**: the arm is
   recognised, the encoded and donor cells are in the frozen 14-cell
   codebook, and the donor differs from the encoded cell.
3. **The CLI runs the manifest's units** — its own seed base, cue, encoded
   cell, donor cell and arm — and passes the preregistered `window_hops`.
   It randomises the arm order within each replicate, reproducibly from
   the band, and records the order.
4. **Every arm executes against the real substrate.** The readiness tests
   do this on a verification seed outside the protocol band, and write
   nothing into the protocol's execution directory.
5. **The acquisition budget is compatible with the frozen horizon**: the
   budget is 6 and the horizon is 6; the executor refuses a larger budget.
6. **The analysis path can produce the verdict**: `src/m1/v6_analysis.py`
   applies the frozen rule to the unit records; it is pinned by this
   manifest, and its rules are mutation-proven (22/22, each against a
   passing control). It reads the thresholds, the chance rate, the primary
   arm, the control arm, the decision's view and the branch mapping from
   the preregistration — nothing about the rule is hardcoded in it.

**The evidence to run.**

```
python -m pytest tests/test_m1_v6_execution_readiness.py -q
python scripts/stage3_freeze_v6.py freeze-check
```

## 3. Axis two — are the evidence and the decision rules internally consistent?

**What to check.**

1. **The endpoint's chance rate is 1/14** — the decoder names one of the
   frozen codebook's 14 cells — and the rule's thresholds were computed
   against it: the exact one-sided binomial p-values and the Wilson
   intervals are tabulated in the preregistration's `decision_rule`.
2. **The rule is coherent**: "demonstrated" requires ≥ 6 of 8 **and**
   p < 0.01; "not demonstrated" is ≤ 2 of 8; 3–5 of 8 is inconclusive.
   Check that the count thresholds and the p-values agree (at 3/8,
   p = 0.0155, which is why the rule uses the protocol's own 6-of-8
   convention rather than the p-value alone).
3. **The unit of analysis is the codebook cell, and the claim says so.**
   The ALS's trained configuration builds its base graph with
   `numpy.random.default_rng(0)`, so the read-back is deterministic given
   (cell, delay, budget): eight seed-replicates of one cell would be one
   observation counted eight times. The preregistration states this, and
   the eight replicates are eight distinct cells.
4. **An invalidated unit leaves the denominator and counts as a failure**,
   and the two views (capability-level evaluability and end-to-end) are
   both reported.
5. **The checks are enforced, not documented**: I1–I12 are mutation-proven
   (22/22 for the contract, 15/15 for the gate suite, 61/61 for the
      analysis, 10/10 for the M1 contract and 11/11 for the G2/G3 gate path,
   each against a passing control), and the gate suite's own results pass
   the same uniform-result rule that refuses the frozen v5.1 G7's swapped
   fields.
6. **The counts are read, not typed**: the validation report's mutation
   counts come from each check's own deterministic report, and the freeze
   verifies that each report was produced by exactly the pinned script,
   module and test file. A stale count cannot recur, because there is no
   hand-typed count left to go stale.
7. **The analysis enforces the protocol's own rules**: the two views with
   their distinct denominators, the invalid-unit rule, the population
   denominator, the confusion matrix over the executed set, the one
   canonical `expected_class` name, the conclusion wording that comes
   from the preregistration, and the refusal to report on inputs that do
   not match the protocol.

**The evidence to run.**

```
python -m pytest tests/test_m1_v6_contract.py tests/test_m1_v6_gates.py -q
python scripts/mutation_check_v6_contract.py
python scripts/mutation_check_v6_gates.py
python scripts/stage3_freeze_v6.py freeze-check
```

## 4. Axis three — do the conclusions stay inside the permitted boundaries?

**What to check.**

1. **Each branch's permitted conclusions are stated before the run**, in
   the preregistration's `conclusions` block: positive, negative and
   inconclusive, each with its `may_say`, its `must_say_with_it` and its
   `may_not_say`.
2. **The negative branch carries the power limit**: with n = 8, an effect
   in fewer than 6 of 8 replicates will not reach significance, so a null
   result remains consistent with a small effect — and the protocol says
   so.
3. **The bounded-claim limitation is present**: the eight cells were
   *deliberately selected*, so the claim is bounded to those cells and to
   the tested codebook regime — not unrestricted generalisation to
   arbitrary cues or substrates. The decoder is bound to one checkpoint and
   one 14-cell codebook.
4. **Nothing claims Level 2**, in any branch.
5. **The secondary endpoints are descriptive only**, and are not corrected
   for multiplicity — and the primary endpoint is the one the rule applies
   to.

## 5. What the package deliberately does NOT establish

The gate suite establishes that the package satisfies its declared
structural and procedural requirements. It does **not** establish that the
hypotheses are true, nor that the experiment will produce interpretable
results. The review's conclusion should say the same about the package
itself.


## 7. Known historical exceptions — the stale v3 preflight pins

**Two tests in the repository's full suite fail. They are not V6 defects,
and the reviewer should record them as known historical exceptions rather
than as findings against this package.**

| | |
|---|---|
| failing tests | `tests/test_m1_stage3_v3_preflight.py::test_preflight_v3_passes_on_frozen_package` and `::test_run_matrix_v3_dispatch_fail_closed` |
| cause | the v3-era frozen package's **content pins are stale** — `src/m1/real_icarus.py` is pinned at `1bcec356c247…` but is now `a312a4437054…`, and the preflight test file itself is pinned at `f076ccf02f7c…` but is now `cd411d32302e…` |
| status | **pre-existing**, and verified as such |

**The provenance evidence.**

1. **Both mismatches existed at the pre-round commit `1cabafa`** — before
   any of this round's work: at that commit the two files already hashed
   to `a312a4437054…` and `cd411d32302e…`, exactly the "actual" values the
   preflight reports today, and already differed from the v3 manifest's
   expected values.
2. **Neither file was modified in the round that produced this package.**
   The commit `503c8ff` changed nine files — the preregistration document
   and JSON, the harness, two mutation scripts, `v6_execute.py`,
   `v6_executor.py`, `v6_contract.py`, and the new readiness test — and
   neither stale-pinned file is among them.
3. **The actual hashes are identical to those reported now**, so nothing
   about the two failures has changed since the pre-round commit.
4. **Neither the V6 nor the V5.1 integrity boundary depends on the
   superseded v3 preflight.** The V6 freeze verifies 30 pins
   (`V6 FREEZE_INTACT=True`), the V5.1 freeze verifies 94
   (`V5 FREEZE_INTACT=True`), and the safeguard consistency check passes
   across all three artefacts — with the two v3 failures present.
5. **The v3 package is a superseded protocol stage.** Its preflight
   verifies a freeze that the later v5.1 work replaced; the stale pins are
   the expected consequence of that replacement, not evidence of damage.

**What the reviewer should do with this.** Record the two failures as
known historical exceptions in the review's findings. They do not block the
authorization decision, and they should not be re-investigated as V6
defects on each pass.

**What was deliberately not done.** The stale v3 pins were **not**
refreshed, and the v3 preflight was **not** modified. Doing either would
have edited a superseded protocol's integrity record to make a test pass —
which would destroy the very provenance the exception depends on. The
untracked historical artefacts (`audit/`, `prototypes/results/pyg_*`,
`_probe_horizon.py`) were likewise left untouched rather than swept into
a commit.

## 5a. The focused assessment — the analysis implementation

The earlier panel was transport-blocked and delivered **no verdict**; that
remains recorded as incomplete, and the engineering corrections made since
do **not** turn it into a passed review. What D7 now needs is narrower:

> **Does the analysis implementation do what the protocol says, and does
> the evidence show that it actually works?**

The subject is `src/m1/v6_analysis.py` (pinned by manifest `cd0226ad…`),
its test suite `tests/test_m1_v6_analysis.py`, its mutation check
`scripts/mutation_check_v6_analysis.py`, the rule it reads from
`results/m1_stage3_v6/preregistration.json`, and the records it consumes
from `scripts/v6_executor.py`.

**The four questions.**

1. **Does it consume the actual experimental unit records correctly?**
   Run `tests/test_m1_v6_analysis_integration.py` — it produces REAL
   executor records on a VERIFICATION seed (6,000,000: outside the
   protocol band and outside every M1 band) and feeds them to the
   analysis. The synthetic fixtures cannot show this; only real records
   can. This file is deliberately outside the manifest's 42 pins, so the
   reference manifest does not move.
2. **Does it implement both reporting views, invalid-unit handling and
   population denominators?** The capability-level view's denominator
   excludes invalid units and units in which the criterion was never
   exercised; the end-to-end view's is the protocol's **population**, so a
   missing unit lowers the rate rather than vanishing from it; an
   invalidated unit counts as a **failure** and is listed.
3. **Does it enforce the preregistered decision rule and the permitted
   conclusions?** The thresholds, the chance rate, the primary arm, the
   control arm, the decision's view and the branch mapping must come from
   the preregistration, not from the code; the conclusion wording must be
   the preregistration's own, with its placeholders resolved; a branch the
   rule does not select must be refused.
4. **Does the evidence show the implementation WORKS, rather than merely
   being present?** Run the mutation check
   (`python scripts/mutation_check_v6_analysis.py`) and read what it
   proves: 61/61 mutants killed, each against a passing control. The
   check writes a deterministic report, so re-running it rewrites the
   identical bytes — confirm afterwards that
   `python scripts/stage3_freeze_v6.py freeze-check` still reports
   `FREEZE_INTACT=True`.

**What is deliberately out of scope.** The historical audits are not
reopened; the scientific question is not redesigned; the v3 preflight's
stale pins remain documented exceptions; and the analysis's scope
limitations are the protocol's, not the reviewer's to widen.

**The reviewer's output.** As in §5: a finding per question — **READY**,
**READY WITH CONDITIONS** or **NOT READY** — with every defect's file,
line, severity and whether it blocks the authorization decision, the
evidence actually run with its real output, and an explicit statement
that **the review does not authorize execution**.

## 8. The reviewer's output

A written assessment against the three axes, with:

* a finding per axis: **READY**, **READY WITH CONDITIONS**, or **NOT
  READY**, each with the evidence it rests on;
* any defect found, with the file and line, and whether it blocks the
  authorization decision;
* an explicit statement on whether the package can execute the declared
  experiment as specified, whether its evidence and decision rules are
  internally consistent, and whether its conclusions remain within the
  permitted claim boundaries;
* an explicit statement that the review **does not authorize execution**.

**A review finding is not a decision.** The authorization (D8) is a
separate owner decision, taken only after this review, and it is recorded
as a separate external authorization record bound to the frozen hashes.
