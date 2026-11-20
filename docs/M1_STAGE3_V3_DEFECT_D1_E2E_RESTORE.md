# V3 EXECUTION DEFECT — D1: e2e checkpoint/restore fails with `initialize() from running`

**Status:** OPEN — observed during the authorized V3 execution, not repaired during it.
**Found:** 2026-11-14, during the V3 run (units `e2e-seed200`, `e2e-seed201`, `e2e-seed202`).
**Severity:** affects the entire e2e family (20 units: `e2e`, `e2e-als-only`,
`e2e-icarus-only`, `e2e-stateless`), i.e. the E2E endpoint itself.

## 1. What was observed

Every completed e2e unit terminated with status `GUARD_FIRED` and:

```
LifecycleError: initialize() from running
```

The recorded journal for `e2e-seed200.r0` contains only three entries — `attempt_start`,
`attempt_exception`, `attempt_end` — with **no** `t1` acquisition entries, **no** episode
entries, and **no** endpoint summary. The failure occurs before any e2e endpoint is measured.

## 2. This is NOT a guard event

The frozen failure taxonomy maps `GUARD_FIRED` first in precedence, and
`classify_exception` (src/m1/stage3_matrix.py:364-370) maps **any** `LifecycleError` to
`GUARD_FIRED`, with the docstring noting that the Icarus stability guard raises
`LifecycleError('stability guard fired: ...')`.

**The absolute 150,000-spike stability guard was never triggered here.** The message is
`initialize() from running`, not `stability guard fired: ...`. The status label `GUARD_FIRED`
is therefore a *classification artefact* of a broad exception mapping, and the report must
say so: these units did not fail by firing the safety guard, and no spike-count breach
occurred. The safety guard itself behaved correctly — it simply was not the cause.

## 3. Root cause (in our adapter, not in Icarus)

`src/m1/real_icarus.py:248-256` — `RealIcarusAssociativeMemory.restore()`:

```python
substrate = FlySubstrate.import_state(handle["exported_state"])
substrate.initialize()      # ← raises LifecycleError
substrate.resume()
if self.learning_enabled:
    substrate.learning.arm()
```

`fly/api.py` (the Icarus substrate library) shows the correct pattern in two places:

| location | code |
|---|---|
| `fly/api.py:516-517` (`from_snapshot`) | `sub.phase = Phase(st["phase"]) ...; sub.initialize() if sub.phase == Phase.CREATED else None` |
| `fly/api.py:266-268` (`initialize`) | `if self.phase != Phase.CREATED: raise LifecycleError(f"initialize() from {self.phase.value}")` |

And `export_state` (`fly/api.py:525-545`) records `"phase": self.phase.value` — the substrate
was **RUNNING** when the checkpoint was taken. `import_state` (`fly/api.py:549-575`) restores
that phase verbatim (`sub.phase = Phase(d["phase"])`).

Therefore the imported checkpoint is **already RUNNING**, and the unconditional
`substrate.initialize()` violates `initialize()`'s precondition (`phase == CREATED`).

**Our adapter must initialise only when the imported substrate is still `CREATED`.** The
library already demonstrates the correct guard; our adapter omits it. This is a bug in
`src/m1/real_icarus.py`, not in the Icarus substrate, and not in the frozen protocol design.

## 4. Why the e2e family is structurally exposed

The e2e branch of the runner (`src/m1/stage3_matrix_v2.py:1148-1202`) performs an in-process
checkpoint/restore boundary:

```python
ckpt = coord.checkpoint()
...
_c2, score = _run_episode(env2, wm2, g2, unit["unit_id"], ..., restore_from=ckpt)
```

`restore_from=ckpt` is the **only** path in the protocol that calls `restore()` on a
checkpoint exported from a running substrate. That is why every other family
(`resume-twin`, `restart-from-scratch`) completed normally while every e2e unit failed:
the defect is reached only at this boundary.

## 5. What is NOT affected

- The `resume-twin` family (cross-process restore) and `restart-from-scratch` controls
  completed normally — they use the subprocess resume path, not `restore()`.
- The Icarus safety guard, the spike-count limit, ALS and Icarus implementations: untouched.
- The V1/V2 evidence: untouched.

## 6. Why it is NOT repaired during this execution

`src/m1/real_icarus.py` is **hash-pinned inside the frozen V3 package**
(SHA256 `1bcec356c247…`, one of the 81 pinned files). The execution authorization states:

> "Any mismatch requires immediate refusal. Do not repair or substitute frozen artifacts
> during execution."

and

> "Do not modify ALS or Icarus implementations."

Editing the pinned adapter mid-execution would invalidate the package identity the
authorization binds to, and would mean the remaining units ran against a different artifact
than the frozen one. **The run therefore continues unchanged**, and the affected units are
recorded as they occurred.

## 7. Required remediation (after this execution, under a new authorization)

A minimal, surgical fix to `src/m1/real_icarus.py::restore()`:

```python
substrate = FlySubstrate.import_state(handle["exported_state"])
if substrate.phase.name == "CREATED":      # match the library's own guard
    substrate.initialize()
substrate.resume()
```

plus a **classification** correction so a lifecycle error is not reported as a safety-guard
event: `classify_exception` currently maps every `LifecycleError` to `GUARD_FIRED`; the
mapping should be restricted to the actual guard message (`stability guard fired`), with
other lifecycle errors reported under the correct taxonomy code.

Both changes require, in order: a source-modification authorization, a re-freeze with new
hashes, an independent review, and a fresh execution authorization — the same sequence
already used for the V3-C1 correction. The affected e2e units must then be re-run; the
completed families must **not** be re-run (the ledger forbids duplicate acquisition, and
re-running them would discard valid evidence).

## 8. Evidence pointers

| item | location |
|---|---|
| failing attempts | `results/m1_stage3_v3/execution/attempts.jsonl` — `e2e-seed200.r0`, `e2e-seed201.r0`, `e2e-seed202.r0` |
| exception mapping | `src/m1/stage3_matrix.py:364-370` (`classify_exception`) |
| defective restore | `src/m1/real_icarus.py:248-256` |
| library's correct guard | `C:/Users/user/fly-cognition/fly/api.py:516-517`, `:266-268`, `:549-575` |
| e2e branch | `src/m1/stage3_matrix_v2.py:1148-1202` |
| pinned hash | `results/m1_stage3_v3/FROZEN_PROTOCOL_MANIFEST.json` → `src/m1/real_icarus.py` |
