# The reversal evidence-handling incident

**Date:** 2026-11-09, between 11:02 and 11:18 (SAST)
**Status:** closed; no result was lost; the raw evidence for run 0 is being regenerated as NEW evidence.

## What happened

While re-deriving the `reversal` verdict from the stored receipts, I added a
`--reuse` flag to `prototypes/cadence_bench_reversal.py` and introduced an
ordering bug in it:

```python
out_path = RESULTS / f"cadence_bench_{args.suite}_run{i}.json"
if out_path.exists():
    out_path.unlink()          # <-- the receipt is deleted here ...
...
if args.reuse and out_path.exists():
    ...                        # <-- ... and only checked here
```

The receipt was removed *before* the reuse check, so the first invocation
deleted the 500-life run-0 receipt and started recomputing it. The invocation
was then killed by the tool timeout at 420 s, so the recomputation was aborted
as well.

## What was deleted, and what it was NOT

| artefact | fate | recoverable? |
|---|---|---|
| `cadence_bench_reversal_run0.json` (500 lives, 970 507 bytes, written 2026-11-09 09:44:13) | **deleted** at ~11:03 | **no** - it was never committed, and it is not in any git object |

The deleted file is gone. What exists now in its place is **new raw evidence
from a later recomputation**, with its own timestamp and its own digest. The
two are not the same artefact and are not interchangeable: the incident record
distinguishes **recovered analytical evidence** from **recovered original raw
evidence**, and only the former was recovered.

## What survived

| artefact | sha256 (first 16) | written |
|---|---|---|
| `cadence_bench_reversal_run1.json` (500 lives) | `31b628b4d97cab56` | 2026-11-09 11:01:37 |
| `cadence_bench_reversal_run1_backup.json` (byte-identical copy) | `31b628b4d97cab56` | 2026-11-09 11:17:59 |
| `cadence_bench_reversal_raw1.json` (the job's first complete verdict) | `55efb0a5f37a1b40` | 2026-11-09 11:02:47 |
| `cadence_bench_reversal_INVALID_seedset.json` (the earlier wrong-life-set attempt) | `f18e55728a53a9d2` | 2026-11-09 08:27:23 |

The raw verdict is the important survivor: it contains **run 0's complete
comparison against the published receipt** (17 525/17 749 exact, 46/46 gate
paths exact) and the local-reproducibility verdict (the two runs identical
row-wise and gate-wise), all computed by the job before the deletion. The
analytical result was therefore never lost - only the file.

The two runs also agree with each other in their comparisons: run 0 and run 1
produce *identical* counts against the published receipt (17 525/17 749 rows
exact, 46/46 gates exact, 20 and 16 one-sided paths), which is independent
confirmation that the recorded analysis was sound.

## The fix

A receipt is now removed **only** when it is about to be recomputed - the
unlink sits immediately before the actual run, after the reuse check:

```python
if args.reuse and out_path.exists():
    ... reuse and continue ...
print(f"[reversal] run {i+1}/{args.runs}")
if out_path.exists():
    out_path.unlink()          # only now, immediately before recomputation
```

## The rule this produced

**A destructive step must be ordered after the check that protects the thing
it destroys.** In an evidence pipeline, "reuse if present" and "replace if
present" are mutually exclusive; the file's existence must be tested *before*
any path that can remove it. And a file that has not been committed is not
recoverable - an evidence artefact that matters must be committed as soon as
it is produced, not at the end of the session.

## The three records, kept separate

| # | record | sha256 (first 16) | written | status |
|---|---|---|---|---|
| 1 | the original run-0 raw receipt (500 lives) | - | 2026-11-09 09:44:13 | **unrecoverable** - deleted, never committed |
| 2 | the original **analytical** verdict | `55efb0a5f37a1b40` | 2026-11-09 11:02:47 | **preserved** - holds run 0's complete comparison |
| 3 | the **regenerated** run-0 receipt | `0dec28de7a7d6c71` | 2026-11-09 13:03:49 | **new evidence** - 970 920 bytes, independently timestamped and hashed |

The regenerated receipt is not a restoration of record 1. It is a different
file, produced later, under different operational conditions.

## The regenerated run is ALSO a control

The regenerated run took **105.8 minutes** against the original's 77.6, because
the IPC conformance suite was competing for the machine - an operational
failure to maintain resource isolation, recorded as such.

It also supplies a control the original did not have. Its comparison against
the published receipt is **identical** to the original's:

| | regenerated run | original run |
|---|---|---|
| row metrics exactly equal | 17 525 / 17 749 | 17 525 / 17 749 |
| paths only in the rerun | 20 | 20 |
| paths only in the published | 16 | 16 |
| gate paths exactly equal | 46 / 46 | 46 / 46 |

So the divergence is **not** an artefact of machine load. It is a property of
the evaluated environment, not of contention - and the two runs remain
identical row-wise and gate-wise with respect to each other, so local
reliability holds even when one of them ran under contention.

## Artefacts

- `prototypes/results/cadence_bench_reversal_run0.json` - record 3, the
  replacement raw evidence: sha256 `0dec28de7a7d6c71`, written
  2026-11-09 13:03:49 (regenerated, not recovered)
- `prototypes/results/cadence_bench_reversal_run1.json` - the surviving run 1
- `prototypes/results/cadence_bench_reversal_raw1.json` - the first complete
  verdict, holding run 0's comparison
- `prototypes/results/cadence_bench_reversal_INVALID_seedset.json` - the
  earlier wrong-life-set attempt, kept for the audit trail
