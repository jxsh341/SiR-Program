# SIR M1 — Shared Cognitive-State Model (WP3)

**Status:** specification. Defines one system-level representation owned by the Hybrid
coordinator. ALS's internal state, Icarus's synaptic weights, and the coordinator's task
state are **not interchangeable**; this document says how they relate without requiring
inspection of neural internals.

---

## 1. Three persistence concepts (kept distinct)

| Concept | Definition | M1 owner | M1 store |
|---|---|---|---|
| **Working memory** | Information needed for the current cognitive operation | ALS active state (demonstrated, WP1) mirrored in coordinator WM | ALS state via contract + coordinator `working_memory` field |
| **Persistent memory** | Information available after an episode/process ends | Icarus learned associations (weights, checkpointed — demonstrated, WP2) + coordinator persistent store | Icarus snapshot (`from_snapshot`, API v1.0.0) + persistence layer |
| **Execution journal** | Authoritative record of what was attempted, what happened, what remains incomplete | Coordinator | Append-only, hash-chained log in the persistence layer |

## 2. CognitiveState schema (versioned, `cognitive_state.v1`)

```jsonc
{
  "schema_version": "cognitive_state.v1",
  "episode_id": "uuid",
  "step": 123,                      // coordinator logical step, monotonic
  "current_observation": {"schema": "obs.v1", "raw": ..., "interpreted": ...},
  "beliefs": [...],                 // interpreted facts with provenance ids
  "active_objective": {"id": ..., "description": ..., "constraints": [...]},
  "completion_criteria": [...],
  "working_memory": {"als_state_ref": "opaque-handle", "slots": [...]},
  "retrieved_memories": [{"source": "icarus|persistent", "provenance_id": ..., "confidence": 0..1}],
  "learned_associations_ref": ["icarus-snapshot-id", ...],
  "current_plan": {"plan_id": ..., "steps": [{"id", "action", "preconditions", "effects", "status": "pending|done|failed"}], "revision": 0},
  "execution_results": [...],       // mirrored from journal, derived not authoritative
  "unresolved_problems": [...],
  "uncertainty": [{"what": ..., "level": 0..1, "assumption_made": bool}],
  "progress": {"completed_steps": n, "objective_met": bool},
  "recovery": {"last_checkpoint_id": ..., "boundary": "task|action", "rng_state": ...}
}
```

Field rules:

- **transient vs persistent:** everything except `retrieved_memories`,
  `learned_associations_ref`, journal, and `recovery` is transient per episode.
- **authoritative vs derived:** the execution journal is authoritative for actions and
  outcomes; `execution_results`/`progress` in the state are derived views and may be
  rebuilt from the journal.
- **who may modify:** the coordinator modifies every field; ALS modifies only its own
  state via its contract (mirrored, not written, into `working_memory`); Icarus modifies
  only its weights via its own plasticity (referenced by snapshot id, never embedded).
- **change recording:** every mutation appends a journal entry
  `{step, actor, field, old_ref, new_ref, reason}`; the journal is hash-chained
  (entry N contains hash of entry N−1) so tampering is detectable.
- **conflict resolution:** last-writer-wins is forbidden. If two actors produce
  conflicting updates to the same field in one step, the coordinator marks the field
  `conflicted`, enters self-regulation (§12 of the assignment), and the journal records
  both values. Environment ground truth always wins over internal belief for
  environment-derived fields.

## 3. Relationship between the three stores (no internal access required)

```
coordinator CognitiveState  --contract CTR-COORD-ALS-1-->  ALS internal state (opaque handle)
coordinator CognitiveState  --contract CTR-COORD-ICA-1-->  Icarus weights (snapshot id only)
coordinator journal/store   --file-->                       persistence layer (versioned blobs)
```

The coordinator reads ALS state only through the demonstrated inspection/restoration
interface (WP1) and Icarus only through cue→retrieval and checkpoint APIs (WP2). It never
reads membrane potentials or raw weight matrices.

## 4. Continuity semantics

M1 guarantees recovery at **defined task/action boundaries**, not mid-simulation neural
continuity. This boundary is now **measured on both sides**: Icarus segmented stepping is
not spike-equivalent to a continuous call (per-call RNG restart), so its equivalence
boundary is the trial/episode boundary; ALS checkpoints now capture RNG states and its
registered E1 resume is bit-identical across a process boundary, with mid-episode
recovery achieved by episode restart. A checkpoint contains: CognitiveState, execution
journal head hash, environment state hash, Icarus learned-state snapshot id, ALS
checkpoint blob (now including RNG state), RNG state, and schema versions. Resume must
reproduce an uninterrupted run exactly (deterministic replay requirement) or log the
deviation.
