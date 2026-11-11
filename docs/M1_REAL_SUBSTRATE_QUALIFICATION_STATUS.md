# M1 — Real-substrate qualification status (2026-11-11, Stage 2)

## Verdict: **B — INTEGRATED WITH EXPLICIT LIMITATIONS**

Both new subsystem interfaces are integrated, tested against the real
implementations, and journalled with full provenance. Two documented
limitations prevent full qualification readiness:

1. **Icarus location-association evidence is n=1 exploratory.** The n=8
   protocol has 8 required corrections and has NOT been executed (WP F);
   execution needs the Icarus agent's corrected protocol + explicit user
   authorization. Criterion A/D claims on the real substrate stay conditional
   on that replication.
2. **The full real-substrate 5-criterion matrix has not been executed.** It is
   prepared (plan §6) and gated on explicit user authorization. The reference
   matrix passes 5/5 with controls; that is loop-level evidence only.

## Passed (real substrate, this stage)

| test | result |
|---|---|
| ALS live-inspection contract tests 1–6 (real ALS, `artificial_cns@55d7086`) | PASS — capture identity, query schemas, unsupported queries, staleness, digest invariance, uninspected-twin equivalence, checkpoint coexistence |
| Icarus location mapping: determinism, cue-identity pin to `8a757c7`, threshold semantics | PASS (fast) |
| Icarus **real substrate** location acquire → retrieve (≥41.5 Hz) → wrong-cue (<41.5 Hz, no association) → 5 blank trials (hash unchanged, retrieval persists); innate baseline 0.0 Hz on pristine substrate for all four cues | PASS (opt-in `M1_REAL_TESTS=1`, Icarus venv, seeds 3_500_000+) |
| Coordinator integration: ALS live inspection journalled at stage 2; Icarus retrieval journalled at stage 3; state attribution separate; journal chain valid; combined end-to-end run completes | PASS |
| Reference matrix re-run after fixes | ALL PASSED (`prototypes/results/m1_experiment.json`) |
| Full test suite (`pytest tests/`) | PASS (16+ in the new files; 1 real-substrate test opt-in) |

## Fixed Hybrid-side blockers this stage

- `experiment.py` journal `kind=` collision (was crashing the full reference
  matrix) — fixed; matrix re-run green.
- Missing `location_mapping` import in `real_icarus.py` — fixed.
- Live-query dataset dims (live model is 6-dim, checkpoint 16-dim) — builder
  parameterised; pinned in tests.

## Outstanding blockers

- WP F: Icarus n=8 corrected protocol (external, Icarus agent) — gates any
  replicated-acquisition claim.
- Real-substrate full matrix execution — gated on user authorization.
- Full-drive Icarus acquisition still fires the stability guard (163,356 >
  150,000, Stage 1 finding) — recorded, not retried; the location path uses the
  validated per-cue protocol.
- ALS in-loop training remains port-stepping on episode features, not a full
  ALS training run — stated as a limitation in any qualification report.

## Not claimed

Level 2, general reasoning, general episodic memory, replicated acquisition
(n=8), unrestricted autonomy. Coordinator competence is not attributed to ALS
or Icarus; neural readouts are not credited with reasoning.
