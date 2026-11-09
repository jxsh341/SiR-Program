# Cadence reconnaissance — formal close-out

Status: **CLOSED as a reconnaissance phase. Cadence is retained as an isolated
research candidate. G3 (integration) remains UNAUTHORISED.**

This document is the single authoritative summary of what the Cadence
evaluation established and what it did not. It exists so that the next phase
(ALS + Icarus) does not re-litigate it, and so that any future Cadence work
starts from the evidence rather than from the version string.

---

## 1. Final evidence table

| Dimension | Final evidence | Verdict |
|---|---|---|
| Source provenance | Producing commits identified and manifest-verified (`3aa93ad3` for recall, `5af776ba` for the 2026-10-05 reversal receipt, `45e48cf9` for the 2026-10-06 reversal receipt) | **established** |
| Recall — historical reproduction | 624/624 metric paths exact, zero deviation, identical gate vectors | **exact** |
| Reversal — historical decision reproduction | Exact against **both** receipts (`passed: true`, all gate vectors identical on every exposure) | **exact** |
| Reversal — trajectory reproduction | Partial. `live` arm 50/50 exact on both receipts; `defaults` arm 13/50 (10-06) and 28/50 (10-05) exact. Discrepancy present against **two independently identified source states** | **arm-specific limitation** |
| Local equilibrium — historical reproduction | Unverifiable: the shipped receipt pins 46 source hashes that match no commit in the released history (630 candidates checked) | **unverifiable** |
| Recall — competence | Fail: 3/39 founder pairs pass, accuracies 0.458–0.500 against a 0.8 threshold | **fail** |
| Reversal — competence | Pass at decision level; fails trajectory robustness | **pass (decision level)** |
| Local equilibrium — competence | Fail: neither the upstream's own predeclared acceptance criterion nor ours was met | **fail** |
| Local equilibrium — local reliability | Pass (locally reproducible and protocol-conformant) — a **separate** property from its historical reproduction and from its competence | **pass (local only)** |
| IPC conformance — mocks | 15/15 | **pass** |
| IPC conformance — real participant | 9/9 against an actual Cadence brain (`prototypes/results/cadence_ipc_conformance_real.json`) | **pass** |
| Incremental value over ALS | Not tested | **not tested** |

## 2. The two distinctions that must not be conflated

**Established vs hypothesised.** The evidence establishes an **arm-specific
reproducibility limitation**: the `defaults` arm's trajectories do not transfer
to this host, deterministically, against two source states, while the `live`
arm and every gate do. It does **not** establish the underlying mechanism.
Platform-level floating-point behaviour interacting with a compounding process
(the 2×2 environment × parallelism matrix ruled out python/numpy version and
worker count) is the **leading remaining hypothesis**, not a proven cause.

**Interface readiness vs component readiness.** 9/9 real-participant IPC
conformance establishes that the protocol accommodates Cadence's actual `step`
and `settlement` semantics. A component can implement an interface correctly
and still be unsuitable for the system using it. IPC conformance resolves
none of: trajectory portability, recall competence, local-equilibrium
competence, incremental value over ALS, or whether Cadence's settlement and
refusal behaviour improves the integrated system.

**Three separate local-equilibrium properties.** Its historical reproduction
is *unverifiable* (missing source state); its *local reliability* is a pass;
its *competence* is a fail. These are three different claims and are recorded
separately.

## 3. G3 remains unauthorised

§9.8 is not relaxed. The strongest positive evidence is reversal competence,
but it comes with an unresolved trajectory discrepancy in the `defaults` arm —
the arm most relevant to relying on Cadence's ordinary released behaviour.
An isolated, explicitly labelled research arm could in principle investigate
the discrepancy, but since §9.8 makes trajectory resolution or bounding a
prerequisite, that experiment remains unauthorised until the prerequisite is
met.

## 4. Standing provenance rule (permanent, project-wide)

A published version identifier alone is **insufficient** to establish
experimental provenance — two receipts both claiming `cadence: 0.74.0` pin
different source states (52/56 files match, four differ).

The minimum provenance identity for any external evaluation is:

```
version + producing commit + source-manifest digests + protocol digest + execution environment
```

This rule applies to every future external system evaluated by this project,
not only to Cadence.

## 5. Evidence-handling rules that survive the phase

- The original raw run-0 reversal receipt is **unrecoverable**; the analytical
  verdict is preserved; the regenerated receipt is **new** evidence,
  independently timestamped and hashed. Recovered analytical evidence is not
  recovered original raw evidence.
- Receipts are deleted only by a corrected, explicit procedure, and invalid
  artefacts are preserved rather than quietly replaced.
- Contention does not change the reversal rows (a contended run produced
  identical comparison counts) — but run-time fields remain excluded from
  behavioural equality and are checked against budget records separately.

## 6. Licensing position

Cadence is GPL-3.0. All work here is a research prototype: the upstream is
imported and run in its own worktree/process, no upstream source is copied
into this repository, and no combined distributable is produced. This position
is unchanged by the close-out.

## 7. What happens next

The Cadence reconnaissance phase is **formally closed**. Cadence is retained
as an isolated research candidate in `third_party/` (gitignored worktrees,
reference state in `provenance/`). Attention returns to **ALS and Icarus**,
whose frozen architecture is **not changed** by anything in this phase.

Reopening conditions for Cadence, all of which must be evidenced:
1. the `defaults`-arm trajectory discrepancy is resolved or bounded;
2. at least one competence beyond reversal decision-level is demonstrated;
3. incremental value over ALS is tested on a task where ALS alone is
   insufficient, with the identifiability gate armed.

## 8. Artefact index

| claim | artefact |
|---|---|
| Recall exact reproduction | `prototypes/results/cadence_bench_recall_*.json` |
| Reversal decision + trajectory split (10-06) | `prototypes/results/cadence_bench_reversal_run*.json`, `provenance/REVERSAL_EVIDENCE_INCIDENT.md` |
| Reversal scoped reproduction (10-05) and side-by-side | `prototypes/results/cadence_divergence_1005_s{1,2}_w11.verdict.json`, `prototypes/results/cadence_scoped_comparison.json` |
| Local equilibrium verdicts | `prototypes/results/cadence_bench_local_equilibrium*.json` |
| Environment × parallelism matrix | `prototypes/results/cadence_divergence_probe_*.json` |
| IPC protocol | `docs/CADENCE_IPC_PROTOCOL.md` |
| Mock conformance 15/15 | `prototypes/results/cadence_ipc_conformance.json` |
| Real-participant conformance 9/9 | `prototypes/results/cadence_ipc_conformance_real.json` |
| Preregistration and decision rules | `requirements/CADENCE_BENCHMARK_PREREGISTRATION.md` |
| Provenance and reference state | `provenance/CADENCE_PROVENANCE.md`, `provenance/CADENCE_REFERENCE_STATE.md` |
| Narrative | `HYBRID_ARCHITECTURE_REPORT.md` §36–§39 |
