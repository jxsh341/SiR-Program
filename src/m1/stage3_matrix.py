"""M1 Stage 3 Gate 2 runner — PREPARED, NOT AUTHORIZED, NOT EXECUTED.

This module is the Gate 2 deliverable drafted against the FROZEN protocol
(`results/m1_stage3/FROZEN_PROTOCOL_MANIFEST.json`, protocol M1-STAGE3-GATE1
v1.0.0). It is deliberately NOT one of the freeze-pinned files; its own sha256
is pinned in the Gate 2 authorization record at authorization time.

Safety order, enforced in main():
  1. preflight(): recompute sha256 of every freeze-pinned file and compare with
     FROZEN_PROTOCOL_MANIFEST.json; verify --expect-prereg-sha256 and the seed
     manifest hash; verify the frozen authorization flag is still false.
     ANY failure -> exit 2, nothing acquired, no substrate module imported.
  2. --preflight-only: report and stop (no authorization needed, no execution).
  3. Execution requires --authorization <record.json> containing
     authorized: true plus the exact runner/prereg/seed-manifest sha256 values;
     all are verified against the frozen manifest and this file's own hash.
     ANY mismatch -> exit 3, nothing acquired.
  4. Only then are torch/fly/src.m1.real_* imported (lazily) and the matrix run.

Runtime safety inside execution:
  - fresh adapter instance per experimental unit (frozen independence rule);
  - _GuardedIcarus exposes ONLY the frozen allowed entry points
    (acquire_location / retrieve_location / probe / location_of / snapshot /
    restore); the full-drive `acquire` / `present_cue` / `erase` raise
    SafetyViolation;
  - guard events have absolute precedence in scoring;
  - results are written only under the --out directory.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

REPO = Path(__file__).resolve().parents[2]
DEFAULT_OUTDIR = REPO / "results" / "m1_stage3"
DEFAULT_MANIFEST = DEFAULT_OUTDIR / "FROZEN_PROTOCOL_MANIFEST.json"
DEFAULT_PREREG = DEFAULT_OUTDIR / "preregistration.json"
DEFAULT_SEEDS = DEFAULT_OUTDIR / "seed_manifest.json"

EXPECTED_ALLOWED_ENTRY_POINTS = [
    "RealIcarusAssociativeMemory.acquire_location",
    "RealIcarusAssociativeMemory.retrieve_location",
    "RealIcarusAssociativeMemory.probe",
]
ALLOWED_ICARUS_METHODS = {"acquire_location", "retrieve_location", "probe", "location_of", "snapshot", "restore"}
FORBIDDEN_ICARUS_METHODS = {"acquire", "present_cue", "erase"}


class SafetyViolation(RuntimeError):
    """Raised when execution attempts anything outside the frozen protocol."""


def sha256_file(p: Path) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def load_json(p: Path) -> Any:
    return json.loads(Path(p).read_text(encoding="utf-8"))


# --------------------------------------------------------------------------
# Preflight — pure file/hash verification. No project or substrate imports.
# --------------------------------------------------------------------------
def preflight(prereg_path: Path, expect_prereg_sha: Optional[str], seeds_path: Path,
              manifest_path: Path, root: Path = REPO) -> Dict[str, Any]:
    checks: List[Dict[str, Any]] = []

    def ck(name: str, ok: bool, detail: str = "") -> None:
        checks.append({"check": name, "ok": bool(ok), "detail": detail})

    manifest = load_json(manifest_path)
    prereg = load_json(prereg_path)
    seeds = load_json(seeds_path)

    ck("manifest_is_frozen_record", manifest.get("record") == "FROZEN_PROTOCOL_MANIFEST")
    ck("protocol_id_matches", manifest.get("protocol_id") == prereg.get("protocol_id"))
    for f, expected in manifest.get("pinned_file_sha256", {}).items():
        actual = sha256_file(root / f)
        ck(f"pinned:{f}", actual == expected, f"expected={expected[:12]} actual={actual[:12]}")
    prereg_sha = sha256_file(prereg_path)
    seeds_sha = sha256_file(seeds_path)
    if expect_prereg_sha:
        ck("expect_prereg_sha_matches", prereg_sha == expect_prereg_sha)
    ck("prereg_sha_matches_manifest",
       prereg_sha == manifest["pinned_file_sha256"].get("results/m1_stage3/preregistration.json"))
    ck("seeds_sha_matches_manifest",
       seeds_sha == manifest["pinned_file_sha256"].get("results/m1_stage3/seed_manifest.json"))

    lm = prereg.get("location_mapping", {})
    acq = lm.get("acquisition", {})
    ck("frozen_threshold_41.5", lm.get("retrieval_threshold_hz") == 41.5 and lm.get("readout_body_id") == 10331)
    ck("mapping_pinned_8a757c7", lm.get("mapping_version") == "8a757c7")
    ck("allowed_entry_points_frozen", acq.get("allowed_entry_points") == EXPECTED_ALLOWED_ENTRY_POINTS)
    ck("full_drive_forbidden", "FORBIDDEN" in str(acq.get("full_drive_acquisition", "")))
    ck("guard_precedence_first", prereg.get("failure_taxonomy", [{}])[0].get("code") == "GUARD_FIRED")
    ck("frozen_authorization_false",
       manifest.get("authorization", {}).get("execution_authorized") is False
       and prereg.get("authorization", {}).get("execution_authorized") is False)
    ck("fresh_instance_rule_present",
       any("FRESH INSTANCE PER EXPERIMENTAL UNIT" in r for r in seeds.get("independence_rules", [])))
    return {"ok": all(c["ok"] for c in checks), "checks": checks,
            "prereg_sha256": prereg_sha, "seeds_sha256": seeds_sha,
            "prereg": prereg, "manifest": manifest, "seeds": seeds}


def verify_authorization(auth_path: Path, runner_sha: str, prereg_sha: str, seeds_sha: str,
                         manifest: Dict[str, Any]) -> Dict[str, Any]:
    rec = load_json(auth_path)
    checks = [
        ("authorized_true", rec.get("authorized") is True),
        ("protocol_id", rec.get("protocol_id") == manifest.get("protocol_id")),
        ("runner_sha256", rec.get("runner_sha256") == runner_sha),
        ("prereg_sha256", rec.get("prereg_sha256") == prereg_sha),
        ("seed_manifest_sha256", rec.get("seed_manifest_sha256") == seeds_sha),
    ]
    return {"ok": all(ok for _, ok in checks),
            "checks": [{"check": n, "ok": bool(ok)} for n, ok in checks]}


# --------------------------------------------------------------------------
# Plan construction (pure data; from the frozen prereg + seed manifest)
# --------------------------------------------------------------------------
def build_plan(prereg: Dict[str, Any], seeds: Dict[str, Any]) -> Dict[str, Any]:
    alloc = seeds["stage3_allocations"]
    env_seeds: List[int] = alloc["env_seeds"]
    als_seeds: List[int] = alloc["als_torch_seeds"]
    acq = alloc["icarus_acquisition_reps"]
    return {
        "acquisition": {
            "n_reps": len(acq),
            "location_id": prereg["location_mapping"]["acquisition"]["cue"]["location_id"],
            "n_trials": prereg["location_mapping"]["acquisition"]["n_trials"],
            "reps": [{"rep": r["rep"], "trial_seeds": r["trial_seeds"]} for r in acq],
            "retention_blank_reps": alloc["icarus_retention_blank_reps"],
        },
        "task": {
            "env_seeds": env_seeds,
            "als_seeds": als_seeds,
            "conditions": ["full", "memory_disabled", "learning_disabled", "planning_disabled",
                           "random_policy", "als_only", "icarus_only", "stateless"],
            "t2_variants": ["plain", "shuffled_cue"],
            "resume": {"interrupt_after": 6},
            "perturbation": True,
            "impossible": True,
        },
        "retrieval_probe_seeds": alloc["icarus_retrieval_probe_seeds"],
        "wrongcue_innate_probe_seeds": alloc["icarus_wrongcue_innate_probe_seeds"],
    }


# --------------------------------------------------------------------------
# Runtime guards (used only inside execute, after authorization)
# --------------------------------------------------------------------------
class _GuardedIcarus:
    """Exposes only the frozen allowed entry points of the Icarus adapter."""

    def __init__(self, adapter: Any):
        self._adapter = adapter

    def __getattr__(self, name: str) -> Any:
        if name in FORBIDDEN_ICARUS_METHODS:
            raise SafetyViolation(
                f"entry point '{name}' is forbidden by the frozen protocol "
                f"(full-drive path); allowed: {sorted(ALLOWED_ICARUS_METHODS)}")
        if name not in ALLOWED_ICARUS_METHODS:
            raise SafetyViolation(f"entry point '{name}' is not in the frozen allowlist")
        return getattr(self._adapter, name)


def clopper_pearson(k: int, n: int, alpha: float = 0.05):
    def cdf(k_: int, n_: int, p: float) -> float:
        return sum(math.comb(n_, i) * p ** i * (1 - p) ** (n_ - i) for i in range(k_ + 1))
    if not (0 <= k <= n and n > 0):
        raise ValueError("require 0 <= k <= n, n > 0")
    if k == 0:
        lower = 0.0
    else:
        lo, hi = 0.0, 1.0
        for _ in range(200):
            mid = (lo + hi) / 2
            if cdf(k - 1, n, mid) > 1 - alpha / 2:
                lo = mid
            else:
                hi = mid
        lower = (lo + hi) / 2
    if k == n:
        upper = 1.0
    else:
        lo, hi = 0.0, 1.0
        for _ in range(200):
            mid = (lo + hi) / 2
            if cdf(k, n, mid) > alpha / 2:
                lo = mid
            else:
                hi = mid
        upper = (lo + hi) / 2
    return lower, upper


def execute(plan: Dict[str, Any], prereg: Dict[str, Any], outdir: Path) -> int:
    """Run the frozen matrix. Reachable ONLY after preflight + authorization.
    Heavy imports happen here, never at module import time."""
    from .coordinator import Coordinator, LoopConfig  # noqa: E402
    from .environment import GridFetchEnv  # noqa: E402
    from .evaluation import score_episode  # noqa: E402
    from .real_als import RealALSWorkingMemory  # noqa: E402  (imports torch)
    from .real_icarus import RealIcarusAssociativeMemory  # noqa: E402  (imports fly lazily)
    from . import location_mapping as lm  # noqa: E402

    outdir.mkdir(parents=True, exist_ok=True)
    results: Dict[str, Any] = {"protocol_id": prereg["protocol_id"], "conditions": {}}

    # --- substrate acquisition conditions: fresh adapter per rep (frozen rule)
    acq = plan["acquisition"]
    acq_out = []
    for rep in acq["reps"]:
        adapter = RealIcarusAssociativeMemory()  # FRESH instance per rep
        guarded = _GuardedIcarus(adapter)
        base = rep["trial_seeds"][0]
        pre = guarded.retrieve_location(acq["location_id"], seed=plan["retrieval_probe_seeds"][rep["rep"]])
        acquired = guarded.acquire_location(acq["location_id"], n_trials=acq["n_trials"], seed_base=base)
        post = guarded.retrieve_location(acq["location_id"], seed=plan["retrieval_probe_seeds"][rep["rep"] + 1])
        wrong = guarded.retrieve_location("L_B", seed=plan["wrongcue_innate_probe_seeds"][rep["rep"]])
        guard_fired = bool(acquired.get("guard_fired")) or not acquired.get("ok", True)
        rec = {"rep": rep["rep"], "pre_readout_hz": pre.get("readout_hz"),
               "post_readout_hz": post.get("readout_hz"), "wrong_cue_readout_hz": wrong.get("readout_hz"),
               "threshold_hz": 41.5, "association_id": acquired.get("id"),
               "guard_fired": guard_fired, "footprint_sha256": acquired.get("footprint_sha256"),
               "verdict": "FAIL" if guard_fired else ("PASS" if (post.get("retrieved") and pre.get("readout_hz", 0) == 0.0) else "FAIL")}
        acq_out.append(rec)
    results["conditions"]["acquisition_D"] = acq_out
    n_ok = sum(1 for r in acq_out if r["verdict"] == "PASS")
    lo, hi = clopper_pearson(n_ok, len(acq_out))
    results["conditions"]["acquisition_D_summary"] = {"pass": n_ok, "n": len(acq_out), "cp95": [lo, hi]}

    # --- task conditions: fresh env + ALS + Icarus per env seed (frozen rule)
    from .experiment import RandomPolicyCoordinator  # noqa: E402
    for condition in plan["task"]["conditions"]:
        per_seed = []
        for i, env_seed in enumerate(plan["task"]["env_seeds"]):
            env = GridFetchEnv(seed=env_seed)
            wm = RealALSWorkingMemory(seed=plan["task"]["als_seeds"][i]) if condition not in ("stateless",) else None
            am = _GuardedIcarus(RealIcarusAssociativeMemory()) if condition not in ("stateless", "memory_disabled") else None
            config = LoopConfig(
                als_enabled=condition not in ("stateless", "icarus_only"),
                icarus_enabled=condition not in ("stateless", "als_only"),
                memory_enabled=condition != "memory_disabled",
                learning_enabled=condition != "learning_disabled",
                planning_enabled=condition != "planning_disabled",
            )
            cls = RandomPolicyCoordinator if condition == "random_policy" else Coordinator
            coord = cls(env=env, working_memory=wm, associative_memory=am, config=config,
                        episode_id=f"stage3-{condition}-seed{env_seed}")
            coord.run()
            score = score_episode(coord.env, coord.journal)
            score["replans"] = coord.state.replans
            score["als_inspection"] = coord.state.als_inspection.get("snapshot", {}) if coord.state.als_inspection else None
            score["icarus_retrieval"] = coord.state.icarus_retrieval
            per_seed.append(score)
        results["conditions"][condition] = per_seed

    (outdir / "stage3_results.json").write_text(json.dumps(results, indent=2, sort_keys=True, default=str) + "\n")
    print(f"stage3 results written: {outdir}/stage3_results.json")
    return 0


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------
def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="M1 Stage 3 Gate 2 runner (frozen protocol; execution requires authorization)")
    ap.add_argument("--prereg", default=str(DEFAULT_PREREG))
    ap.add_argument("--expect-prereg-sha256", default=None)
    ap.add_argument("--seeds", default=str(DEFAULT_SEEDS))
    ap.add_argument("--out", default=str(DEFAULT_OUTDIR / "execution"))
    ap.add_argument("--manifest", default=str(DEFAULT_MANIFEST))
    ap.add_argument("--authorization", default=None,
                    help="Gate 2 authorization record (separate auditable action); required for execution")
    ap.add_argument("--preflight-only", action="store_true",
                    help="verify hashes and report; never loads substrates, never executes")
    args = ap.parse_args(argv)

    pre = preflight(Path(args.prereg), args.expect_prereg_sha256, Path(args.seeds), Path(args.manifest))
    for c in pre["checks"]:
        print(("PASS " if c["ok"] else "FAIL ") + c["check"] + (f" [{c['detail']}]" if c["detail"] and not c["ok"] else ""))
    if not pre["ok"]:
        print("PREFLIGHT_FAILED — terminating before any substrate load or acquisition")
        return 2

    runner_sha = sha256_file(Path(__file__))
    if args.preflight_only:
        auth_note = "authorization record not required for preflight-only"
        if args.authorization:
            a = verify_authorization(Path(args.authorization), runner_sha, pre["prereg_sha256"],
                                     pre["seeds_sha256"], pre["manifest"])
            auth_note = f"authorization record verified ok={a['ok']}"
        print(f"PREFLIGHT_OK prereg_sha256={pre['prereg_sha256']} runner_sha256={runner_sha} ({auth_note}); no execution performed")
        return 0

    if not args.authorization:
        print("NOT_AUTHORIZED — no Gate 2 authorization record supplied; terminating before any substrate load or acquisition")
        return 3
    auth = verify_authorization(Path(args.authorization), runner_sha, pre["prereg_sha256"],
                                pre["seeds_sha256"], pre["manifest"])
    for c in auth["checks"]:
        print(("PASS " if c["ok"] else "FAIL ") + "auth:" + c["check"])
    if not auth["ok"]:
        print("AUTHORIZATION_VERIFICATION_FAILED — terminating before any acquisition")
        return 3

    plan = build_plan(pre["prereg"], pre["seeds"])
    print(f"AUTHORIZED — executing frozen protocol {pre['prereg']['protocol_id']} v{pre['prereg']['protocol_version']}")
    return execute(plan, pre["prereg"], Path(args.out))


if __name__ == "__main__":
    raise SystemExit(main())
