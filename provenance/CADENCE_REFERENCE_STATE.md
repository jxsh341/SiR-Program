# The upstream's published receipt: the producing code state IS recoverable

**Finding:** the published benchmark receipt names the sha256 of every
source file that produced it, so the producing code state is identifiable
in principle. A full scan of the released history finds it exactly.

| | |
|---|---|
| receipt | `benchmarks\recall\results\finite-2-2026-10-08.json.gz` |
| receipt's `cadence_version` | **0.77.0** |
| receipt's platform | macOS-15.3-arm64-arm-64bit-Mach-O |
| receipt's python | 3.13.0 (main, Oct 25 2025, 10:45:11) [Clang 17.0.0 (clang-1700.0.13.5)] |
| receipt's numpy | 2.5.3 |
| receipt's threads | `{"MKL_NUM_THREADS": "1", "NUMEXPR_NUM_THREADS": "1", "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1"}` |
| evaluated checkout | `d4a2cd09513d` (version 0.95.0) |
| protocol digest | `a91ddb6755ed476b...` - matches the shipped `protocol-finite-2.json` |
| source files named by the receipt | 57 |
| remote tags examined | 158 |
| commits examined | 632 of 632 |
| **matching commits** | **1** |

**Verdict: RECOVERABLE.**

the receipt's producing code state IS present in the released history; a faithful reproduction is possible by checking that commit out

## Why this is its own finding

The receipt's own declaration reports version `0.77.0`, and its source
manifest names 57 file digests. The producing state is the commit
below - released in `v0.78.0` and every tag since. That is what makes
the published result independently verifiable: **by digest, from the
released history**, not by trusting a version string.

It also corrected an earlier conclusion in this programme. An
intermediate scan had reported the reference state as unrecoverable; it
had checked only the commits touching `src/cadence/brain.py` and
compared truncated digest prefixes. The full scan of all 632 commits
against all 55 library files finds it.

The consequence for the reproduction itself is that a receipt must be
reproduced with the code state that produced it: a 0.77.0 receipt is not
a like-for-like target for a 0.95.0 checkout, and on identical hardware
the two differ by 9x in runtime.

## Machine-readable

- `prototypes/results/cadence_reference_state.json`
- `provenance/CADENCE_UNRECOVERABLE_REFERENCE_STATE.md` (this file)
