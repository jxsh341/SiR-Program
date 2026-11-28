# V4 PACKAGE INTEGRITY INCIDENT REPORT

**Protocol:** M1-STAGE3-V4 · **Date:** 2026-11-15 · **Status:** CLOSED (read-only reconciliation complete)
**Scope:** provenance of `results/m1_stage3_v4/` and its execution evidence. The scientific result is reported separately and is **not** affected by this incident report. **M1 is not claimed qualified.**

This report lives under `audit/` on purpose: it is outside the `docs/M1_STAGE3_V4*.md` glob, so it can never be swept into a future freeze's pin set.

---

## 1. Executive summary

The V4 execution was **bound to the originally authorized artifacts**: the runner verified the authorization's hash bindings immediately before execution (20/20 checks ok), and all 10 `attempt_begin` ledger records carry exactly one hash set — the authorized one. The runner, preregistration and coordinator on disk today are still **byte-identical** to the authorized bytes.

The incident is narrower and different from "wrong package executed": **one pinned source file was modified during the execution window**, and **two re-freezes were performed after execution**, which rewrote the seed manifest and frozen manifest and therefore changed the package's identity hash. The authorized bytes of those two artifacts (plus the validation report) are **not recoverable** from any authoritative source. One modified artifact (the R3 freeze-review doc) **is** recoverable byte-exact and has been recovered and preserved.

## 2. The four package identities (kept strictly distinct)

| Identity | manifest sha256 | seed_manifest sha256 | pins | Status |
|---|---|---|---|---|
| **A. Original authorized package** (09:57 freeze, bound in `authorization/v4_execution_authorization_2026-11-15.json`) | `7dfdfa4d19470615924f4cceb4f7b83c353537f72aa520728c926fae396f78be` | `231cf3833579aea4b4afcd7016688f9263958302e815bd59d114c4096a8202db` | 74 | **Not on disk; bytes not recoverable** |
| **B. Executed experiment** (hash bindings recorded by the runner at 10:03–13:24) | prereg `aa05de4c…` / seed `231cf383…` / runner `b18c73ff…` | (as left) | — | Fully recorded in `execution/`; see §5 |
| **C. Current modified package** (after re-freezes #1 and #2) | `cbfa011d04a45c3df9fe1d69a24bff767206e3e33b088c69db71d4be8f570351` | `c1ef4be51f345f005ee1e615c8d7551da3f5bae8c6deda068636174d375ae9e4` | 75 | On disk; self-consistent (all 75 pins verify) |
| **D. Recovered historical artifact** | — | — | — | R3 doc pre-10:09 version, sha256 `0a359b6e…`, hash-verified; preserved under `audit/v4_integrity_incident_preserved/recovered/` |

Re-freeze #1 (≈13:32): manifest `7c5c6d3b…`, seed `735e0204…`, 74 pins. Re-freeze #2 (13:37:59): manifest `cbfa011d…`, seed `c1ef4be5…`, 75 pins (the execution report was written at 13:35:27 and added as the 75th pin).

## 3. Provenance reconciliation (owner directive §2, all five questions)

1. **Hashes recorded in the original authorization** — manifest `7dfdfa4d…`, prereg `aa05de4c2747dc4ec07bd5f4d1df6a673e3f22cbb3edc17396f1ac1dddce8ed9`, seed `231cf383…`, runner `b18c73ff52e7f599df2b4be1bb2c3b73777c7adc21bb10503a70e8c1612c7cab`, coordinator `0b848c28a088b45bf69b13d588116a2d32908bc912a2f28f7addf78bfe842311`. Authorization file mtime 2026-11-15T10:01:50. Scope: outdir `results/m1_stage3_v4/execution`, n_units 10, families `e2e`, `e2e-icarus-only`.
2. **Hashes verified immediately before execution** — from the runner's own stdout (`v4_exec2.log`, preserved): 20/20 authorization checks ok; provenance block = prereg `aa05de4c…`, seed `231cf383…`, runner `b18c73ff…`, protocol_id `M1-STAGE3-V4`. **Identical to the authorization.**
3. **Hashes recorded by every attempt_begin** — 10 records in `execution/attempts.jsonl`; `protocol_sha256`, `seed_manifest_sha256` and `runner_sha256` each have exactly **one distinct value** across all 10 units, equal to the authorized values.
4. **Current hashes on disk** — preregistration.json = `aa05de4c…` **MATCH**; `src/m1/stage3_matrix_v4.py` (runner) = `b18c73ff…` **MATCH**; `src/m1/coordinator.py` = `0b848c28…` **MATCH**; `seed_manifest.json` = `c1ef4be5…` **DIFFERS**; `FROZEN_PROTOCOL_MANIFEST.json` = `cbfa011d…` **DIFFERS**. Full records: `CURRENT_STATE_HASHES.json` in this directory.
5. **Timestamps of every modification and re-freeze** — see §4 timeline (filesystem mtimes, local UTC+2).

**Conclusion:** every executed unit was bound to the originally authorized preregistration, seed manifest and runner. The executed experiment (B) is therefore bound to the authorized package (A) on the runner/prereg/seed axes. What changed on disk afterward is the package *bookkeeping* (manifest, seed manifest, validation report, one pinned doc), i.e. identity (C) — not the executed bindings.

## 4. What was modified during execution (the incident)

Execution window: `execution/PLAN.json` written **10:03:07** → evidence finalised **13:24:48**.

- **10:09:02 — `docs/M1_STAGE3_V4_R3_FREEZE_REVIEW.md` was modified, inside the execution window.** It was a pinned file in the authorized 74-pin manifest (authorized pin `0a359b6e140811970368e9e8d48e7240143bfa2cceec5856ffc9e9352d168292`). The change was the addition of a "5b" block; removing that block restores the pinned bytes exactly (verified, §6). No runner code was touched (runner hash still matches).
- **Post-execution, two re-freezes** rewrote `preregistration.json` + `seed_manifest.json` (13:36:14) and `validation_report.json` + `FROZEN_PROTOCOL_MANIFEST.json` (13:37:59), and wrote `docs/M1_STAGE3_V4_EXECUTION_REPORT.md` (13:35:27).
- A first, failed execution attempt exited 1 with `ImportError: attempted relative import beyond top-level package` (`real_als.py`); the successful run (which produced all evidence) was a separate invocation. Both logs preserved.

**Why re-freezing changed package identity:** the freezer embeds a wall-clock microsecond timestamp (`generated`) in the seed manifest and validation report and re-pins every file, so each freeze yields different bytes and a different manifest/seed hash even when the scientific content is unchanged. That is why identity C differs from A.

**Seed-manifest content finding:** the current seed manifest's *scientific* content is unchanged from the authorized one — `stage3_allocations` is identical to the frozen V3 seed manifest's, and `new_units`, `carry_forward_units`, `preserved_exclusions` match the preregistration scope exactly. Only the wall-clock stamp and package-internal bookkeeping differ.

## 5. Which execution evidence remains independently verifiable

- `execution/attempts.jsonl`: 10 units, 10 in final status (6 FAILED, 4 COMPLETED), ledger validates; **zero** `GUARD_FIRED`, `LifecycleError`, `ModuleNotFoundError`, or error fields. Each unit's recorded hash bindings equal the authorized values (§3.3), and the runner those bindings name is still on disk byte-identical, so the bindings are checkable against a live artifact.
- `execution/PLAN.json`, `units.json`, `stage3_results_v2.json`: present, hashed, preserved (backups `v4_exec_backup{,2}` in scratch; copies under `preserved/`).
- V3 execution evidence: **unchanged** (all four files hash-match their recorded values; mtimes 2026-11-14).
- Current V4 package is internally self-consistent: all 75 pins in the current manifest verify against disk.

## 6. Recovery from authoritative records only (owner directive §3)

Sources exhausted, all read-only: preflight captures, authorization records, git objects, backups, execution logs, session transcript, OS-level locations.

- **Recoverable (byte-exact, hash-verified):** the pre-10:09 `docs/M1_STAGE3_V4_R3_FREEZE_REVIEW.md`. The independent reviewer's read-only preflight captures (`v4pf_final2.json`, `v4pf_z.json`, preserved) pin it at `0a359b6e…`; removing the added 5b block from the current doc reproduces exactly `0a359b6e140811970368e9e8d48e7240143bfa2cceec5856ffc9e9352d168292`. Preserved at `audit/v4_integrity_incident_preserved/recovered/M1_STAGE3_V4_R3_FREEZE_REVIEW.pre-5b.md`. This is recovery against an authoritative pin, not fabrication.
- **NOT recoverable — explicit limitation:** the authorized bytes of `results/m1_stage3_v4/seed_manifest.json` (`231cf383…`), `FROZEN_PROTOCOL_MANIFEST.json` (`7dfdfa4d…`) and `validation_report.json` exist in **no** authoritative source: `results/*` is gitignored (0 git objects match `m1_stage3_v4`; dangling blobs are unrelated numpy/zarr data), the scratch backups cover only `execution/`, every preflight capture predates the 09:57 authorized freeze and none contains the authorized hashes' bytes, and the transcript holds hashes only. Both artifacts embed a wall-clock microsecond stamp written at freeze time. **This loss is permanent.** A brute-force seed search (75,000,000 candidates) was run before the directive and found no match; it has been terminated and no reconstruction was written.

## 7. What can and cannot be established

**Can be established:** the executed units ran the authorized runner against the authorized preregistration and were recorded under the authorized seed-manifest hash; the current runner/prereg/coordinator are still the authorized bytes; the seed manifest's scientific allocations are unchanged; V3 evidence untouched; no guard fired; the current package is self-consistent.

**Cannot be established:** byte-identity between the current package and the authorized package (the authorized manifest/seed/validation-report bytes are unrecoverable); that the on-disk package during execution was byte-identical to the authorized one at every instant (the R3 doc changed at 10:09:02); anything about V1/V2/V3 provenance (out of scope, untouched).

## 8. Restrictions honored (owner directive §5)

No new experiments · no re-execution · no new freeze · no changes to V1/V2/V3 evidence (hash-verified unchanged) · no changes to ALS or Icarus · no additional timestamp searches (all search processes killed and confirmed 0 alive; the pre-directive brute-force search is terminated) · no reconstructed artifacts presented as byte-identical (no `*_authorized.json` files exist) · nothing overwritten or deleted — preservation was done by copying into `audit/v4_integrity_incident_preserved/` and hashing, with originals left in place.

## 9. Preserved artifacts

`audit/v4_integrity_incident_preserved/` contains `PRESERVATION_MANIFEST.json` (56 copied+hashed files: execution logs, 6 preflight captures, verdict outputs, search log, background-process log records, the independent review's artifacts), `CURRENT_STATE_HASHES.json`, `recovered/` (the hash-verified pre-5b R3 doc), and this report. Original evidence locations are unchanged.
