# M1 Stage 3 Gate 1 — Validation Report

**Validator:** `scripts/stage3_prereg.py validate` (non-experimental checks only) · **Machine-readable:** `results/m1_stage3/validation_report.json` · **Run result:** **ALL_PASSED = True** (25/25 checks), exit 0.

| # | check | result |
|---|---|---|
| 1 | schema keys present in preregistration.json | PASS |
| 2 | criteria A–E present | PASS |
| 3 | `execution_authorized` literally `false` (and gate2 flag false) | PASS |
| 4 | stage3 seed blocks pairwise disjoint | PASS |
| 5 | stage3 seeds disjoint from ALL historical allocations | PASS |
| 6 | source hashes (15 `src/m1/*.py`) match disk | PASS |
| 7 | baseline `1c526b8` is ancestor of HEAD | PASS |
| 8 | prereg records baseline commit | PASS |
| 9 | mapping pinned to `8a757c7` in source (GNG521, 41.5, 10331) | PASS |
| 10 | frozen threshold/readout/mapping version in prereg | PASS |
| 11 | guard precedence first in failure taxonomy | PASS |
| 12 | full-drive acquisition marked FORBIDDEN in prereg | PASS |
| 13 | CP(5/5) lower = 0.025^0.2 = 0.4782 (analytic) | PASS |
| 14 | CP(0/5) upper = 1 − 0.025^0.2 | PASS |
| 15 | CP(8/8) lower = 0.6306 (textbook) | PASS |
| 16 | CP contains point estimate for all k/5 | PASS |
| 17 | CP rejects k > n | PASS |
| 18 | adversarial: guard overrides perfect retrieval → FAIL | PASS |
| 19 | adversarial: reused state not independent (seed sets disjoint + repeat-action fails) | PASS |
| 20 | adversarial: incomplete task gets no success verdict | PASS |
| 21 | adversarial: resumed run repeating completed action → FAIL | PASS |
| 22 | adversarial: shuffled cue accepted → FAIL | PASS |
| 23 | adversarial: readout alone (no registered association) → INVALID | PASS |
| 24 | adversarial: clean outcome → PASS | PASS |
| 25 | generation deterministic (byte-identical regeneration) | PASS |
| 26 | AST self-check: no execution path in generate/validate | PASS |
| 27 | results dir contains only prereg files (no fabricated outcomes) | PASS |

**Declaration:** no experiment, acquisition, probe, or substrate-state-altering run was executed during Gate 1. Validation touched only files and read-only git commands.
