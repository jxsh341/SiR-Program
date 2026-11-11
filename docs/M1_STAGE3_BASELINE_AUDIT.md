# M1 Stage 3 Gate 1 — Baseline Audit

**Baseline commit:** `1c526b8` (verified ancestor of HEAD at package time) · **Date:** 2026-11-11
**Scope:** Hybrid Integration Prototype only. ALS (`artificial_cns`) and Icarus (`fly-cognition@8a757c7`, tree verified clean) untouched.

## Architecture at baseline (verified against source, not assumed)

| component | file | state |
|---|---|---|
| Nine-stage coordinator loop, bounded replans | `src/m1/coordinator.py` | built, tested |
| Deterministic env M1-GRIDFETCH 9×7, key→door→resource→goal, `state_hash()` ground truth | `src/m1/environment.py` | built, tested |
| Hash-chained journal | `src/m1/journal.py` | built, chain verified |
| `cognitive_state.v1` + `als_inspection` + `icarus_retrieval` (owner-labelled, separate) | `src/m1/state.py` | built, tested |
| Real ALS port: checkpoint inspection (`SystemHandle`, step 3200) **and** live snapshot inspection (ALS-M1-LIVE-INSPECT/1.0, capture at each stage-2 boundary, staleness-labelled, read-only verified) | `src/m1/real_als.py` | integrated, real-substrate tests pass |
| Real Icarus port + ICA-M1-1 location mapping pinned to `8a757c7`, per-cue acquire/retrieve, frozen 41.5 Hz | `src/m1/real_icarus.py`, `src/m1/location_mapping.py` | integrated, real-substrate test passes (n=1 regime) |
| Reference ports + 7-condition matrix, ALL PASSED on reference substrate | `src/m1/reference.py`, `src/m1/experiment.py` | loop-level evidence only |
| Cross-process resume, impossible-task stop-and-report | `resume_worker.py`, `persistence.py` | coordinator/environment continuity verified |

## Open decisions read before design (exact definitions, `docs/SIR_M1_OPEN_DECISIONS.md`)

- **OD-4 (chosen (a)):** coordinator reasoning for M1 is the **explicit deterministic dependent-step processor**; learned reasoning (b) is research, not M1. → Criterion B is attributed to the coordinator, never to ALS/Icarus.
- **OD-10 (chosen (a)):** criteria A/D run **only inside the characterized acquisition regime** (GNG521-class cue → 1-hop, P2 8/8); no reversal required (NEGATIVE), no broader regime. → Stage 3 uses the per-cue location path; full-drive acquisition is forbidden (guard fires: 163,356 > 150,000).

## Four-way classification

| status | items |
|---|---|
| **Already demonstrated** | reference-substrate A–E 5/5 with discriminating negative controls; cross-process resume equivalence; impossible-task handling; ALS live inspection read-only (digest invariance + uninspected-twin equivalence); Icarus ICA-M1-1 mapping separability + n=1 association (84.0 Hz vs 41.5, wrong-cue 0.0, 5/5 blank stability, guard silent); Stage 2 real-substrate location test (acquire→retrieve→wrong-cue→blanks) |
| **Integrated but not independently qualified** | real ALS + real Icarus inside the loop (component tests pass; the full 5-criterion matrix on real substrates has never run) |
| **Proposed but untested** | Stage 3 real-substrate matrix (this package preregisters it; not executed); Icarus n=8 replication (reviewed, 8 corrections, NOT executed) |
| **Not demonstrated** | real-substrate A–E; persistent memory beyond coordinator journal; general/episodic memory; general reasoning; replicated acquisition; Level 2 |

## Known limitations carried into Stage 3 (unchanged)

1. Full real-substrate matrix never executed. 2. Icarus n=8 is historical report-only; raw JSON artefacts unrecoverable; authorization unresolved — cannot be promoted to confirmatory evidence. 3. Full-drive acquisition triggers the guard → per-cue path only. 4. ALS in-loop learning is episode-feature port-stepping — explicit limitation. 5. Coordinator reasoning explicit/deterministic (OD-4a). 6. No general reasoning/episodic memory/replicated acquisition claims.

Historical reports were not rewritten; Stage 2 verdict B is preserved.
