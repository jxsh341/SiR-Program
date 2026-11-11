# M1 Stage 3 — Experimental Matrix (criteria A–E + end-to-end + controls)

Full machine-readable form: `results/m1_stage3/preregistration.json` (`criteria`, `end_to_end`). Summary per criterion — hypothesis, unit, procedure, endpoint, controls, threshold, claim boundary — is in the prereg; the decisive design points:

## A — Integrated memory
- **Procedure:** T1 acquires the resource-location association through the per-cue Icarus path (8 independent acquisitions, seeds 4_000_000+); T2 (fresh session, new env seed) presents only the cue; success = correct location use with readout ≥ 41.5 Hz AND association registered AND above innate baseline.
- **Memory-type discrimination (required):** persistent association (Icarus footprint) vs ALS working memory (live snapshot, execution-version-bound) vs journal vs reconstruction-from-observation. Controls: memory-disabled, shuffled-cue (REPLACE not append), learning-disabled, observation-only reconstruction.
- **Thresholds:** ≥4/5 task seeds; memory-disabled ≤1/5; shuffled-cue ≤1/5. Substrate claim over 8 acquisitions with CP CI.

## B — Multi-step reasoning
- **Procedure:** key→door→resource→deliver chain (env-verified), plus perturbed-intermediate probe (lose key mid-chain) — later action must change.
- **Shortcut exclusion:** the answer must not be obtainable by single-step reactive policy; planning-disabled greedy and random must fail.
- **Attribution (OD-4a):** PASS is a **coordinator** result with real substrates in the loop; substrates' presence must not degrade the chain. Never attributed to ALS/Icarus.
- **Threshold:** 5/5 chains; 5/5 perturbation responses.

## C — Goal-directed planning
- **Procedure:** explicit objective; obstacle injected after planning (agent discovers by collision only); revised plan executed to completion; replan count ∈ [1,3]; no repeated failed action.
- **Controls:** greedy, random, perturbation-without-replanning.
- **Threshold:** 5/5 succeed despite obstacle; planning-disabled fails ≥4/5.

## D — Adaptive learning
- **Procedure:** before/after probe on the acquired cue (behavioural readout change), per independent acquisition; learning-disabled control shows no change. Per-cue GNG521-class regime only (OD-10a); full drive forbidden.
- **Secondary:** weight hash / footprint sha256, retention blanks (5 per rep, hash unchanged), no-port stability, wrong-cue and innate-baseline probes.
- **Threshold:** ≥4/5 task seeds verified change; learning-disabled none in ≥4/5; 8 acquisitions reported with CP CI.
- **Limitation carried explicitly:** ALS in-loop learning = episode-feature port-stepping; n=1 ICA-M1-1 is exploratory.

## E — Continuity and self-regulation
- **Procedure:** kill at action boundary → checkpoint → resume in a NEW process; compare with uninterrupted twin (trajectory + final `state_hash` identical, 0 repeated completed actions); staged failure detected and re-planned; impossible variant → `GOAL_UNREACHABLE` stop-and-report.
- **Controls:** restart-from-scratch (must fail ≥4/5), uninterrupted twin, reachable same-seed control.
- **Boundary discipline:** coordinator/environment continuity only; no mid-episode neural-simulation recovery claimed (ALS episode boundary; Icarus trial/episode boundary, segmented stepping not spike-equivalent).

## End-to-end
All five in one integrated run, 5/5 seeds, plus integration benefit (full system > ALS-only, Icarus-only, stateless on composite in ≥4/5). Task spec: `M1_STAGE3_END_TO_END_TASK_SPECIFICATION.md`.

## Condition inventory (execution-gated)

main A–E ×5 env seeds; E2E ×5; controls per criterion as listed; acquisition conditions ×8 reps; probes per seed manifest. No condition may be added, replaced, or repeated after Gate 2 authorization without a new preregistered condition.
