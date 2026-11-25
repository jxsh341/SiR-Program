# SLIC-R4 — CORRECTION 1: the executor's population loader pointed at a path that does not exist

**Status: the authorized Stage B execution was ATTEMPTED and REFUSED before any measurement. No
experimental evidence exists. The instrument was corrected, re-validated and re-frozen; a fresh
owner authorization is now required, exactly as the owner's own grant specified.**

## What happened

The owner authorized Stage B on the frozen instrument. The authorization record bound every
digest, and the live verifier accepted it. The executor was invoked on the experimental
population and refused before running anything:

```
REFUSED implementation_freeze_manifest_sha256: record='f934532cd…' expected='239ce2de…'
```

— raised by the instrument's own implementation-binding check, because the instrument had been
re-frozen after the consolidated review. Re-run against the corrected instrument, the grant issued
against the superseded executor was likewise refused:

```
REFUSED implementation_freeze_manifest_sha256: record='f934532cd…' expected='239ce2de…'
```

**No output directory was created on either attempt, and no unit was executed.**

## The underlying defect

The executor's experimental-population loader read:

```
results/slic_r4_protocol/UNIT_MANIFEST.json      ← does not exist
```

while the inert manifest the executor **itself binds** — and whose digest the authorization must
name — is:

```
results/slic_r4_implementation/experimental_unit_manifest.json
```

The loader and the binding disagreed. The R4 protocol package contains `POPULATIONS.json` (the
population *specification*); the materialised units live in the implementation directory.

## The fix

**One line**, in the loader only:

```python
manifest_path = IMPLEMENTATION_DIR / "experimental_unit_manifest.json"
if not manifest_path.exists():
    raise Refused("population_absent", ...)
manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
return manifest["units"]
```

**No measurement logic changed.** The corrected executor reads the same bound inert manifest
whose 206 units were rebuilt from R1's *label-free* encoded sources, with every problem digest
checked against the frozen `POPULATIONS.json`. A population-load check (which executes no unit)
confirms 206 units in the expected groups: 150 / 20 / 36.

## Revalidation on the corrected bytes

| evidence | result |
|---|---|
| the constructed validation was re-run with the corrected executor | **PASS** — 5/5 cases as specified, 61 additional literals in the H2 case, recovery claimed only on a verified certificate |
| the analyser re-ran on the corrected run | **PASS** — E1–E5 and the verdict computed from the run's own evidence |
| the implementation validation | **15/15 PASS** |
| the consolidated Stage B review | **7/7 PASS** |
| the instrument was re-frozen | **freeze #3**, `results/slic_r4_implementation_freeze/FREEZE_MANIFEST.json`, sha256 `239ce2de4b6922e9…` |
| the superseded freezes | retained as history (`..._second_issue/`, `..._first_issue/`) — superseded, not erased |
| the proposal package | **unchanged**, so the Stage A grant remains valid |
| the R1–R3 baseline | untouched; all freezes PASS |

## Why the experiment is held rather than run

The owner's grant states: *"Any implementation correction requires a new freeze and fresh
authorization."* The executor is digest-bound, so a corrected executor is a **different
instrument** from the one the grant named. Executing it under the old grant would be exactly the
substitution the owner refused in INC-6 — treating semantic equivalence as authorization
equivalence.

The authorization record at `authorization/slic_r4_stage_b_execution_2026-11-25.json` has therefore
been **replaced with a fresh record bound to the corrected digests, with both flags false and no
approver** — prepared, disclosed and unsigned. It becomes executable the moment the owner grants
it; nothing else is outstanding.

**The scientific position is unchanged: no experimental evidence exists, and nothing has been
measured on R4's population.**
