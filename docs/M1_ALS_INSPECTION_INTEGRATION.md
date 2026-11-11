# M1 — Real ALS inspection integration

**Status:** integrated and tested (182 passed, 2 skipped) · **Scope:** the delivered
ALS query API only — ALS source untouched.

---

## 1. What the delivered API actually is

Read from `artificial_cns/src/artificial_system/inspection.py` (M1-b,
TECHNICAL_REPORT §10) — not assumed:

| method | semantics | read-only? |
|---|---|---|
| `SystemHandle.load(path, node_feature_dim, edge_feature_dim, num_actions, num_nodes, map_location)` | rebuilds the model from the checkpoint's embedded config; legacy checkpoints lack `model_dims`, so dims must be passed explicitly | yes |
| `summary()` | execution summary stored with the checkpoint (step, seed, num_parameters, env_info, extra) | yes |
| `probe(dataset, delay=0, batch_size=16, marker_dim=2, generic_blank=None)` | registered task-accuracy probe (`evaluation.graph_classification.probe_dataset`) | `@torch.no_grad()` |
| `inspect_state(dataset, delay=3, batch_size=50, marker_dim=2, generic_blank=None, lam=1.0, seed=0)` | trial-point state capture + held-out decode at `post_present`/`pre_response`, state norms, accuracy (`evaluation.state_content`) | `@torch.no_grad()` |

The dataset shape those queries consume is `ConnectivityDataset`
(`data/graph_tasks.py`): `.graphs` (list of `data.schema.GraphData`),
`.labels` (long tensor in {0,1}), `__len__`.

**Nothing else is exposed.** Queries outside
`{"load", "summary", "probe", "inspect_state"}` are returned as
`{"supported": False, ...}` by `RealALSWorkingMemory.unsupported_query` —
documented, never simulated.

## 2. How it is wired into the coordinator

`src/m1/real_als.py`:

- `RealALSWorkingMemory.attach_inspection_handle(checkpoint_path, **dims)`
  loads the delivered `SystemHandle` for a real checkpoint
  (`results/base/seed_000/checkpoint.pt`; dims 16/4/2/100 come from that
  checkpoint's own `config.graph.*`).
- `inspection_summary()` / `inspection_probe(dataset)` / `inspection_state(dataset)`
  are thin, labelled wrappers over the delivered methods.
- `build_history_dataset(feature_history, labels)` builds the
  `ConnectivityDataset` shape from the coordinator's episode observations
  (one graph instance per observation, marker channels zeroed as the ALS
  expects, binary progress label).
- `inspect_state()` — the `WorkingMemoryPort` method the coordinator calls in
  stage 2 (`coordinator.py:225`) — now returns a two-layer report:
  `live_state` (the stepping session's norm/steps) and `checkpoint_handle`
  (the delivered handle's summary), plus `authoritative_for_progress: False`.

So the coordinator's own inspection pathway now carries **actual ALS
inspection output**, and the cognitive state records it as
`working_memory.inspect`.

## 3. Verification (tests/test_m1_als_inspection.py)

1. **The delivered API is used as delivered** — the attached handle is a real
   `SystemHandle`; `summary()` returns step 3200, seed 0, 42 947 parameters;
   `inspect_state` on a 5-instance history dataset returns state norms per
   trial point, decode metrics and accuracy; `probe` returns a dict.
2. **Inspection does not change model state** — a SHA-256 over all model
   parameters is identical before and after `probe` + `inspect_state` + `summary`.
3. **Inspection does not change subsequent behaviour** — two identical
   stepping sessions, one inspected in between, produce bit-identical next-step
   states (`torch.allclose`) and the same step count.
4. **The coordinator's pathway carries it** — after one `step_once`,
   `state.working_memory["inspect"]["checkpoint_handle"]["summary"]["step"] == 3200`
   and `authoritative_for_progress is False`.
5. **Unsupported queries are documented** — `unsupported_query("planner_state")`
   returns `supported: False` with the supported list.

## 4. The precise blocker that remains (a requirement, not a patch)

`SystemHandle` is a **checkpoint** query API: it rebuilds the model from a
checkpoint file and cannot see a *live stepping session's* evolving state.
The M1 loop steps ALS live (`als_step`), so the delivered API can inspect a
checkpoint of ALS but not the session in progress.

→ **REQ-ALS-M1-1 (for the ALS agent):** expose the same read-only query set
(`summary` / state norms / decode) on a live `SystemHandle` bound to the
running session, or document that checkpoint-based inspection is the intended
interface. Until then, the Hybrid side labels live-state inspection as
`live_state` (norm/steps only) and checkpoint inspection separately, and does
not pretend the two are the same object.

## 5. Attribution discipline

- ALS inspection being wired in is an **interface milestone**, not evidence
  that ALS improves M1 task performance.
- The ALS state is recorded as `authoritative_for_progress: False`, because
  the registered ALS progress probe found phase decodable (8/8) but causally
  used only 2/8 — a correlate, not a cause. The coordinator's own progress
  field and the environment's ground truth remain authoritative.
- No ALS source file was modified; all changes are in the Hybrid repo.
