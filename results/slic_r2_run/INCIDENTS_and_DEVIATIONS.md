# INCIDENTS AND DEVIATIONS — SLIC-R2 execution (2026-11-25)

Four events are recorded here in full rather than repaired silently. None changed a
preregistered verdict; two are analysis-phase defects, one is a declared limitation of the
frozen taxonomy, and one is a design weakness in the authorized package.

---

## INC-3 — analyser required a sidecar the executor does not write (analysis-phase defect)

### What happened

`scripts/slic_r2_analyze.py` reads each frozen answer file with
`read_frozen(run_dir, name, arm)`, which required **both** the data file and a sibling
`*.sha256` sidecar. The executor writes sidecars for the **suite** and **null** arms, but
records the three **repeat-pass** digests in `execution_log.json → frozen_digests`. The
analyser therefore refused, fail-closed, with:

```
REFUSED frozen_answers_present: diagnostic
```

No label was joined and no number was computed before the refusal.

### Cause

An assumption that every frozen file has a sidecar. The executor's authoritative digest
record is `execution_log.json`, and for the three passes it is the *only* place the digests
are written.

### Fix and why it is not a bound-artefact change

The fix is in the **reader** (`scripts/slic_r2_analyze.py`), which is **not digest-bound by
the authorization**. The authorization names the preregistration, manifest, suite, executor,
harness, diagnostics module, unit-id set and population digest; all nine were re-verified as
unchanged after the fix. The reader now accepts the digest from the sidecar **or** from the
executor's authoritative record, and still verifies: the file digest, the payload's internal
answers digest, and the payload's arm binding.

### Evidence that nothing moved

`.pre_analyzer_fix_hashes.json` records the sha256 of every evidence file **before** the fix.
After the fix, **all nine pre-existing evidence files are byte-identical**
(`diagnostics_pass1/2/3.json`, `execution_log.json`, `null_frozen.json`, `null_frozen.sha256`,
`repeatability.json`, `suite_frozen.json`, `suite_frozen.sha256`). The only new artefacts are
`analysis.json`, `certificate_archive.json` and `certificates/`.

### Test-coverage gap (declared)

The R2 validation suite exercises the analyser's successful read path against
executor-written files (`v7_successful_read_path`), but it exercised a *sidecar-bearing*
file. The gap is that the **pass files have no sidecar**. A regression test that reads a
pass file through the execution-log digest path is required in the next protocol version.

---

## INC-4 — the frozen taxonomy does not characterise the COMPLEMENT of a negated query
(declared limitation of the frozen analysis)

### What the preregistered analyser does

For a unit whose conclusion was not derived, the analyser finds rules whose **head matches
the query literal**, including its polarity, and classifies the blocker among them. For a
**negated** conclusion `¬q(a)` it therefore looks for rules with head `¬q(x)`.

### The gap, measured

**35 of the 72 failures have a negated query literal.** For all 35, the preregistered
analyser reported `NO_CANDIDATE_RULE`. But for **20 of those 35**, the **complement** `q(a)`
*does* have candidate rules — rules whose body is not satisfied — which the preregistered
analyser did not examine, because it reasoned only about the query literal.

> **CORRECTION (2026-07-25).** This note originally said "for **25** of those 35". That
> conflated two denominators. **25** is the number of the **57** `NO_CANDIDATE_RULE` failures
> with complement candidates (20 negated-query + 5 positive-query units whose complement is a
> negated literal). For the **35 negated-query** failures the correct figure is **20**, and the
> remaining **15** have no complement candidates either. Recomputed independently by two
> methods (R2 diagnostics and R3 polarity), which agree on every unit. No stored result, cause
> count or endpoint verdict changed; only this interpretive number was wrong.

For a negated conclusion, SLIC's judgment depends on both literals: `¬q(a)` in the closure
gives True, `q(a)` in the closure gives False, neither gives Uncertain. A complete diagnosis
of "why was `¬q(a)` not derived" must therefore examine **both** the query's and the
complement's candidate rules. The frozen taxonomy does not.

### What this means for the result

- The preregistered decomposition stands **as executed** — it ran unchanged, assigned exactly
  one cause to every unit, and produced no unclassified unit and no defect cause.
- It is a decomposition of the **query literal's** derivation. For the 35 negated-query
  failures it does **not** characterise the complement's chain.
- **The headline "79.2% NO_CANDIDATE_RULE" must NOT be read as "the conclusion is
  unreachable" for the negated subset.** For **20** of those units the complement's rule chain
  exists and is simply unsatisfied, which is a different failure mechanism. For the other 15
  the reading stands in both polarities.
- The controls show the analyser is not broken in general: of the **36 negated-query
  controls**, **34** were correctly classified `COMPLEMENT_DERIVED` (and 2 `DERIVED`) —
  i.e. when the complement *is* derivable, the analyser identifies it. The limitation bites
  only in the failure case.

### Why this was not "fixed"

The owner required the frozen taxonomy and the preregistration to be preserved, and the
reviewer required the taxonomy to be settled **before** execution rather than changed after
seeing results. Re-running the decomposition with complement-aware logic would be exactly
the post-hoc taxonomy change both instructions forbid. The finding is therefore **reported as
a declared limitation with quantified evidence**, and it is the first item for the next
protocol version's taxonomy refinement.

---

## INC-5 — the internal repeat-pass worker does not itself check the authorization
(design weakness in the authorized package)

### What it is

`scripts/slic_r2_execute.py --pass-only --pass-id N` is the internal worker that performs one
repeat execution. The **parent** process performs the authorization gate; the worker mode
does not.

### Consequence

The worker could be invoked directly to run the diagnostic arm without an authorization
record, writing to a caller-chosen directory.

### Why the run is nevertheless sound

- The parent's gate ran first and passed; the workers were spawned by the parent.
- The worker writes only `diagnostics_pass{N}.json` into the output directory.
- The parent refuses to run if the output directory already exists, so a pre-populated
  directory blocks the authorized run rather than contaminating it.
- **Post-execution verification**: the digests recorded in `execution_log.json` were compared
  against the actual files after the run, and the independent certificate archive reproduced
  **144/144** semantic certificate digests, so no pass file was tampered with.

### Disposition

Reported, not repaired: repairing it would change the executor's digest and invalidate the
authorization the owner granted for this exact file. It is carried to the next protocol
version, where the worker must verify the authorization itself.

---

## Nothing else deviated

- **0 resource-limit events** across all 160 archived certificates.
- **0 malformed certificates** (every archived certificate carries a query, a closure and a
  saturated record).
- **0 certificate soundness violations** (`all_facts_in_closure`,
  `no_missing_fact`, `no_closure_incompleteness`, `judgment_consistent_with_closure` all held
  on all 144 diagnostic units).
- **0 cause disagreements** between the executed analysis and the independent re-analysis of
  the archived certificates.
- **144/144 semantic certificate digests** identical across the three independent process
  executions.
- R1's artefacts, the V6 freeze, the population, the taxonomy and the preregistration were
  not modified.
