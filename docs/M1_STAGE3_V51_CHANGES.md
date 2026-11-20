# M1-STAGE3-V5.1 — Change Record (D1–D3, G7)

**Protocol:** M1-STAGE3-V5.1 · **Status:** DRAFT — not frozen, not authorized · **Date:** 2026-11-16
**Supersedes:** M1-STAGE3-V5 (the authorized V5 execution was an **implementation failure**, not a scientific result)

---

## 1. Why V5.1 exists

The V5 experiment was authorized and executed against the frozen V5 package. It completed 56/56 units in 0.3 minutes with `md_complete = 0/56`. The diagnosis (`docs/M1_STAGE3_V5_EXECUTION_REPORT.md`) is unambiguous:

> **Implementation failure. No hypothesis was tested. M1 did not qualify. SiR remains Level 1.**

Three wiring defects made the experiment incapable of producing a scientific observation. V5.1 repairs the wiring. **It does not change the scientific question.**

---

## 2. D1 — the ALS was never trained

### The defect

The V5 runner constructed the frozen `RealALSWorkingMemory`. Its `load_real_als` **never loads a checkpoint** — `torch.load` appears zero times in `src/integration/als_real.py`. The ALS in the V5 run was randomly initialised and carried nothing.

Measured: 56/56 units, `readback_trace` 871 entries, **0 with a value**, **0 encode events**.

### The correction

`src/m1/v51_als.py::V51ALSWorkingMemory`:

- loads the ALS's **delivered trained base checkpoint**
  `C:/Users/user/Artificial Learning System/artificial_cns/results/base/seed_000/checkpoint.pt`
  (SHA-256 `75942ba1f6805375034ce956639eb4e8c0a7ac93941f2664eac898eb2ed1f483`);
- restores it **exactly** — a missing or unexpected key raises `CheckpointUnavailable` rather than silently loading a partial model;
- is **hash-bound**: `require_checkpoint_sha256` refuses any other checkpoint;
- fixes `node_feature_dim` (16) and `num_nodes` (100) to the checkpoint's own values, so the port cannot silently truncate the features.

The ALS repository is **not modified**. The checkpoint is the ALS's own delivered artefact, used read-only.

### The addressing — the part that actually decides the result

The trained ALS was trained in its **own cue regime**: a 100-node graph observation whose *cue channels* carry a cue prototype, with the marker channels kept clean, read back after N blank delay steps. Under that protocol a location occupies a cue slot and the identity decodes at 1.000 (delay 0–2), 0.953 (3), 0.891 (5–6) against a 0.125 baseline.

A flat one-node feature vector measures **0/8 at every horizon**. It is the **addressing**, not the substrate. `V51ALSWorkingMemory` therefore implements `present_cue(cell, row)` against the ALS's own `CueLearningEnvironment`, and `blank_step()` for the delay interval.

**Verification:** G7 check `trained_checkpoint_loaded` — the unit's recorded `checkpoint_sha256` is compared against the frozen hash.

---

## 3. D2 — no decoder was attached

### The defect

The V5 runner passed a decoder-less read-back dict. A read-back with no decoder cannot name a cell, so even a working ALS could not have produced a location.

### The correction

`src/m1/stage3_matrix_v51.py::load_frozen_readback(gates_path)` loads the **G3-fitted decoder** from the gate result, together with the candidate, the configuration, the delay and the threshold. There is **no decoder-less fallback path**: an ALS arm cannot run without it.

The decoder's identity is pinned by hashing its canonical serialisation:

```
decoder_sha256 = 852838583b7bf80957e1f1fa2a8c6cf1fa545d866df56930b2ae35fe614e91b5
```

Every unit additionally records `readback_identity` — candidate, config, delay, threshold, decoder hash and checkpoint hash — so a unit whose read-back identity cannot be stated is not evidence.

**Verification:** G7 check `decoder_attached_and_operational`.

---

## 4. D3 — the acquisition phase was circular

### The defect

The V5 design required the agent to *discover* the resource, *encode* it, *lose* the belief, and *retrieve* it. But the discovery depended on the memory it was supposed to create: the agent could not reach the resource's cell without already knowing where the resource was.

### The correction — and the legitimacy qualification

The agent discovers the resource by **sensing its neighbourhood**. The `sense` action (radius `r_sense = 1`) writes the resource into the agent's **own belief map** — the same map the planner already consults. The coordinator reads that cell through `perceived_resource_cell()`.

This is a **legitimate perception-derived input**:

- it comes from the task's own `sense` action, not from an oracle;
- it is not available through planner inputs, debug metadata or scenario configuration;
- it is unavailable in the **test phase**, where the P1-memory perturbation invalidates the belief — so the ALS read-back is the only remaining source.

**The acquisition phase runs with `als_readback = None`.** The discovery therefore *demonstrably* does not depend on the memory it creates. The encode addressing is supplied independently, through a separate `als_codebook` parameter, so disabling the read-back does not disable the encode.

The phase boundary moved accordingly:

| | Phase 1 — ACQUISITION | Phase 2 — TEST |
|---|---|---|
| read-back | **disabled** | enabled |
| discovery | sensing → belief map → encode | location withheld |
| ends | at the discovery (perceived cell) | at task completion |
| perturbations | P1-recoverable key loss | P1-memory (belief invalidation) |

The **end condition is the discovery, not the encode**: in an arm with no ALS there is nothing to encode, and an encode-based end condition would let that arm run the whole episode — picking the resource up and completing *before* the perturbation could fire. The end condition must be identical in every arm.

**Verification:** G7 checks `acquisition_reaches_resource_without_memory` (`readback_enabled_during_acquisition: False`), `encoded_cell_is_the_resource`, `readback_decodes_the_true_cell`.

---

## 5. G7 — the mandatory end-to-end wiring probe

### Why it is new

The V5 gate suite had six gates. Every *component* passed independently, and the *pathway* did not work. A component passing independently is insufficient; the complete wiring must work.

### The owner requirement, and how it is met

> *G7 must exercise the same production coordinator and read-back pathway used by the actual V5.1 experimental arms. Do not rely on a separately implemented calibration pathway.*

G7 therefore **calls the production runner** `run_arm_unit_v5` on the **real arm `e2e-md`** with a **calibration seed** (900), and reads the assertions out of that unit's **own recorded evidence**. It does not re-implement an episode. A separately implemented calibration pathway would test a path the experiment never takes — which is exactly how the V5 defects survived the V5 gate suite.

### The assertions (all ten pass)

| # | Check | Result |
|---|---|---|
| 1 | `trained_checkpoint_loaded` | checkpoint hash == frozen hash |
| 2 | `decoder_attached_and_operational` | 14 cells, 14 prototypes, decoder hash recorded |
| 3 | `acquisition_reaches_resource_without_memory` | perceived `[4,4]` == truth `[4,4]`, read-back disabled in acquisition |
| 4 | `encoding_event_recorded` | 2 events, addressing `native_cue` |
| 5 | `encoded_cell_is_the_resource` | encoded `[4,4]` == truth `[4,4]` |
| 6 | `readback_returns_valid_value` | 23/23 trace entries carry a value; first `[4,4]`, margin 0.988 |
| 7 | `readback_decodes_the_true_cell` | decoded `[4,4]` == truth `[4,4]` |
| 8 | `readback_influences_action_selection` | target with read-back `[4,4]`; **without** it, `None` |
| 9 | `action_verified_against_ground_truth` | coordinator `[4,4]` == environment truth `[4,4]` |
| 10 | `oracle_not_used_in_production_unit` | `oracle_instrument_used: false` |

> **What G7 does and does not establish.** It establishes that the experiment **can test** the hypothesis — the pathway is wired. It does **not** establish that the hypothesis is true.

---

## 6. Two corrections made during the V5.1 build

These were found by inspection of my own V5.1 code, before the gate run, and are recorded here rather than hidden.

### 6.1 The cue row was not being passed

`present_cue` originally took the **cell** and looked the codebook row up internally, while the coordinator computed the row and then discarded it. The native cue protocol was therefore indexed by the adapter's own codebook — correct by luck, not by construction, and with no check that the two codebooks agreed.

**Correction:** `present_cue(cell, row)` now **requires** the row, and the adapter **verifies** it against its own frozen codebook (length and element-wise tolerance `1e-9`). A mismatch raises `ValueError` rather than silently presenting the wrong vector. The presentation is recorded in `last_present_cue` with the codebook index and the row hash.

### 6.2 The ORACLE was gated behind the encode guard

In V5 the ORACLE branch sat **before** the `no_encode_yet` guard, so the best-possible-memory instrument could answer whenever the real memory would be asked. In my first V5.1 version I moved the encode guard ahead of it — which made the ORACLE unable to answer in the very state it exists to probe, and broke G4 and G5.

**Correction:** V5's ordering is restored. The ORACLE branch precedes the encode guard, with the isolation described in §7.

### 6.3 Two corrections found by the consolidated review

Found by auditing the pinned artifacts themselves, **after** the gate suite passed. Both would have broken the freeze or the execution.

**(a) The executor's authorization bindings pointed at V5's package.** `scripts/v51_execute.py` bound `results/m1_stage3_v5/FROZEN_PROTOCOL_MANIFEST.json`, `.../m1_stage3_v5/preregistration.json` and `.../m1_stage3_v5/seed_manifest.json`. The executor would have verified the authorization against **V5's** files. Corrected to V5.1's own paths; the protocol id and the banner were corrected to V5.1 too.

**(b) The freezer referenced a function that no longer existed.** `freeze()` called `check_v4_evidence`, which had been replaced by `check_v5_evidence` when the predecessor became V5. The freeze would have raised `NameError`. Corrected: `freeze()` now checks the **V5** package, the **V5** evidence and the **V4** package.

**Both were caught by the freeze rehearsal** — the freezer was run against a **temporary** output path, which exercised every line of `freeze()` without writing the real manifest.

---

## 7. ORACLE isolation

The ORACLE read-back answers with the **true resource cell**. It is a **gate instrument only** and must be unreachable from an experimental arm. Three independent guards:

1. **The production runner refuses it outright.** `run_arm_unit_v5` raises `RuntimeError` if the loaded read-back's candidate is `ORACLE` — before any episode runs.
2. **The coordinator requires an explicit opt-in.** `V51Coordinator(..., allow_oracle=True)` is the only way to open such an episode, and only the G4 and G5 gate scripts do it. The flag defaults to `False`.
3. **Every episode records the fact.** `oracle_instrument_used` is written into every episode's evidence, so an arm that somehow carried an oracle would be *visible in the record*, not merely unlikely.

**Verification:** G7 check 10 confirms the production `e2e-md` unit ran with `oracle_instrument_used: false`.

---

## 8. What did **not** change

| | |
|---|---|
| Arms | 7 (A1–A7): `e2e-md`, `e2e-md-als-off`, `e2e-md-als-blanked`, `e2e-md-als-shuffled`, `e2e-md-no-perturbation`, `e2e-md-icarus-only`, `e2e-md-stateless` |
| Units | n = 8 per arm, 56 total |
| Parameters | `readback_delay = 6`, `r_sense = 1`, `recovery_step_budget = 40` |
| Endpoints | unchanged (`md_complete` primary) |
| Statistics | unchanged (exact McNemar, paired across arms) |
| Decision rules | unchanged |
| Seed allocation | unchanged from V5 (the scientific design did not change) |

**No additional arms. No sample-size change. No endpoint change. No new research phase.**

---

## 9. Evidence separation

| | V5 | V5.1 |
|---|---|---|
| Frozen package | `results/m1_stage3_v5/` | `results/m1_stage3_v51/` |
| Gates | 6 (G1–G6) | 7 (G1–G7) |
| Execution directory | `results/m1_stage3_v5/execution/` (immutable) | `results/m1_stage3_v51/execution/` (not created) |
| Authorization record | `authorization/v5_execution_authorization_2026-11-16.json` | **none — not created** |
| Classification | authorized execution, implementation failure, **no hypothesis tested** | corrected implementation, **not yet frozen, not yet authorized** |

The failed V5 execution is **immutable**. It is not overwritten, repaired, reinterpreted or merged with V5.1's evidence. V4's historical evidence is likewise untouched.

---

## 10. File manifest of the correction

| File | Role |
|---|---|
| `src/m1/v51_task.py` | the V5.1 task environment (belief-map perception) |
| `src/m1/v51_coordinator.py` | the production coordinator: perception-based discovery, native-cue encode, decoder-attached read-back, ORACLE isolation |
| `src/m1/v51_als.py` | the trained, hash-bound adapter + the native cue protocol + the ridge decoder |
| `src/m1/v51_parameters.py` | the frozen parameters + the checkpoint binding |
| `src/m1/stage3_matrix_v51.py` | the production runner: seven arms, the two-phase structure, the D1/D2/D3 wiring |
| `scripts/v51_gates.py` | the seven mandatory gates |
| `scripts/v51_execute.py` | the executor (authorization-gated) |
| `scripts/stage3_freeze_v51.py` | the freezer (not run) |

The V5 files (`v5_*.py`, `stage3_matrix_v5.py`, `v5_gates.py`, `v5_execute.py`, `stage3_freeze_v5.py`) are **unchanged**.
