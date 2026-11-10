# SIR M1 — Requirements for the ALS Agent (WP3)

**These are requests to the ALS development agent. The Hybrid agent does not modify ALS.**
Statuses follow `INTEGRATION_COMPATIBILITY_REGISTER.md` (a requirement is REQUESTED, never
PASS, until delivered and verified in the ALS repository).

## Already verified (no action needed)

- `als_step(graph, state) -> (ALSFrame, state)` — A1 ADAPTED-PASS
- per-node features `[B,N,F]`, no pooling — A2 PASS
- state carries across calls, differentiable — A4 PASS
- learning untouched by adapter; OwnershipRegistry/UpdateArbiter — A6 PASS
- graph-schema adaptation incl. disjoint-union batching — A7 PASS

## Requests

| ID | requirement | status | why M1 needs it |
|---|---|---|---|
| REQ-ALS-1 | A documented external activity input port (ALS reading Icarus-derived signals directly, not only via the interim reserved node-feature column) | REQUESTED (register A3 BLOCKED; E0 uses the column bypass) | M1 phase 2 and E1/E3 use the clean route; phase 1 can proceed on the interim route (OD-2) |
| REQ-ALS-2 | Cross-execution state save/restore: `als_save(state) -> blob`, `als_load(blob) -> state`, with behavioural-equivalence evidence after restore across processes | NEW — WP1 classifies persistent memory across executions as unresolved/absent | M1 continuity criterion E needs ALS state inside the checkpoint (CTR-PERSIST-1); within-exisode restore alone is insufficient |
| REQ-ALS-3 | Documented read-only inspection (`als_inspect(state) -> summary`) exposed for evaluation probes | NEW — WP1 demonstrates inspection/restoration; a stable external contract is needed so the coordinator/evaluator does not depend on internals | CTR-COORD-ALS-1 evaluation probes and criterion-A controls |
| REQ-ALS-4 | Explicit statement of whether ALS state can represent goal/progress fields or whether the coordinator must own them entirely | NEW — WP1 lists goal representation as absent | confirms the ownership matrix (goals are coordinator-owned in M1); no implementation required if absent — a documented answer suffices |

## Explicit non-requirements

M1 does **not** ask ALS for: reasoning, planning, episodic memory, cross-task transfer of
capabilities beyond what WP1 demonstrated, or any change to existing validated
experiments. ALS's M1 role is: active working memory, state maintenance/inspection, and
across-episode adaptive learning — all WP1-DEMONSTRATED.
