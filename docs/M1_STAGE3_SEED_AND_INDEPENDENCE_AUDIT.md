# M1 Stage 3 — Seed and Independence Audit

Machine-readable: `results/m1_stage3/seed_manifest.json`. Validator checks (all PASS): stage3 blocks pairwise disjoint; stage3 disjoint from every historical allocation; generation deterministic.

## Historical allocations (inspected from actual manifests, not assumed)

| space | seeds | source |
|---|---|---|
| env reference matrix | 0–4 | `src/m1/experiment.py` SEEDS |
| Icarus pre-ICA-M1-1 spaces | 3_000_000–3_220_000 | per `fly-cognition/scripts/ica_m1_experiment.py` `draw_seeds` docstring |
| Hybrid Stage 1 probe acquisition | 3_300_000–3_300_019 (20 trials) | `src/m1/real_probe.py` defaults |
| Hybrid Stage 1 probe blanks | 3_400_000–3_400_004 | `real_probe.py` `blank_seed_base` |
| ICA-M1-1 draw | 58 seeds drawn from Random(20261112) in nominal range 3_400_000–3_420_000 (actual 3_400_127–3_419_824) | `results/ica_m1/launcher_manifest.json` |
| Stage 2 real test acquisition | 3_500_000–3_500_019 | `tests/test_m1_location_mapping.py` |
| Stage 2 real test blanks | 3_600_000–3_600_004 | same |
| Stage 2 retrieval probes | 1–4 (Icarus InputEvent stream only) | same |
| ALS port torch seed | 42 (default; also used by unit tests) | `src/m1/real_als.py` |

## Finding (reported, not silently fixed): nominal range overlap

The Stage 1 probe's blank range (3_400_000–3_400_004) lies **inside** ICA-M1-1's nominal draw range (3_400_000–3_420_000). Verified programmatically against `launcher_manifest.json`: **no actual collision occurred** (drawn minimum is 3_400_127; no overlap with 3_300_000–3_300_019, 3_400_000–3_400_004, 3_500_000, or 3_600_000–3_600_004). The ranges nominally overlap, so future draws in 3.4M must be treated as occupied; Stage 3 avoids all of it.

## Stage 3 allocation (frozen, all disjoint)

| stream | seeds | purpose |
|---|---|---|
| env task seeds | 100–104 | 5 loop-level seeds per condition |
| ALS torch seeds | 500_000–500_004 | one independent ALS session RNG per task seed |
| Icarus acquisition | 8 reps × 20 trials: 4_000_000 + rep*100 + t (→ 4_000_000–4_000_799) | independent substrate acquisitions; denominator for A/D substrate claims |
| Icarus retention blanks | 8 reps × 5: 4_100_000 + rep*10 + b | retention probes |
| Icarus retrieval probes | 4_200_000–4_200_099 | repeated probes — NOT independent units |
| Icarus wrong-cue / innate probes | 4_300_000–4_300_099 | negative controls |

## Independence rules (frozen)

- Repeated retrieval probes of one acquired association are **never** counted as independent acquisition repetitions — the acquisition denominator is 8, full stop.
- Training (acquisition) seeds and probe seeds are separate streams; no overlap (validator-enforced).
- Each acquisition rep starts from a **fresh pristine substrate** (hash `384406e9278ae0c0` verified pre/post); reused substrate state is not an independent rep (adversarial scorer test enforces).
- Env seeds, ALS torch seeds, Icarus seeds are independent RNG streams; scenario generation is deterministic per env seed.
- Denominators per claim type: substrate claims n=8 acquisitions; task claims n=5 env seeds; resume claims n=5 twin pairs.
