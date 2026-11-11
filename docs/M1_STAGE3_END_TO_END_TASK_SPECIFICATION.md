# M1 Stage 3 — End-to-End Task Specification

**Task:** unfamiliar multi-stage resource acquisition and delivery on an M1-GRIDFETCH variant (9×7, seeded layout, env seeds 100–104 — the reference matrix's 0–4 are historical).

## Required capability sequence (all five criteria in one run)

1. Interpret the objective and its constraints (structured objective; no world knowledge — OD-6).
2. Construct a representation of the environment (agent's `known_grid`; obstacles discovered by collision, never by reading ground truth).
3. Retrieve relevant prior information (Icarus location association via the ICA-M1-1 mapping; ALS live snapshot for within-episode state — owner-labelled).
4. Identify dependencies (key → door → resource → deliver).
5. Construct a multi-step plan (ordered steps + preconditions, journalled).
6. Execute through the constrained action interface.
7. Encounter the injected obstacle that invalidates part of the plan.
8. Detect the failure (evaluation → state construction feedback).
9. Replan (bounded; 1–3 replans).
10. Complete the objective.
11. Cross an execution boundary (checkpoint + new-process resume) with goal/plan/progress preserved and no repeated completed action.
12. In T2, show the learned association influences behaviour (retrieval above frozen threshold; controls fail).

## Machine-verifiable success (the ONLY accepted evidence)

- env objective flag set + final `state_hash()` recorded;
- journal chain valid (`verify_chain()`), events in the required order with owner labels;
- 0 repeated completed actions (keyed on (op, position) of completing ops);
- resume twin: identical post-resume trajectory and final hash;
- T2 retrieval: readout_hz ≥ 41.5 AND association_registered AND > innate baseline AND guard not fired;
- negative controls fail as preregistered.

A natural-language explanation is not evidence. The evaluator (`evaluation.py`) reads ground truth only.

## Environment interface

`GridFetchEnv` exposes: observation (agent position, known grid, inventory, objective), constrained actions (move×4, pickup_key, unlock_door, pickup_resource, deliver), event log, `state_hash()`, seeded reset, obstacle-injection and perturbation hooks, `impossible` variant. Ground truth is available to the scorer only; the coordinator plans over `known_grid()` (Stage 1 defect fix, preserved).
