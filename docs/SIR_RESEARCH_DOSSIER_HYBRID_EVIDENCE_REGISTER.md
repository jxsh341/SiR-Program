# SiR Research Dossier — Hybrid Evidence Register (WP3 dossier, read-only)

Every major claim classified: **1** experimentally demonstrated · **2** implemented, not
experimentally demonstrated · **3** partially demonstrated · **4** proposed · **5** not
demonstrated · **6** negative / rejected result. Stage 3 v2 execution is **active** — its live
outputs are not inspected and no v2 outcome row exists below.

| # | Claim | Class | Commit | Artefact | Validation |
|---|---|---|---|---|---|
| 1 | Coordinator loop solves the seeded GridFetch task with discriminating controls | 1 (reference substrate only) | Stage-2 `1c526b8` | `prototypes/results/m1_experiment.json` | reference matrix A–E PASS; controls fail as designed |
| 2 | Coordinator/environment cross-process resume is bit-equivalent to the twin | 1 (coordinator/env continuity only) | `1c526b8` | `tests/test_m1_cross_process_resume.py` | trajectory + final hash identical; 0 repeated actions |
| 3 | Impossible task → honest GOAL_UNREACHABLE stop-and-report | 1 (reference) | `9c36cd5` | `docs/M1_IMPOSSIBLE_TASK_SPECIFICATION.md` | 5/5 seeds, same-seed reachable control completes |
| 4 | Real Icarus acquires/retains a characterized association (25-edge footprint, 0.0→83.0 Hz vs 41.5, blanks stable, guard silent) | 3 — component level, **n=1** | `7d4541b` (prereg) | `prototypes/results/m1_real_icarus_probe.{json,log}`, `docs/M1_ICARUS_CONTRACT_PROBE.md` | preregistered 5 criteria all met, n=1 |
| 5 | Icarus n=8 replication rate | 5 | — | raw JSONs unrecoverable | WP4-G1: report-only, not promoted; authorization unresolved |
| 6 | Whole-sugar_R-as-cue acquisition | 6 (guard fires 163,356 > 150,000) | Icarus audit §5 | `docs/M1_ICARUS_CONTRACT_PROBE.md` §4 | stability failure, configuration outside envelope |
| 7 | WP2 P1 negative-acquisition / reversal | 6 | Icarus repo | `fly-cognition/ICARUS_COGNITIVE_READINESS.md` | transfer weak / reversal negative — preserved |
| 8 | Real ALS live-session + checkpoint inspection integrated read-only | 2 (interface demonstrated; causal role unproven) | `55d7086`/`f901870`, `1c526b8` | `docs/M1_ALS_LIVE_INSPECTION_*.md` | 6 contract tests; digest invariance; uninspected-twin equivalence |
| 9 | ALS progress probe is a correlate, not a cause | 6 (causal claim rejected) | WP1 audit | `Artificial Learning System/artificial_cns/ALS_COGNITIVE_READINESS.md` | decodable 8/8, causally used 2/8 → ALS state non-authoritative |
| 10 | Real ALS + real Icarus integrated in the loop, owner-labelled journalled state | 3 — verdict B, explicit limitations | `1c526b8` | `docs/M1_STAGE2_PROGRESS_REPORT.md`, `docs/M1_REAL_SUBSTRATE_QUALIFICATION_STATUS.md` | component tests PASS; full real matrix never passed |
| 11 | Stage 3 v1 real-substrate matrix (48 units) | 6 — executed, NOT QUALIFIED | `e907a95` | `results/m1_stage3/execution/`, `docs/M1_STAGE3_EXECUTION_COMPLETION_REPORT.md` | acquisition 0/8 CP [0.000,0.369]; controls passed → INCONCLUSIVE on B; RC1/RC2/RC3 diagnosed |
| 12 | Gate 2 safety infrastructure (namespace lock, external authorization, append-only fail-closed ledger, hash-chained journals, single scope) | 1 (infrastructure, adversarially reviewed) | `ee17744`,`a17866e`,`69b20aa`,`f9685a7` | `docs/M1_STAGE3_GATE2_*` | 66 first-hand probes; 3-process contention rcs [6,0,6]; 5 ledger + 9 journal tamper classes detected |
| 13 | v2 frozen design (93 units / 18 families, characterized path, guard absolute) + runner remediated + final review | 2 (design verified; outcome pending) | — | `results/m1_stage3_v2/` frozen package; `docs/M1_STAGE3_GATE2_V2_*`; runner `78b3faa1…` | preflight 28/28; V2-F1…F8 all PASS; final review READY TO AUTHORIZE; WP7 framework |
| 14 | Stage 3 v2 execution outcome | 5 — active, not inspected | — | (live outputs excluded from this dossier) | to be audited per WP7 after completion |
| 15 | Persistent episodic/semantic memory beyond coordinator journal | 5 | — | both audits | ABSENT in ALS and Icarus |
| 16 | General reasoning; Level 2; AGI/frontier | 5 | — | `docs/M1_STAGE3_BASELINE_AUDIT.md` | no claim made |
| 17 | Full suite green at Stage 2 | 1 (engineering) | `1c526b8` | `tests/` | 182 passed / 2 skipped (real-Icarus tests opt-in) |
| 18 | v2 runner remediation verified (F1–F8) | 1 (non-experimental tests) | — | `tests/test_m1_stage3_v2_remediation.py`, `docs/M1_STAGE3_GATE2_V2_REMEDIATION_REPORT.md` | 12/12 remediation tests; suite 35 passed/2 skipped; preflight 28/28; frozen hashes unchanged; no execution in tests |
