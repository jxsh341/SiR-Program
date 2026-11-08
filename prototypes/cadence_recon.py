"""Cadence reconnaissance probe.

Records, mechanically and reproducibly, what the upstream library is and
whether it runs in THIS environment:

  * the pinned version and the commit the clone is at;
  * the public API surface and the signatures that the paper's quickstart
    no longer matches;
  * a minimal live smoke run (a brain settling and acting);
  * an inventory of the upstream benchmark suites, which are the declared
    protocols the review's "independent benchmark preparation" should use.

It writes prototypes/results/cadence_recon.json. Every fact in
requirements/REQUIREMENTS_FOR_CADENCE_AGENT.md that is a repository fact
comes from here, not from prose.

Run:
    PYTHONPATH="<sir>/third_party/cadence/src" python prototypes/cadence_recon.py
"""

from __future__ import annotations

import inspect
import json
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
RESULTS = ROOT / "prototypes/results"
CADENCE = ROOT / "third_party/cadence"


def _git_exe() -> str:
    """git is on the MSYS PATH but not necessarily the Windows PATH that a
    Python subprocess sees, so locate it explicitly."""
    for cand in (r"C:\Program Files\Git\cmd\git.exe",
                 r"C:\Program Files\Git\bin\git.exe"):
        if Path(cand).exists():
            return cand
    found = shutil.which("git")
    return found or "git"


def git(*args: str) -> str:
    try:
        r = subprocess.run([_git_exe(), "-C", str(CADENCE), *args],
                           capture_output=True, text=True, timeout=60)
        return (r.stdout or r.stderr).strip()
    except Exception as exc:                                    # pragma: no cover
        return f"<unavailable: {exc}>"


def main() -> None:
    sys.path.insert(0, str(CADENCE / "src"))
    import numpy as np
    import cadence
    from cadence import Brain

    out: Dict[str, Any] = {
        "repo": {
            "path": str(CADENCE),
            "commit": git("rev-parse", "HEAD"),
            "commit_subject": git("log", "-1", "--pretty=%s"),
            "version": getattr(cadence, "__version__", None),
            "pyproject_version": None,
            "license": None,
            "requires_python": None,
            "dependencies": None,
        },
        "paper_version": "0.91.0 (29 October 2026) - THE REPO IS NEWER",
        "public_api": sorted(n for n in dir(cadence) if not n.startswith("_")),
    }
    pp = (CADENCE / "pyproject.toml").read_text(encoding="utf-8")
    for key, field in (("version", "pyproject_version"), ("license", "license"),
                       ("requires-python", "requires_python"),
                       ("dependencies", "dependencies")):
        for line in pp.splitlines():
            stripped = line.strip()
            if not stripped.startswith(key):
                continue
            # `license = ...` but not `license-files = ...`
            if key == "license" and not stripped.startswith("license "):
                continue
            out["repo"][field] = stripped.split("=", 1)[1].strip().strip('"')
            break

    # the signatures, captured rather than remembered
    out["signatures"] = {
        "Brain.compose": str(inspect.signature(Brain.compose)),
        "Brain.live": str(inspect.signature(Brain.live)),
    }
    if hasattr(Brain, "step"):
        out["signatures"]["Brain.step"] = str(inspect.signature(Brain.step))

    # a minimal live run
    smoke: Dict[str, Any] = {}
    try:
        brain = Brain.compose(2, 2, modules=(8,), observers=(), backend="cpu", seed=7)
        rng = np.random.default_rng(0)
        acts = []
        for _ in range(5):
            cue = int(rng.integers(0, 2))
            acts.append(int(brain.step(np.eye(2)[[cue]], teacher=np.array([1 - cue]))[0]))
        smoke = {"ok": True, "actions": acts,
                 "last_settlement_keys": sorted(brain.last_settlement.keys())}
    except Exception as exc:
        smoke = {"ok": False, "error": f"{type(exc).__name__}: {exc}"}
    out["smoke"] = smoke

    # the paper's quickstart, run verbatim, to record the API drift
    drift: Dict[str, Any] = {}
    try:
        b = Brain.compose(inputs=7, actions=4, modules=(48, 24), arousal=True,
                          memory_choice=True, recall=True, recall_heads=2,
                          learned_code=16)
        drift["paper_compose_call"] = {"ok": True,
                                       "note": "the paper's compose kwargs are ACCEPTED"}
        try:
            b.live(np.zeros(7))
            drift["paper_live_call"] = {"ok": True}
        except Exception as exc:
            drift["paper_live_call"] = {"ok": False,
                                        "error": f"{type(exc).__name__}: {exc}"}
        drift["paper_quickstart"] = {"ok": drift["paper_live_call"]["ok"],
                                     "error": drift["paper_live_call"].get("error")}
    except Exception as exc:
        drift["paper_compose_call"] = {"ok": False,
                                       "error": f"{type(exc).__name__}: {exc}"}
        drift["paper_quickstart"] = {"ok": False, "error": f"{type(exc).__name__}: {exc}"}
    try:
        b = Brain.compose(2, 2, modules=(8,), observers=(), backend="cpu", seed=7)
        b.live(np.zeros(2))
        drift["live_with_unbatched_observation"] = {"ok": True}
    except Exception as exc:
        drift["live_with_unbatched_observation"] = {
            "ok": False, "error": f"{type(exc).__name__}: {exc}"}
    out["api_drift"] = drift

    # the upstream benchmark suites - the declared protocols
    bdir = CADENCE / "benchmarks"
    suites: List[Dict[str, Any]] = []
    if bdir.exists():
        for d in sorted(p for p in bdir.iterdir() if p.is_dir()):
            files = [f.name for f in d.glob("*.py")]
            suites.append({"name": d.name, "n_python_files": len(files),
                           "has_publication": (d / "PUBLICATION.md").exists()})
    out["benchmark_suites"] = suites
    out["n_benchmark_suites"] = len(suites)
    out["n_python_files_in_repo"] = len(
        [p for p in CADENCE.rglob("*.py") if ".git" not in p.parts])

    RESULTS.mkdir(parents=True, exist_ok=True)
    (RESULTS / "cadence_recon.json").write_text(json.dumps(out, indent=1),
                                                encoding="utf-8")
    print(json.dumps({
        "version": out["repo"]["version"],
        "commit": out["repo"]["commit"][:12],
        "license": out["repo"]["license"],
        "smoke_ok": smoke.get("ok"),
        "paper_quickstart_ok": drift["paper_quickstart"]["ok"],
        "paper_quickstart_error": drift["paper_quickstart"].get("error"),
        "n_benchmark_suites": out["n_benchmark_suites"],
        "n_python_files": out["n_python_files_in_repo"],
    }, indent=1))


if __name__ == "__main__":
    main()
