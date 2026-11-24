# INCIDENT — SLIC-R1 execution-phase defects (2026-11-25)

Two defects were found **after** the experiment executed. Neither altered a measured value,
and both are recorded here in full rather than repaired silently.

---

## INC-1 — scorer/executor frozen-file stem mismatch (analysis-phase defect)

### What happened

The executor writes the null arm's frozen **data** file with the stem `null` and its frozen
**sidecar** with the stem `null_uncertain`:

```
results/slic_r1_run/answers_frozen_null.json              <- data   (payload arm = "null_uncertain")
results/slic_r1_run/answers_frozen_null_uncertain.sha256   <- sidecar (names answers_frozen_null_uncertain.json)
```

The scorer resolved both from one stem (`answers_frozen_{arm}.json` /
`answers_frozen_{arm}.sha256`), so it looked for `answers_frozen_null_uncertain.json`, which
does not exist. **The scorer refused fail-closed with `REFUSED frozen_answers_present:
null_uncertain` and produced no analysis.** No label was joined and no number was computed
before the refusal.

### Cause

`scripts/slic_r1_execute.py` lines 122–128 name the null data file `answers_frozen_null.json`
but write the sidecar with the arm key `null_uncertain`. The scorer's lookup assumed the two
stems always agree.

### Why this is not a scientific defect and not a bound-artefact change

- The frozen **bytes** are intact and their digest is recorded in **two independent places**:
  the sidecar file and `execution_log.json` → `frozen_digests.null_uncertain`
  (`468215512ce00e972dec1c83bfd215e6b3a8f8636624a5a45d19b02d35b67035`). Both agree with the
  digest of `answers_frozen_null.json`.
- The **scorer is not digest-bound by the authorization**. The authorization names the
  preregistration, manifest, probe, executor, harness, unit-id set and population digest. All
  of those were re-verified as unchanged before and after the fix.
- The fix touched **only the reader's file lookup**, and added a new integrity check
  (the payload's own `arm` field must equal the requested arm). No scoring logic changed.

### Fix

`scripts/slic_r1_score.py` now resolves the data stem and the sidecar stem separately and
binds the payload to its arm.

### Evidence that nothing moved

`.pre_scorer_fix_hashes.json` records the sha256 of every evidence file **before** the fix.
After the fix, all seven pre-existing evidence files are **byte-identical**
(`answers_frozen_null.json`, `answers_frozen_null_uncertain.sha256`,
`answers_frozen_probe.json`, `answers_frozen_probe.sha256`, `answers_frozen_slic.json`,
`answers_frozen_slic.sha256`, `execution_log.json`). The only new file is `analysis.json`,
produced by the scorer.

### Test-coverage gap (declared, not repaired here)

The validation suite (8 checks, 40 tests) exercised the scorer's **tampered-freeze refusal**
path but never its **successful read path against executor-written filenames**. That is why
the mismatch survived preparation. The R1 package is frozen, and the protocol document
`docs/SLIC_R1_PREREGISTRATION.md` quotes the sha256 of `tests/test_slic_r1_harness.py`; editing
the test file now would make that published hash stale and the protocol document may not be
modified under this authorization. The regression test is therefore declared as a required
change for the next protocol version rather than applied retroactively.

---

## INC-2 — derivation-count metrics were not captured (reporting gap)

### What happened

The runner copied two cost counters from the certificate metrics using the key names
`n_derivations` and `n_ground_instances`. The kernel's certificate actually uses
`derived_literals` and `ground_rule_instances` (plus `proof_steps`, `closure_iterations`,
`closure_size`, `body_matches`). Both copied fields are therefore `null` in all 373 frozen
answer records.

### What this costs

- `elapsed_cpu_seconds` and `certificate_bytes` **were** captured correctly and are usable.
- The **grounding cost** is still fully reportable from the frozen preregistration manifest,
  which recorded `ground_rule_instances` per unit at protocol freeze (parse-only, before any
  inference).
- The **derivation counts** (`derived_literals`, `proof_steps`) are **not recoverable**: only
  each certificate's digest was frozen, not its body, and re-running the kernel would be a
  second execution, which the protocol forbids.

### Classification

A **capture defect in a secondary metric**, not a scientific failure and not an execution
failure. It affects the cost-vs-complexity axis only, and is reported as NOT RECORDED rather
than estimated. The scientific verdicts are unaffected: they depend on judgments,
classification and certificate verification, all of which were captured.

---

## Neither defect changes the verdicts

The primary endpoint, H1–H5, the null control, the recursion probe and the stratum results
are computed from the frozen answers, whose bytes are provably unchanged. The cost table in
the execution report is assembled from the frozen answers (CPU, certificate bytes) and the
frozen manifest (grounding), with the derivation-count row explicitly marked NOT RECORDED.
