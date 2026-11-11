# M1 Stage 3 — Execution Safety

## Authorization state

`results/m1_stage3/preregistration.json` → `authorization.execution_authorized: false` (hard-coded constant `EXECUTION_AUTHORIZED = False` in the generator; validator check `execution_authorized_false` PASS). No execution token exists anywhere in the package. Gate 2 execution requires a **separate, explicit, auditable user action** after independent review.

## No-acquisition-path proof (static, AST-based)

`python scripts/stage3_prereg.py ast-check` parses the generator/validator's own AST and verifies:

- **no forbidden imports** — nothing from `src.*`, `fly`, `torch`, `numpy`, `scipy` (the module is stdlib-only; experiment code is never imported, so it cannot run);
- **no forbidden calls** — no `run_experiment`, `run_probe`, `acquire`, `acquire_location`, `present_cue`, `run_trial`, `als_step`, `step_once`, `simulate_lif`, `main`;
- **subprocess is allowlisted** — every `subprocess.run` call must have literal argv[0] `"git"` and argv[1] in {rev-parse, log, status, merge-base, diff, cat-file, show} (read-only git only).

Result: **PASS** (`ast_check_no_execution_path` in `results/m1_stage3/validation_report.json`).

Note on pre-existing scripts: `src/m1/experiment.py` and `src/m1/real_probe.py` do combine orchestration with execution — they are **not** part of the frozen Gate 1 validation path and are not invoked by it; the frozen protocol's generate/validate commands are the separate, execution-free paths above, which is exactly the separation Gate 1 requires before freezing.

## Guard precedence

`max_spikes_per_trial = 150000`; a guard event fails the condition absolutely (first entry in the frozen failure taxonomy, precedence 1). A successful readout never overrides a guard event (adversarial scorer test PASS). Full-drive acquisition is marked FORBIDDEN in the frozen protocol; Stage 3 uses only the characterized per-cue path. If the per-cue path ever cannot satisfy the protocol without firing the guard, the blocker is reported — the acquisition envelope is not broadened.

## Change control

- Baseline `1c526b8` preserved and recorded; package commit recorded in the prereg (`package_commit`); source hashes of all 15 `src/m1/*.py` files frozen and re-verified against disk by the validator.
- ALS and Icarus repositories untouched (Icarus tree verified clean at `8a757c7`); ICA-M1-1 evidence, WP4-G1 historical report, n=8 evidence classification, and Stage 2 verdict B all preserved.
- Any proposed change to a frozen scientific parameter is an **open decision** requiring review — never silently implemented.
- `results/m1_stage3/` contains only `preregistration.json`, `seed_manifest.json`, `validation_report.json` — no fabricated or simulated experimental outcomes (validator check PASS).
