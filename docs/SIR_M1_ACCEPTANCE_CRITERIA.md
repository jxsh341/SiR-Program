# SIR M1 — Acceptance Criteria (WP3)

**Status:** preregistration draft. Thresholds are fixed **here, before any run**, per WP3
§9. Changing them after observing results is a protocol violation. All five criteria
must pass individually and in the end-to-end episode (T1+obstacle+resume+T2).

Common: 5 preregistered seeds; per-seed deterministic; pass requires the stated outcome
on the stated number of seeds. Evidence artifacts: env event log, execution journal,
checkpoint ids, result JSON, subsystem snapshot ids.

---

## A. Integrated memory

- **Test:** T2 retention probe — after T1, present the cue; correct resource-location
  choice without re-presenting T1 inputs.
- **Primary metric:** T2 choice accuracy (correct location / trials).
- **Baseline:** stateless/memory-disabled condition. **Negative control:** shuffled-cue
  condition (cue unassociated with anything) — must fail. **Positive control:** direct
  re-presentation of the T1 observation (sanity that the location is choosable at all).
- **Pass threshold:** ≥ 4/5 seeds correct, **and** memory-disabled control ≤ 1/5,
  **and** shuffled-cue ≤ 1/5 (distinguishes genuine retrieval from leakage/fixed sequence).
  Icarus transfer is weak (WP2: P1 NEGATIVE-ACQUISITION, 4/6) and retrieval uses a single
  readout (MN9_L), so the shuffled-cue negative control is load-bearing, not optional.
- **Failure conditions:** any seed where the system re-asks for T1 inputs, or reads
  evaluator state, voids that seed.

## B. Multi-step reasoning (dependent operations)

- **Test:** T1 requires key→door→resource→delivery; each step's availability depends on
  the previous step's outcome.
- **Primary metric:** dependent-step success rate (fraction of required dependency
  chains completed), plus a probe where an intermediate result is externally perturbed
  — the later action must change accordingly.
- **Baseline:** single-step reactive policy. **Negative control:** planning-disabled
  condition must fail the perturbed-intermediate probe.
- **Pass threshold:** 5/5 seeds complete the full dependency chain; perturbed probe
  shows changed later action in 5/5 seeds.

## C. Goal-directed planning

- **Test:** plan artifact exists with ordered steps + preconditions; after the obstacle,
  a revised plan is produced and executed to completion.
- **Primary metric:** final objective success in T1 (env-verified) + obstacle handled
  (re-plan count ≥ 1 and ≤ 3, no repeated failed action).
- **Baseline:** planning-disabled greedy policy; random policy.
- **Pass threshold:** 5/5 seeds succeed end-to-end in T1 despite the obstacle;
  planning-disabled fails in ≥ 4/5 seeds.

## D. Adaptive learning

- **Test:** cue→location association formed during T1 changes T2 behaviour; measured by
  the A-probe response change vs pre-learning probe (CTR-EVAL-1 verification).
- **Primary metric:** behavioural response change on the learned cue (post − pre probe),
  per seed.
- **Baseline:** untrained control (no T1 exposure). **Negative control:** learning-disabled
  condition — must show no change.
- **Pass threshold:** significant response change in ≥ 4/5 seeds with learning enabled,
  and no change in ≥ 4/5 seeds learning-disabled.
- **Constraint:** learning must be Icarus-demonstrated local plasticity or ALS
  across-episode adaptation. The loop must **not** rely on B3 Arm B, which is unqualified.
  Run inside the characterized acquisition regime only (GNG521-class, P2 8/8; OD-10) —
  do **not** require reversal (Icarus reversal is NEGATIVE: coincidence waste) or transfer
  beyond the characterized regime.

## E. Continuity and self-regulation

- **Test:** kill at an action boundary; resume from checkpoint in a new process; then a
  staged failure (blocked route) must be detected and reported/re-planned, and a
  deliberately wrong assumption must be corrected.
- **Primary metric:** resume equivalence — resumed run's env `state_hash` trajectory
  identical to the uninterrupted twin; no completed action repeated; objective retained.
- **Baseline:** restart-from-scratch condition (loses objective/progress → must fail).
- **Pass threshold:** 5/5 seeds resume-equivalent; failure detected and re-planned in
  5/5 seeds; restart-from-scratch fails in ≥ 4/5 seeds.
- **Boundary discipline:** resume is exercised at **task/action boundaries** for the
  coordinator and at the **trial/episode** boundary for Icarus (segmented stepping is
  measured not spike-equivalent) and the **episode** boundary for ALS (RNG now captured;
  mid-episode recovery is by episode restart). A mid-episode Icarus resume is not
  claimed and must not be scored.

## Global

- **End-to-end:** all of A–E in one integrated run, 5/5 seeds.
- **Integration benefit:** full system must beat ALS-only, Icarus-only, and stateless
  conditions on at least the composite score in ≥ 4/5 seeds.
- Any criterion failing = M1 not achieved; report which, with artifacts.
