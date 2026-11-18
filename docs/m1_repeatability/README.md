# M1 repeatability evidence

The evidence artefacts for `docs/M1_REPEATABILITY_REPORT.md`.

These are the per-configuration reports and the aggregate from the repeatability
grid, run on the REAL ALS and Icarus substrates. They live under `docs/`
rather than `results/` because `results/` is gitignored and the evidence has
to be committed to be reviewable.

| File | What it is |
|---|---|
| `real_L_A_seed0.json` | L_A at seed base 7_200_000 — 87.0 Hz, 6/6 |
| `real_L_A_seed1.json` | L_A at seed base 7_210_000 — 88.0 Hz, 6/6 |
| `real_L_A_seed2.json` | L_A at seed base 7_220_000 — 82.0 Hz, 6/6 |
| `real_L_A_loc.json` | L_A at seed base 7_230_000 — 84.0 Hz, 6/6 |
| `real_L_B_loc.json` | L_B at seed base 7_240_000 — 62.0 Hz, 6/6 |
| `real_L_C_loc.json` | L_C at seed base 7_250_000 — 5.0 Hz, 5/6 |
| `real_L_D_loc.json` | L_D at seed base 7_260_000 — 23.0 Hz, 5/6 |
| `repeatability-real-both.json` | the aggregate: per-capability counts, Wilson intervals, readout summary |

**This is DEMONSTRATION evidence, not experimental evidence.** No experimental seed
was consumed, no acceptance criteria were frozen in advance, and it supports no
Level 2 claim. The seed bases are in the harness's own band (7_200_000+), disjoint
from the Icarus protocol base (3_300_000), the G2/G3 VAL seed space and the M1
demonstration base.

**The grid was executed twice, independently, and every configuration reproduced
bit-identically** — same readouts, same verdicts, including both failures.

Reproduce with:

```
cd "SIR program"
python scripts/m1_repeatability.py --substrate real --grid both --seeds 3
```
