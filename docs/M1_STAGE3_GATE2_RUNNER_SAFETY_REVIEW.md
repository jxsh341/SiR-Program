# M1 Stage 3 — Gate 2 Runner Preparation & Safety Review

**Deliverable:** `src/m1/stage3_matrix.py` (NEW file — the frozen package is untouched;
`freeze-check` after this commit: **FREEZE_INTACT=True**).
**Runner sha256:** `ae77b43f93552abfd42aa2e4e2d46762c11bef4d5022c8bd3ca86b124304fb02`
(to be pinned in the Gate 2 authorization record together with the prereg hash `719a8130…3318f`
and seed-manifest hash `7c735b91…`).
**Status: PREPARED AND SAFETY-REVIEWED. NOT AUTHORIZED. NOTHING EXECUTED.**

## Reviewer checklist → implementation

| requirement | how the runner satisfies it | evidence |
|---|---|---|
| Runner implemented and independently reviewed | implemented; this doc is the review; safety tests `tests/test_m1_stage3_runner_safety.py` 7/7 PASS | below |
| Source hash added to the execution manifest | runner is NOT in the frozen manifest (deliberately — adding it would drift the freeze); its sha256 is recorded here and must be pinned in the Gate 2 authorization record, which the runner verifies against its own file hash | `verify_authorization` |
| Preflight verifies frozen protocol + seed hashes before any acquisition | `preflight()` recomputes sha256 of all four pinned files, checks `--expect-prereg-sha256`, seed-manifest hash, frozen params (41.5 Hz / 10331 / `8a757c7` / entry-point allowlist / guard precedence), and the frozen `execution_authorized=false`; heavy modules (torch/fly/real_*) are imported ONLY inside `execute()`, after all gates | live run below |
| Failed verification terminates without acquiring anything | any preflight failure → exit 2 before any import; missing/invalid authorization → exit 3; test asserts `NO_TORCH`/`NO_FLY` in the refused process and no `execution/` dir created | tests 3–4 |
| Authorization explicitly identifies exact runner + protocol hashes | `--authorization <record.json>` must contain `authorized: true`, `protocol_id`, `runner_sha256`, `prereg_sha256`, `seed_manifest_sha256`, all verified; any mismatch → exit 3 | test 5 |

## Runtime safety inside execution (post-authorization only)

- Fresh adapter instance per experimental unit (frozen independence rule) — new `RealIcarusAssociativeMemory` per acquisition rep, new `RealALSWorkingMemory(seed=…)` + Icarus adapter per env seed.
- `_GuardedIcarus` exposes only `acquire_location` / `retrieve_location` / `probe` / `location_of` / `snapshot` / `restore`; full-drive `acquire`, `present_cue`, `erase` raise `SafetyViolation` (test 6).
- Guard events have absolute precedence in scoring (verdict FAIL regardless of readout).
- Results written only under `--out` (`results/m1_stage3/execution/`).

## Live safety demonstration (run now, no authorization, no acquisition)

```
$ python -m src.m1.stage3_matrix --preflight-only
… all preflight checks PASS …
PREFLIGHT_OK prereg_sha256=719a8130f6a4f8d40315d5a38701bcbc960b8e428eb9368902016e1c9043318f
  runner_sha256=ae77b43f93552abfd42aa2e4e2d46762c11bef4d5022c8bd3ca86b124304fb02
  (authorization record not required for preflight-only); no execution performed   → exit 0

$ python -m src.m1.stage3_matrix            # no --authorization
NOT_AUTHORIZED — terminating before any substrate load or acquisition              → exit 3, NO_TORCH, NO_FLY
```

## What this does NOT establish

The runner existing does not authorize execution, and 28/28 protocol checks + 7/7 runner-safety
tests do not establish that the experiments will pass or that M1 is achieved. Gate 2 requires:
implementation review of this runner, pinning of its hash in an authorization record naming the
exact runner/prereg/seed hashes, and a separate explicit authorization decision. The frozen
protocol is unchanged; `execution_authorized=false` everywhere.
