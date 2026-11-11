# M1 — Real-substrate qualification runner audit (Work Package D)

**Audit of:** `environment.py, coordinator.py, journal.py, state.py, ports.py,
reference.py, real_als.py, real_icarus.py, planner.py, persistence.py,
evaluation.py, experiment.py, scenario.py, resume_worker.py` — plus the new
`location_mapping.py` and the Stage 2 coordinator paths.

## D1 — End-to-end loop

Perception → state construction → memory retrieval → reasoning → planning →
action → evaluation/learning → continuity is implemented in
`coordinator.step_once` with bounded recursion (`config.max_steps_per_episode`,
`max_replans_per_step`). Feedback paths present: evaluation→planning (replan
on mismatch), learning→memory (`learned_associations_ref`), retrieval→reasoning
(`state.retrieved_memories` consumed in `_reason`), failure→state construction
(`stopped_reason`, stop-and-report), uncertainty→information gathering (the
perception feature vector includes `unresolved` obstacle count).

New in Stage 2: stage 2 now captures an ALS live snapshot at the
stage-2 boundary (journalled, staleness-labelled); stage 3 performs
location-aware Icarus retrieval when the resource is present (journalled with
mapping provenance). Both feed `cognitive_state.v1` under separate keys.

## D2 — Attribution

| capability | owner |
|---|---|
| working-memory maintenance, adaptive learning inside ALS | ALS (inspected via live snapshot; never credited to the coordinator) |
| cue→response associative memory, location-cue retrieval | Icarus (single MN9_L readout; location identity from cue id) |
| planning, replanning, goal management, stop-and-report | Hybrid coordinator |
| grid world dynamics, obstacles, perturbations, ground truth | environment |
| experiment orchestration, controls, resume | harness (`experiment.py`, `resume_worker.py`) |

The coordinator explicitly sets `authoritative_for_progress = False` on the
ALS state; the new `als_inspection` / `icarus_retrieval` blocks carry
`owner` fields. No neural readout is credited with reasoning.

## D3 — Controls (all retained)

memory-disabled, shuffled-cue, wrong-cue, learning-disabled, greedy planner,
random policy, perturbation, impossible-task/stop-and-report, resume-identical —
all still present in `experiment.py` and exercised by the reference matrix.
Stage 2 adds: unsupported-query probe on the ALS live interface, wrong-cue and
innate-baseline checks on the Icarus retrieval path.

## Defects found and fixed during the audit

1. `experiment.py` perturbation journal call passed `kind=` as a payload
   keyword, colliding with `ExecutionJournal.append(actor, kind, ...)` →
   `TypeError`. Fixed (`perturbation="lose_key"` as payload). This had been
   crashing the full reference matrix run.
2. `RealIcarusAssociativeMemory` location methods referenced
   `location_mapping` without importing it → `NameError`. Fixed.
3. Coordinator stage 2 recorded the env hash after the env had advanced
   (test-level attribution bug in the assertion, not the record). The record
   itself is taken at the stage-2 boundary and cross-checked against the
   journal.
4. Live ALS queries need a dataset with the LIVE model's dims (the port uses
   node_feature_dim=6; the checkpoint uses 16) — dataset builder now takes
   dims; tests pin this.

## Remaining blockers for the real-substrate matrix

- The real Icarus acquisition at full drive fires the stability guard
  (163,356 > 150,000 spikes) — the Stage 1 probe recorded this as a finding.
  The location-mapping path uses the validated per-cue protocol instead
  (cue + sugar drive, 20 trials), which does not fire the guard.
- Icarus n=8 protocol: reviewed, 8 corrections required, NOT executed
  (Work Package F — needs Icarus agent's corrected protocol + user
  authorization). The n=1 association result remains exploratory.
- Real ALS training inside the Hybrid loop is currently port-stepping on
  episode features (not a full ALS training run); qualification must state
  this precisely.
- The full real-substrate 5-criterion matrix has NOT been run (authorization
  gate, WP E).
