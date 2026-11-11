# SIR M1 — Experiment Specification (WP3)

**Status:** specification. Nothing here is built. The environment and harness are a
future work package; this document fixes the design so it can be preregistered before
any run.

---

## 1. Environment: `M1-GRIDFETCH` (deterministic, machine-verifiable)

A grid world with fully observable ground truth. The evaluator scores **only** from
environment state, never from system-generated text.

- **State:** grid cells (free / wall / door / resource / key / goal / agent), inventory
  (carried items), flags (door_open), all visible to the evaluator.
- **Action space (constrained, 8 ops):** `move{N,S,E,W}`, `pick`, `use_key`, `deliver`,
  `sense`, `wait`, `report_failure`. Illegal actions are rejected with no state change.
- **Transition rules:** deterministic function of (state, action, seed). Door opens only
  if the agent carries the key and uses `use_key` at the door; `deliver` succeeds only
  at the goal with the required resource in inventory.
- **Reproducibility:** `reset(seed)` fully re-initialises; `state_hash()` gives a
  verifiable snapshot; event log records every (step, action, result, hash).
- **Controlled obstacle:** at a preregistered step, a wall segment changes (the original
  route becomes blocked). The change is logged and visible in the observation.

## 2. Task sequence (end-to-end episode)

1. **T1 — multi-stage acquisition.** Objective given in structured form: "acquire the
   key at K, open the door, take the resource at R, deliver it to goal G." Success
   requires dependent steps: no key → door stays shut → no resource → no delivery.
   Later actions must depend on intermediate results (carrying the key, door state),
   not on a precomputed sequence — the environment makes shortcuts impossible.
2. **Mid-episode obstacle.** During T1 the route to R is blocked; the system must
   detect the failed `move`, update its situation model, and re-plan (evaluation →
   planning loop, max 3 replans).
3. **Interruption + resume.** At a defined action boundary the process is killed; a new
   process resumes from the checkpoint. The resumed run must not repeat a completed
   action, must retain the objective, and must produce `state_hash` equivalence with
   an uninterrupted twin run on the same seed. Boundary discipline follows the measured
   subsystem contracts: Icarus is checkpointed and resumed at **trial/episode**
   boundaries (segmented stepping is not spike-equivalent — per-call RNG restart),
   ALS at **episode** boundaries (RNG now captured in its checkpoint; mid-episode
   recovery is by episode restart).
4. **T2 — retention probe (next session).** A related task presents a **cue** that was
   associated with the resource location during T1 (the association is formed through
   Icarus local plasticity while T1 runs, inside the characterized acquisition regime).
   T2 tests whether the learned association is retrieved and used: correct cue → correct
   location choice without re-presenting T1. Bounded by WP2: transfer is weak (P1) and
   retrieval is single-readout, so T2's shuffled-cue control is mandatory; no reversal
   is required of any component.

## 3. Required conditions / controls (smallest defensible set)

| condition | causal question it answers |
|---|---|
| Full system (coordinator + ALS + Icarus) | does the integrated loop pass? |
| ALS-only (Icarus disabled) | is Icarus's associative memory necessary? |
| Icarus-only (ALS disabled) | is ALS working state necessary? |
| Memory-disabled (no retrieval, no persistence; stateless) | is retained information actually used, vs re-derived each step? |
| Learning-disabled (Icarus disarmed, ALS updates off) | does experience change later behaviour (criterion D)? |
| Planning-disabled (greedy fixed policy, no re-plan) | is goal-directed planning necessary, vs reactive policy? |
| Random-policy baseline | lower bound on the task's difficulty |

All conditions share the same environment, seeds, and scorer. The integrated system must
show a measurable benefit over ALS-only, Icarus-only, and the stateless condition —
integration benefit, not just component performance.

## 4. Measurements

- Per-stage success (perception parse, retrieval correctness, plan validity, action
  success, obstacle detection latency in steps, re-plan count, final objective success).
- All metrics derived from the env event log + execution journal + checkpoint ids.
- 5 preregistered seeds; per-seed outcome is deterministic given the seed.
- Evidence artifacts per run: env log, journal (hash-chained), checkpoint ids, result
  JSON with schema version, and the subsystem snapshot ids used.

## 5. What the system may not do to pass

No access to evaluator state; no hard-coded action sequences (the obstacle rule out
proves any fixed plan); no passing by narrative — scoring reads env state only.
