# M1 Stage 3 Gate 1 — Experimental Preregistration (master document)

**Protocol:** `M1-STAGE3-GATE1` v1.0.0 · **Baseline:** `1c526b8` · **Machine-readable:** `results/m1_stage3/preregistration.json` (generated deterministically by `scripts/stage3_prereg.py generate`; validated by `... validate`; AST-checked by `... ast-check`)
**Authorization state:** `execution_authorized: false` — hard-coded, verified by validation. Gate 2 requires a separate, explicit, auditable authorization action.

## What is frozen

- **Substrate baselines:** Icarus `fly-cognition@8a757c7`, pristine hash `384406e9278ae0c0`, api 1.1.0; ALS checkpoint `seed_000/checkpoint.pt` (step 3200). Source hashes of all 15 `src/m1/*.py` files are recorded in the prereg and re-verified against disk by the validator.
- **Location mapping:** ICA-M1-1 pinned to `8a757c7`; cue L_A = GNG521 `[15957, 16327]`; readout MN9_L `10331`; retrieval threshold **41.5 Hz (inclusive)**; acquisition = per-cue characterized path only (sugar drive 17 bodies @200 Hz, 20 trials × 1000 ms). **Full-drive acquisition is FORBIDDEN** (guard fires). Guard `max_spikes_per_trial=150000` has **absolute precedence**.
- **Environment fingerprint:** hybrid venv python 3.11.15, numpy 2.4.3, scipy 1.17.1, torch 2.15.0+cpu, pytest 9.2.0; Icarus venv python 3.11.9, numpy 1.26.4, scipy 1.17.1 (no torch by design).
- **Seeds:** see `M1_STAGE3_SEED_AND_INDEPENDENCE_AUDIT.md` and `results/m1_stage3/seed_manifest.json` (programmatically verified disjoint from all historical spaces and internally).
- **Thresholds:** unchanged from `docs/SIR_M1_ACCEPTANCE_CRITERIA.md` (fixed pre-run per OD-8): A ≥4/5 + controls ≤1/5; B 5/5 + perturbation 5/5; C 5/5 + planning-disabled ≥4/5 fail; D ≥4/5 verified change + learning-disabled none ≥4/5; E 5/5 resume-equivalent + restart-from-scratch ≥4/5 fail; E2E all five in one run 5/5 + integration benefit ≥4/5.
- **Statistics:** Clopper–Pearson exact 95% CIs (implementation boundary-tested: 8/8 → lower 0.6306 textbook value); denominators fixed (8 independent acquisitions for substrate claims, 5 env seeds for task claims, 5 twin pairs for resume); repeated retrieval probes never pooled as independent reps.
- **Failure taxonomy:** GUARD_FIRED (precedence 1, FAIL) → INCOMPLETE_TASK → REPEATED_COMPLETED_ACTION → SHUFFLED_CUE_ACCEPTED → CONTROL_NOT_DISCRIMINATING (INCONCLUSIVE) → READOUT_ALONE_CLAIMED (INVALID).

## What this protocol is designed to distinguish

Genuine subsystem contribution vs. shortcut, leakage, baseline, or coordinator-only behaviour — via the negative controls (`M1_STAGE3_NEGATIVE_CONTROLS.md`), the shuffled-cue and memory-disabled load-bearing controls, obstacle-by-collision (never ground-truth reads), and attribution rules (OD-4a: B is coordinator-owned; readout alone is never retrieval).

## Evidence boundaries (must remain true)

1. Stage 2 = integrated with explicit limitations (verdict B preserved). 2. Reference A–E success ≠ real-substrate A–E success. 3–5. Icarus n=8 = historical report-only; raw JSON unrecoverable; authorization unresolved. 6. ALS live inspection ≠ persistent memory or general reasoning. 7. Location mapping demonstrated only within its characterized regime. 8. Coordinator reasoning explicit/deterministic. 9. No general episodic memory / general reasoning claims. 10. **Stage 3 has not been executed.**

## Execution restrictions (frozen)

No acquisition runs, no ALS learning runs, no pilots, no exploratory substrate-altering runs, no parameter changes, no replacement/additional repetitions. Protocol validation contains no acquisition path — proven by AST self-check (`ast-check` PASS): the generator/validator imports no `src.*`/`fly`/torch module, makes no experiment calls, and its only `subprocess.run` uses are literal read-only git commands.
