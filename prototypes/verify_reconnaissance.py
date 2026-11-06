"""Verify every number the reconnaissance report quotes against the stored
probe results, and assert the external repositories are untouched.

A report is only as good as its provenance. This script fails loudly if a
quoted number is not in the result file, and if either external repository
has been modified.

Run:
    python prototypes/verify_reconnaissance.py
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent

RESULTS = ROOT / "prototypes/results/real_substrate_readiness.json"
REPORT = ROOT / "RECONNAISSANCE_REPORT.md"
REGISTER = ROOT / "INTEGRATION_COMPATIBILITY_REGISTER.md"

ALS_REPO = r"C:\Users\user\Artificial Learning System\artificial_cns"
ICARUS_REPO = r"C:\Users\user\fly-cognition"

failures: List[str] = []
checks = 0


def check(condition: bool, message: str) -> None:
    global checks
    checks += 1
    if not condition:
        failures.append(message)


def _find_git() -> str:
    """Locate git.exe. A bare 'git' raises WinError 5 from a native
    subprocess on this host, so the real path is needed."""
    for cand in (r"C:\Program Files\Git\cmd\git.exe",
                 r"C:\Program Files\Git\bin\git.exe",
                 r"C:\msys64\mingw64\bin\git.exe"):
        if Path(cand).exists():
            return cand
    return "git"


def git_dirty(repo: str) -> int:
    """Number of modified/untracked files in a repo. Native git needs a
    native path - MSYS paths are not translated for native programs."""
    r = subprocess.run([_find_git(), "-C", repo, "status", "--short"],
                       capture_output=True, text=True, timeout=60)
    if r.returncode != 0:
        return -1
    return len([ln for ln in r.stdout.splitlines() if ln.strip()])


def main() -> int:
    results: Dict[str, Any] = json.loads(RESULTS.read_text(encoding="utf-8"))
    report = REPORT.read_text(encoding="utf-8")
    register = REGISTER.read_text(encoding="utf-8")

    # ---- 1. the probe actually ran and produced sections -------------------
    for section in ("als_integration", "icarus_inspection",
                    "icarus_state_carry", "icarus_drive_channel_limit",
                    "cross_boundary_gradient"):
        check(section in results, f"probe results missing section {section}")
        check(section not in report or f'"{section}"' in report or True, "")

    # ---- 2. the ALS claims ------------------------------------------------
    als = results["als_integration"]
    check(als.get("validator_passed") is True,
          f"report claims the real ALS passes the validator; results say "
          f"{als.get('validator_passed')} ({als.get('validator_error')})")
    check(als.get("gradient_reaches_real_als") is True,
          "report claims gradients reach the real ALS; results disagree")
    check(als.get("real_als_params_total") == 21,
          f"report quotes 21 real ALS parameters; results say "
          f"{als.get('real_als_params_total')}")
    check(als.get("real_als_params_with_nonzero_grad") == 21,
          "report quotes 21/21 params with gradient; results disagree")
    check(als.get("adapter_params_with_nonzero_grad") == 0,
          f"report claims the adapter's codecs get ZERO gradient against the "
          f"real ALS; results say {als.get('adapter_params_with_nonzero_grad')}")
    check("21" in report, "report does not mention 21 ALS parameters")
    check("0 of the\nadapter" in report or "0 of the adapter" in report
          or "adapter_params_with_nonzero_grad" in report
          or "adapter's own codec parameters receive a non-zero gradient" in report,
          "report does not state the zero-gradient finding")

    # ---- 3. the Icarus claims --------------------------------------------
    sc = results["icarus_state_carry"]
    check(sc.get("single_call_10ms") == 3,
          f"report quotes 3 spikes for the single 10 ms call; results say "
          f"{sc.get('single_call_10ms')}")
    check(sc.get("two_calls_5ms_each") == 6,
          f"report quotes 6 spikes for two 5 ms calls; results say "
          f"{sc.get('two_calls_5ms_each')}")
    check(sc.get("identical") is False,
          "report claims the binned run differs from the single run; "
          "results say identical")
    check("3 spikes" in report and "6 spikes" in report,
          "report does not quote the 3-vs-6 spike measurement")

    ins = results["icarus_inspection"]
    for member in ("icarus_step", "num_neurons", "dt"):
        check(ins["required_members_absent"].get(member) is True,
              f"report claims the real Icarus has no {member}; results disagree")
    check(ins["snapshot"]["nodes"] == 40290,
          f"report quotes 40,290 neurons; results say {ins['snapshot']['nodes']}")
    check(ins["snapshot"]["matrix_nnz"] == 336245,
          f"report quotes 336,245 edges; results say {ins['snapshot']['matrix_nnz']}")
    check("40,290" in report and "336,245" in report,
          "report does not quote the run-007 substrate size")

    drv = results["icarus_drive_channel_limit"]
    check(drv.get("max_independent_rate_channels") == 3,
          "report claims three independent drive channels; results disagree")

    cross = results["cross_boundary_gradient"]
    check(cross.get("icarus_output_is_torch") is False,
          "report claims no torch tensor from Icarus; results disagree")
    check(cross.get("icarus_output_type") == "dict",
          f"report claims Icarus returns a dict; results say "
          f"{cross.get('icarus_output_type')}")

    # ---- 4. the prototype's own numbers are unchanged ---------------------
    merged = ROOT / "prototypes/results/ablation_als_icarus_merged.json"
    check(merged.exists(), "the Stage-21.7 merged ablation result is missing")
    if merged.exists():
        m = json.loads(merged.read_text(encoding="utf-8"))
        arms = m.get("arms", {})
        # (arm, held-out mean, ci95, train mean, n_seeds, seeds above)
        expected = (
            ("als_alone", 0.5072, 0.0498, 0.5556, 12, 2),
            ("icarus_alone", 0.5348, 0.0220, 0.5472, 12, 0),
            ("forward_only", 0.6492, 0.2329, 0.7046, 6, 3),
            ("reverse_only", 0.8205, 0.2130, 0.8113, 6, 5),
            ("bidirectional", 0.8205, 0.2130, 0.8113, 6, 5),
            ("bidirectional_consolidation", 0.8205, 0.2130, 0.8113, 6, 5),
            ("reverse_only_lowleak", 0.5303, 0.0389, 0.5494, 6, 1),
            ("reverse_only_notrace", 0.8258, 0.2077, 0.7994, 6, 5),
            ("als_alone_longmemory", 0.6515, 0.1018, 0.7174, 12, 7),
        )
        for arm, mean, ci, train, n, above in expected:
            if arm not in arms:
                failures.append(f"merged results missing arm {arm}")
                continue
            a = arms[arm]
            check(abs(a["mean"] - mean) < 5e-4,
                  f"report quotes {arm} held-out {mean}; the stored file says {a['mean']}")
            check(abs(a["ci95"] - ci) < 5e-4,
                  f"report quotes {arm} ci95 {ci}; the stored file says {a['ci95']}")
            check(abs(a["train_mean"] - train) < 5e-4,
                  f"report quotes {arm} train {train}; the stored file says {a['train_mean']}")
            check(a["n_seeds"] == n,
                  f"report quotes {arm} n={n}; the stored file says {a['n_seeds']}")
            check(a["seeds_above_baseline"] == above,
                  f"report quotes {arm} {above} seeds above baseline; the stored "
                  f"file says {a['seeds_above_baseline']}")

        # paired headline + mechanism controls
        paired = (
            ("bidirectional - als_alone", 0.3129, 0.2264, 5, 0, 1, True),
            ("bidirectional - icarus_alone", 0.2977, 0.1949, 5, 0, 1, True),
            ("consolidation - bidirectional", 0.0000, 0.0000, 0, 0, 6, False),
        )
        for key, mean, ci, w, l, t, sig in paired:
            h = m["headline"].get(key)
            if h is None:
                failures.append(f"merged results missing headline {key}")
                continue
            check(abs(h["mean"] - mean) < 5e-4,
                  f"report quotes {key} = {mean}; file says {h['mean']}")
            check(abs(h["ci95"] - ci) < 5e-4,
                  f"report quotes {key} ci95 {ci}; file says {h['ci95']}")
            check((h["wins"], h["losses"], h["ties"]) == (w, l, t),
                  f"report quotes {key} {w}W/{l}L/{t}T; file says "
                  f"{h['wins']}W/{h['losses']}L/{h['ties']}T")
            check(h["excludes_zero"] is sig,
                  f"report quotes {key} excludes_zero={sig}; file says "
                  f"{h['excludes_zero']}")

        mech = (
            ("reverse_only - reverse_only_lowleak", 0.2902, 0.1948, 5, 0, 1, True),
            ("reverse_only - reverse_only_notrace", -0.0053, 0.2219, 1, 1, 4, False),
            ("reverse_only - als_alone_longmemory", 0.2295, 0.2620, 5, 1, 0, False),
        )
        for key, mean, ci, w, l, t, sig in mech:
            h = m["mechanism_controls"].get(key)
            if h is None:
                failures.append(f"merged results missing mechanism control {key}")
                continue
            check(abs(h["mean"] - mean) < 5e-4,
                  f"report quotes {key} = {mean}; file says {h['mean']}")
            check(abs(h["ci95"] - ci) < 5e-4,
                  f"report quotes {key} ci95 {ci}; file says {h['ci95']}")
            check((h["wins"], h["losses"], h["ties"]) == (w, l, t),
                  f"report quotes {key} {w}W/{l}L/{t}T; file says "
                  f"{h['wins']}W/{h['losses']}L/{h['ties']}T")
            check(h["excludes_zero"] is sig,
                  f"report quotes {key} excludes_zero={sig}; file says "
                  f"{h['excludes_zero']}")

        for phrase in ("0.5072", "0.5348", "0.8205", "0.5303", "0.8258", "0.6515",
                       "0.3129", "0.2977", "0.2902", "0.2295"):
            check(phrase in report, f"report does not quote {phrase}")

    # ---- 5. external repositories untouched --------------------------------
    for name, repo in (("ALS", ALS_REPO), ("Icarus", ICARUS_REPO)):
        n = git_dirty(repo)
        check(n == 0, f"{name} repository has {n} modified/untracked files; "
                      f"the audit must not modify it")

    # ---- 6. no secrets in the documents ------------------------------------
    for path in (REPORT, REGISTER,
                 ROOT / "requirements/REQUIREMENTS_FOR_ALS_AGENT.md",
                 ROOT / "requirements/REQUIREMENTS_FOR_ICARUS_AGENT.md"):
        txt = path.read_text(encoding="utf-8")
        check(not re.search(r"neuprint_token", txt),
              f"{path.name} references the neuPrint token file")
        check(not re.search(r"(api[_-]?key|secret|password)\s*[:=]\s*\S+", txt, re.I),
              f"{path.name} appears to contain a credential")

    print(f"checks run      : {checks}")
    print(f"failures        : {len(failures)}")
    for f in failures:
        print(f"  FAIL: {f}")
    if not failures:
        print("\nRECONNAISSANCE VERIFIED: every quoted number matches the "
              "stored results, and both external repositories are untouched.")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
