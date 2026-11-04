# `notes/` — superseded working notes

**These files are historical working documents. They are superseded by
[`../HYBRID_ARCHITECTURE_REPORT.md`](../HYBRID_ARCHITECTURE_REPORT.md) and
[`../AUDIT_REPORT.md`](../AUDIT_REPORT.md).**

They predate Stages 1-12 and describe an earlier state of the codebase. Do not
cite them; cite the two reports at the repo root.

| File | Date | Status |
|------|------|--------|
| `research_plan.md` | 2026-10-31 | Superseded |
| `integration_analysis.md` | 2026-10-31 | Superseded |
| `experimental_results.md` | 2026-11-01 | Superseded |
| `final_summary.md` | 2026-11-01 | Superseded |
| `final_results.md` | 2026-11-01 | Superseded — contains the `src/` framework verification section, now covered by `tests/` and `src/verification.py` |
| `final_report.md` | 2026-11-01 | Superseded |
| `final_report_v2.md` | 2026-11-01 | Superseded |
| `updated_results.md` | 2026-11-01 | Superseded |
| `FINAL_COMPLETE_REPORT.md` | 2026-11-02 | Superseded |

## Known issues in these documents

Corrected during the 2026-11-04 audit, but the stale text remains in the files:

- **`final_results.md`** claims *"SiLIFIntegration: full forward + backward, all
  params get gradients"*. Against the code as it stood, `forward()` raised
  `TypeError` on every call (it passed the `(u, w, s)` state tuple to
  `nn.Linear`). The claim is true again after the fix, and is now guarded by
  `tests/test_framework.py`.
- **Local plasticity.** These notes report a local-plasticity norm of ~0.0054
  and conclude local plasticity is ineffective. The scripts that produced that
  number (`final_experiment.py`, `extended_experiment.py`) computed the update
  but never applied it to the weights, so the figure measures the size of a
  computed-but-unapplied update rather than its effect on learning. The
  headline benchmark results were obtained with local plasticity disabled.

See `../AUDIT_REPORT.md` §4.6 for the full analysis.
