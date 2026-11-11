# M1 — ALS live inspection integration (ALS-M1-LIVE-INSPECT/1.0)

**Status:** integrated and tested against the real ALS (commits `55d7086` impl,
`f901870` docs). ALS source untouched; `SystemHandle` checkpoint API unchanged.

---

## 1. The actual delivered interface (inspected, not assumed)

Read from `artificial_cns/src/artificial_system/inspection.py`:

| item | value |
|---|---|
| contract version | `CONTRACT_VERSION = "ALS-M1-LIVE-INSPECT/1.0"` |
| capture | `LiveSessionHandle.capture(model, optimizer=None, trainers=None, envs=None, session_id=None)` — classmethod |
| capture boundary | any point between two `Trainer.train` calls (ALS training is single-threaded per process); the caller guarantees no step is running |
| snapshot semantics | `copy.deepcopy(model)`, `frozen.eval()` on the COPY only; optimizer/trainer/envs only read (`state_dict`, `execution_state()["global_step"]`, `_trial_count`) |
| query dispatch | `handle.query(name, **kwargs)` → `{"supported": True, mode, contract_version, ...}` or `{"supported": False, reason}` |
| supported queries | `summary`, `probe(dataset)`, `inspect_state(dataset)`, `state_digest`, `availability` |
| snapshot meta | `mode="live_snapshot"`, `contract_version`, `session_id`, `steps` (per-trainer), `step`, `captured_digest = parameter_digest(model)` (sha256 over sorted state_dict), `num_parameters`, `optimizer`, `envs` |
| read-only guarantee | all queries `@torch.no_grad()` on the frozen copy; no live tensor written, no counter advanced, no env stream advanced, live module's training flag untouched |
| `state_digest()` | `{"captured_digest", "frozen_digest"}` — frozen digest is constant after capture |
| `availability()` | what the handle can answer, with the note "queries reflect the state as of capture; the live session may have advanced since" |

## 2. Hybrid integration (`src/m1/real_als.py`)

- `capture_live_snapshot(session_id, boundary)` — calls the delivered
  `LiveSessionHandle.capture` on the live model, passing the port's own step
  counter as a labelled trainer adapter (`_PortStepView`, explicitly NOT an
  ALS Trainer). Returns the full snapshot identity record, plus
  `live_digest_at_capture` (the live model's digest at capture time — a
  read-only canary).
- `live_query(name, **kwargs)` — dispatches through the delivered
  `handle.query` and attaches a `snapshot_identity` block to EVERY response:
  mode, contract version, session id, captured step, captured digest,
  boundary, and `current`/`stale`.
- `inspect_state()` now reports three distinct layers: `live_state` (the
  stepping session), `checkpoint_handle` (SystemHandle, mode `checkpoint`),
  `live_snapshot` (mode `live_snapshot`, with staleness) — never silently
  substituted for one another.
- `capture()`/`restore()` carry the snapshot record across the coordinator's
  checkpoint boundary; a live handle is process-local and is NOT restored —
  the restored snapshot keeps its identity and is re-labelled on the next
  capture.

## 3. Coordinator path (`coordinator.py`, stage 2)

After each `als_step`, at the stage-2 boundary, the coordinator:
1. requests a snapshot (`capture_live_snapshot`, boundary
   `after_stage2_state_construction`);
2. runs `summary`, `availability`, `state_digest` via `live_query`, plus one
   deliberately unsupported query (`planner_state`) to prove the explicit
   unsupported path;
3. stores the result in `state.als_inspection` (owner: ALS) with task
   position and env state hash;
4. journals an `als_live_inspection` event with mode, contract version,
   session id, captured execution version, parameter digest, boundary, task
   position, env state hash, per-query support flags, and the unsupported
   example.

Inspection is **not** treated as learning, state modification, or persistent
memory; `authoritative_for_progress` stays `False`.

## 4. Stale-snapshot policy

A snapshot is `current` only while the live session has not advanced past
`captured_at_step`. Once the session advances, every `live_query` response
carries `stale: True, current: False`, and the cognitive state's
`inspect.live_snapshot` is labelled the same way. An older captured snapshot
is never presented as the current ALS state.

## 5. Limitations (preserved from the deliverable)

- Snapshot inspection, not continuous observation — the live session may
  continue after capture, hence the staleness policy above.
- `probe`/`inspect_state` need a caller-supplied dataset (Hybrid builds it
  from the episode observation history via `build_history_dataset`).
- The port's trainer adapter reports the Hybrid port's own step counter, not
  an ALS Trainer's — labelled as such in the snapshot meta.
