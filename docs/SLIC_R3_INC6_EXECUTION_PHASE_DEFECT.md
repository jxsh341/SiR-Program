# SLIC-R3 — INC-6: the repeat-pass worker crashed before any measurement (execution-phase defect)

> **OWNER DECISION (2026-11-25): NOT RATIFIED.** The owner declined to ratify the executor
> re-bind as covered by the original authorization. The execution's authorization status is
> **UNRESOLVED**; the evidence is retained as an authorization-unresolved diagnostic, and the
> strict path (fresh authorization for the corrected executor, then a repeat run) was chosen.
> The decision is recorded in `docs/SIR_DECISIONS_REGISTER.md` D23 and in
> `results/slic_r3_run/AUTHORIZATION_STATUS.json`.

**Status: the authorized experiment was NOT executed. The owner instruction #4 ("if any
authorization-bound digest has changed, STOP") was honoured. One digest changed and is
awaiting the owner's ratification.**

## What happened

The first authorized execution attempt was made at 2026-11-25 with the authorization
recorded at `authorization/slic_r3_execution_authorization_2026-11-25.json` (all twelve bound
digests independently re-verified immediately beforehand, all matching commit `7fd1652`).

The parent executor passed its authorization gate, created the output directory, and spawned
repeat-pass worker 1. The worker crashed immediately:

```
File "scripts/slic_r3_execute.py", line 131, in main
    limits = protocol.get("limits") or json.loads(
KeyError: 'limits'
```

**No measurement was made and no evidence was produced.** The output directory was empty and
was removed; the next run therefore starts from a clean state.

## Root cause

The worker resolved its resource limits with this fallback chain:

```python
limits = protocol.get("limits") or json.loads(
    (R3.R2_PROTOCOL_DIR / "PREREGISTRATION.json").read_text(encoding="utf-8"))["limits"]
```

`R3.R2_PROTOCOL_DIR` is `results/slic_r2_protocol`, and **R2's preregistration contains no
`limits` key** — R2 itself resolved its limits from R1's preregistration. R1's preregistration
is the only place in the chain that carries them:

| package | `limits` key |
|---|---|
| R1 preregistration | **yes** — the frozen limits |
| R2 preregistration | no |
| R3 preregistration | no |

So the fallback was a copy of R2's *shape* pointed at the wrong package. The intent was
unambiguous: R3 inherits R1's frozen limits by reference, exactly as R2 did.

## The fix

One file, one line, plus a comment. The worker now resolves the limits from R1's frozen
preregistration — the same source R2's executor used.

```diff
--- executor (pre-fix)
+++ executor (post-fix)
@@ -129,6 +129,9 @@
         units = rebuild_units(manifest["units"])
         certificates = load_certificates_by_unit(manifest["units"])
+        # The limits are R1's frozen limits: R2's preregistration carries none,
+        # and R2's executor resolved them from R1 exactly as here.
         limits = protocol.get("limits") or json.loads(
-            (R3.R2_PROTOCOL_DIR / "PREREGISTRATION.json").read_text(encoding="utf-8"))["limits"]
+            (SIR / "results/slic_r1_protocol/PREREGISTRATION.json")
+            .read_text(encoding="utf-8"))["limits"]
         records = []
         for unit in units:
```

```
executor_sha256 BEFORE  519e2ce7c3cf3820053a6c5c468f9fb99e80142405f8264f93dba08bb6073126
executor_sha256 AFTER   4f6e99cb59d0a03229636c3ae3964aa71d2a2d91834cb16544d37cb5f42bafee
```

## Why this is not a change to the experiment

| test | result |
|---|---|
| the limits the fixed worker resolves are **R1's frozen limits**, byte-identical | **PASS** |
| R2's executor resolved its limits from the **same** source | **PASS** |
| the diff touches only the fallback path — no unit, threshold, taxonomy, population, classification or protocol logic | **PASS** |
| the preregistration is **byte-identical** (`a9e537ec…`) | **PASS** |
| the unit manifest is **byte-identical** (`78be0b49…`) | **PASS** |
| the harness, the polarity module and the R2 diagnostics module are **byte-identical** | **PASS** |
| the protocol package is still **byte-reproducible** (`PROTOCOL_REPRODUCIBLE=True`) — the executor's digest is not recorded inside the package | **PASS** |
| the **stale** authorization now fails closed: `REFUSED executor_sha256`, with **no output directory created** | **PASS** |
| the validation suite is green with the fixed executor | **PASS — 13/13** |
| the measurement logic over all 71 population certificates was already exercised by the validation suite's cross-module agreement check | **PASS** |

The limits that will apply are therefore the same frozen limits R2 used, and the instrument
that touches a unit is unchanged.

## What was NOT done

- The experiment was **not** executed on a changed digest.
- No frozen artefact was regenerated: the preregistration, the manifest, the taxonomy, the
  population, the R1 and R2 artefacts and the V6 freeze are untouched.
- The authorization record was **not** silently re-bound. It still carries the pre-fix
  executor digest and therefore correctly refuses; re-binding requires the owner's ratification.
