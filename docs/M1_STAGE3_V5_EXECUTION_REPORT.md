# V5 EXECUTION REPORT — IMPLEMENTATION FAILURE (NOT A SCIENTIFIC RESULT)

**Protocol:** M1-STAGE3-V5 · **Date:** 2026-11-16 · **Status:** EXECUTION COMPLETED, **INVALID AS SCIENTIFIC EVIDENCE**
**Authorization:** `authorization/v5_execution_authorization_2026-11-16.json` (all five bindings verified before the run)

> ## VERDICT
> **This run establishes nothing about ALS, memory, or SiR.** It is an **implementation failure**: the ALS was never loaded, never written, and never read. All 56 units failed for the same mechanical reason, so the arms could not differ on a memory axis. **No hypothesis was tested. No criterion was evaluated. M1 remains NOT QUALIFIED; SiR remains Level 1.**
>
> This is **not** a negative scientific result, and it must not be read as one.

---

## 1. What ran

| | |
|---|---|
| Units authorized / run | 56 / 56 (7 arms × n=8) |
| Ledger | `results/m1_stage3_v5/execution/attempts.jsonl` — 56 `attempt_begin` + 56 `attempt_end`, append-only, fsync'd |
| Hash bindings on every begin | **1 distinct set** across all 56 = prereg `aca12555…`, seed manifest `83c38687…`, runner `c97d8954…` — the authorized values |
| Frozen parameters on every begin | `{readback_delay: 6, r_sense: 1, recovery_step_budget: 40}` — the authorized values |
| Unit statuses | 56 FAILED |
| `md_complete` | 0/56 |
| Elapsed | 0.3 min for all 56 units |

**The 0.3-minute runtime was the first signal.** V4's measured rate was ~15 min/unit; 56 units in 18 seconds means no episode ran to completion. That is an implementation failure signature, not a cognitive one.

## 2. Why it failed — three defects, all mine

### D1 — The runner loaded the **untrained** ALS adapter

`src/m1/stage3_matrix_v5.py:275-276` and `:303-304` construct:

```python
from .real_als import RealALSWorkingMemory
wm = RealALSWorkingMemory(seed=als_seed)
```

That is the **frozen** adapter — the one whose `load_real_als` never loads a checkpoint (F1). The trained-checkpoint adapter I wrote for exactly this purpose, `src/m1/v5_als.py::V5ALSWorkingMemory(configuration="CFG-TRAINED")`, is **never used by the runner**. The ALS in the run was random, carried nothing, and decodable nothing.

### D2 — No decoder was attached to the read-back

The read-back dict passed to the coordinator is `FROZEN_READBACK = {candidate, config, delay, threshold}` — it has **no `decoder` key**. `v5_coordinator._do_readback` requires `decoder_blob` for candidate C5 to name a cell, so it returned `value: None` on every call.

The decoder exists — G3 fitted it and wrote it into `gates.json` under `selected.decoder` — but **nothing read it back out and attached it to the run**.

### D3 — The encode could never fire (a chicken-and-egg)

The encode fires on `env.last_pick_item == "resource"`. But the agent must *reach* the resource to pick it up, and reaching it requires the resource position — which only the read-back can supply. With D1+D2 the read-back returned nothing, so the agent never reached the resource, so nothing was ever encoded.

**The deeper design flaw:** the ACQUISITION phase must not depend on the memory it is supposed to create. The agent has to be able to *find* the resource first (a legitimate discovery input), and only the TEST phase may withhold it.

## 3. The measured evidence

| Observation | Value | Reading |
|---|---|---|
| Read-backs performed | 871 | the read-back path ran |
| Read-backs producing a **value** | **0** | it never named a cell (D2) |
| Read-back decisions | 871 × `not_used` | never load-bearing |
| Read-back reasons | 587 `unsupported`, 284 `no_readback_selected` | the ALS arm had no trained adapter; the non-ALS arms had no read-back at all |
| **Encode events** | **0** | the ALS was never written (D3) |
| `memory_readback_used` | **False in 56/56** | no unit's decision came from memory |
| `stopped_reason` | 28 `NOTHING_TO_DELIVER`, 24 `NO_KEY`, 3 `NOTHING_TO_PICK`, 1 `GOAL_UNREACHABLE:resource_unreachable` | honest failures with no memory channel |
| `journal_chain_valid` | True throughout | the journal was intact — the failure was functional, not corrupt |

The arms **could not** differ on a memory axis: with no memory channel in the run, `e2e-md` (ALS), `e2e-md-stateless` (none) and `e2e-md-icarus-only` (Icarus) were all effectively the same system.

## 4. Why the gates did not catch this

**The gates tested components, not the wiring.** This is the real lesson, and it is a gate-design defect, not bad luck:

| Gate | What it actually tested | What it missed |
|---|---|---|
| G3 | The trained adapter + decoder **in isolation**, on calibration seeds | That the **runner** ever constructs the trained adapter, or attaches the decoder |
| G5 | A memory arm vs a memoryless arm, using the **G4 oracle** as the memory | That the real ALS read-back differs from the oracle — the oracle masked the missing wiring |
| G2/G4/G6 | Task validity, satisfiability, evidence schema | Any end-to-end path from the ALS state to an action |

**The missing gate is G7: an end-to-end wiring probe.** It must run ONE calibration unit through the **actual runner code path** and assert that (a) the ALS adapter is the trained one, (b) the read-back returns a non-null value, (c) at least one encode event is recorded, and (d) the unit's decision trace shows the read-back being used. Without it, a perfectly green gate suite can still accompany a completely unwired experiment.

## 5. What is preserved, and what is untouched

**Preserved** (copies written OUTSIDE the execution directory; the directory itself is not modified):

| Artifact | SHA-256 | Bytes |
|---|---|---|
| `attempts.jsonl` | `c74284fd4735aa4f…` | 60,318 |
| `units.json` | `52a03ac4b9242bb3…` | 4,719,873 |
| `v5_exec.log` | `b094da53dde808d2…` | 5,951 |

Location: `audit/v5_failed_run_20261116/` (with `PRESERVATION_MANIFEST.json`). The originals remain in place in `results/m1_stage3_v5/execution/`.

**Untouched:**
* V5 frozen package — **0/85 pins differ**; the manifest still carries `execution_authorized: false`.
* V4 frozen package — **0/75 pins differ**; all four V4 evidence files hash-verified unchanged.
* ALS and Icarus repositories — both clean.
* The authorization record — intact and unchanged; it was used as written.

## 6. Governance note

The **authorization was used exactly as granted**: the same 56 units, the same arms, the same seeds, the same frozen parameters, the same runner and coordinator hashes. Nothing was expanded, re-scoped, or re-run. The failure occurred *inside* the authorized scope, and the evidence is recorded as the authorized run's actual outcome.

The run is **not** re-runnable under this authorization: the fixes change the runner and the coordinator, which changes their hashes and therefore **voids the authorization** (the record is bound to the runner hash `c97d8954…` and the coordinator hash `ca4aeea8…`). A corrected run needs its own freeze, its own authorization, and its own evidence directory — **never** a re-run over this one.

## 7. What happens next (the owner's call)

A corrected V5 requires a **new protocol version (V5.1)** with, at minimum:

1. **D1 fix** — the runner constructs `V5ALSWorkingMemory(configuration="CFG-TRAINED")`.
2. **D2 fix** — the decoder fitted by G3 is loaded from `gates.json` and attached to every read-back; its hash is pinned.
3. **D3 fix** — the ACQUISITION phase receives the resource position as a legitimate discovery input (so the agent can find and encode it); the TEST phase withholds it, and the P1-memory perturbation invalidates it. **The encode must be reachable without the memory it creates.**
4. **New G7** — an end-to-end wiring probe on a calibration seed, asserting a non-null read-back value, ≥1 encode event, and a decision trace showing the read-back used.
5. **A fresh freeze, a fresh authorization, a fresh evidence directory** — V5's evidence stays immutable, exactly as V4's does.

**No scope expansion, parameter change, or additional arm is proposed.** The scientific design, the seven arms, n=8, the frozen parameters and the endpoint definitions all stand as authorized.

## 8. Standing conclusions (unchanged)

* **M1 remains NOT QUALIFIED.** SiR remains **Level 1**.
* This run says **nothing** about whether trained ALS memory contributes causally to integrated SiR. That question is still open and is still the point of V5.
* V4's scientific and governance conclusions stand as recorded; this run does not touch them.
* V4's frozen seed manifest and frozen manifest remain **explicitly unrecoverable** and were not reconstructed.

---

*Convention-vs-proven note: the ledger, journals and hashes here prove **what the run did** — it executed the authorized scope and failed mechanically. They prove **nothing** about memory, ALS or cognition.*
