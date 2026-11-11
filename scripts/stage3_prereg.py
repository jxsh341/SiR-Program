#!/usr/bin/env python3
"""M1 Stage 3 Gate 1 — deterministic preregistration generator / validator.

GATE 1 ONLY. This module can GENERATE and VALIDATE the frozen protocol
package under results/m1_stage3/. It contains NO experiment-execution path:
it imports no project module (no src.m1.*, no fly, no torch), and the
`ast-check` subcommand statically proves that by parsing its own AST.

Subcommands:
  generate  --outdir results/m1_stage3   write preregistration.json + seed_manifest.json
  validate  --outdir results/m1_stage3   run all non-experimental checks, write validation_report.json
  ast-check                              statically verify this file cannot execute experiments

`execution_authorized` is hard-coded False in the generated protocol.
"""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
import math
import os
import platform
import re
import subprocess
import sys
from importlib import metadata as _md
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent

PROTOCOL_ID = "M1-STAGE3-GATE1"
PROTOCOL_VERSION = "1.0.0"
PROTOCOL_DATE = "2026-11-11"
BASELINE_COMMIT = "1c526b8"  # Stage 2 verdict B; must be an ancestor of HEAD
EXECUTION_AUTHORIZED = False  # hard-coded; Gate 2 requires a separate explicit action

# --------------------------------------------------------------------------
# Frozen scientific parameters (pinned to fly-cognition@8a757c7; OD-10 regime)
# --------------------------------------------------------------------------
ICARUS_COMMIT = "8a757c7"
ICARUS_PRISTINE_HASH = "384406e9278ae0c0"  # from results/ica_m1/launcher_manifest.json
ICARUS_API_VERSION = "1.1.0"
MAPPING = {
    "mapping_id": "ICA-M1-1",
    "mapping_version": ICARUS_COMMIT,
    "readout_body_id": 10331,          # MN9_L
    "retrieval_threshold_hz": 41.5,    # frozen; inclusive
    "acquisition": {
        "path": "per-cue location acquisition (characterized GNG521-class regime; OD-10(a))",
        "full_drive_acquisition": "FORBIDDEN — triggers the stability guard (Stage 1: 163356 > 150000)",
        "allowed_entry_points": [
            "RealIcarusAssociativeMemory.acquire_location",
            "RealIcarusAssociativeMemory.retrieve_location",
            "RealIcarusAssociativeMemory.probe",
        ],
        "forbidden_entry_points": ["RealIcarusAssociativeMemory.acquire (full-drive path)"],
        "cue": {"location_id": "L_A", "grn": "GNG521", "cue_body_ids": [15957, 16327]},
        "drive": {"name": "sugar", "body_ids_source": "sugar_R (17 bodies)", "rate_hz": 200.0},
        "n_trials": 20,
        "duration_ms": 1000.0,
        "guard": {"name": "stability guard", "max_spikes_per_trial": 150000,
                  "precedence": "ABSOLUTE — a guard event fails the condition regardless of any other metric"},
    },
}

# --------------------------------------------------------------------------
# Seed allocation. Historical spaces are recorded from the actual manifests;
# Stage 3 ranges are disjoint from all of them (checked programmatically).
# --------------------------------------------------------------------------
HISTORICAL_SEEDS = {
    "env_reference_matrix_seeds": list(range(0, 5)),               # experiment.py SEEDS
    "icarus_prior_spaces": {"range": [3_000_000, 3_220_000],         # per ICA-M1-1 draw_seeds docstring
                            "note": "pre-ICA-M1-1 Icarus experiment spaces"},
    "hybrid_stage1_probe_acquisition": {"range": [3_300_000, 3_300_019], "n_trials": 20},  # real_probe.py
    "hybrid_stage1_probe_blanks": {"range": [3_400_000, 3_400_004]},
    "ica_m1_1_draw": {"nominal_range": [3_400_000, 3_420_000], "n_drawn": 58,
                      "actual_min": 3_400_127, "actual_max": 3_419_824,
                      "verified_no_collision_with_stage1": True},     # checked vs launcher_manifest.json
    "stage2_real_test_acquisition": {"range": [3_500_000, 3_500_019], "n_trials": 20},
    "stage2_real_test_blanks": {"range": [3_600_000, 3_600_004]},
    "stage2_real_test_retrieval_probes": list(range(1, 5)),          # small ints, Icarus InputEvent stream only
    "als_port_torch_seed": [42],                                     # real_als.py default + tests
}
STAGE3_SEEDS = {
    "env_seeds": {"range": [100, 104], "purpose": "5 loop-level task seeds (reference matrix used 0-4)"},
    "als_torch_seeds": {"range": [500_000, 500_004], "purpose": "one independent ALS session RNG seed per task seed"},
    "icarus_acquisition": {"base": 4_000_000, "rep_stride": 100, "n_reps": 8, "trials_per_rep": 20,
                           "purpose": "8 independent substrate acquisitions per acquisition condition (denominator for A/D substrate claims); trial seeds = base + rep*stride + t"},
    "icarus_retention_blanks": {"base": 4_100_000, "rep_stride": 10, "n_reps": 8, "blanks_per_rep": 5},
    "icarus_retrieval_probes": {"range": [4_200_000, 4_200_099],
                                "purpose": "repeated retrieval probes — NOT independent acquisition units; excluded from acquisition denominators"},
    "icarus_wrongcue_innate_probes": {"range": [4_300_000, 4_300_099]},
}

# --------------------------------------------------------------------------
# The frozen matrix (criteria A-E + end-to-end + controls)
# --------------------------------------------------------------------------
CRITERIA = {
    "A": {"name": "integrated memory",
          "hypothesis": "Information acquired in session T1 persists across the session boundary and is retrievable in T2 through the Icarus association (cue->location) and the ALS working state, without re-presenting T1 inputs.",
          "operational_definition": "T2 presents only the cue for the resource location; success = correct location use without T1 re-presentation; retrieval judged by Icarus's frozen 41.5 Hz threshold AND association-registered AND above innate baseline.",
          "unit": "one task execution (env seed); substrate claim uses 8 independent acquisitions",
          "repetitions": {"task_seeds": 5, "independent_acquisitions": 8},
          "primary_endpoint": "T2 correct-location fraction per seed; acquisition success fraction over 8 reps",
          "controls": ["memory_disabled", "shuffled_cue", "learning_disabled", "representation_reconstructed_from_observation_only"],
          "acceptance": ">=4/5 task seeds correct AND memory-disabled <=1/5 AND shuffled-cue <=1/5 (SIR_M1_ACCEPTANCE_CRITERIA.md A)",
          "claim_boundary": "persistent associative memory only within the characterized regime; not episodic memory, not general knowledge."},
    "B": {"name": "multi-step reasoning",
          "hypothesis": "The system completes the dependency chain key->door->resource->deliver, where each step depends on the previous, and alters later actions when an intermediate result is perturbed.",
          "operational_definition": "Dependency-chain completion env-verified; perturbed-intermediate probe must change the later action (coordinator reasoning is explicit/deterministic per OD-4(a); no neural reasoning is claimed).",
          "unit": "one task execution (env seed)",
          "repetitions": {"task_seeds": 5},
          "primary_endpoint": "dependency-chain completion rate; perturbed-probe action-change rate",
          "controls": ["planning_disabled_greedy", "random_policy", "intermediate_information_corrupted"],
          "acceptance": "5/5 chains complete AND 5/5 perturbed probes change later action",
          "claim_boundary": "attribution: coordinator (OD-4(a)); NOT ALS, NOT Icarus."},
    "C": {"name": "goal-directed planning",
          "hypothesis": "The system constructs an ordered plan with preconditions toward the explicit objective, detects an obstacle that invalidates it, and executes a valid revised plan to completion.",
          "operational_definition": "Env-verified objective success despite the injected obstacle; >=1 and <=3 replans; no repeated failed action.",
          "unit": "one task execution (env seed)",
          "repetitions": {"task_seeds": 5},
          "primary_endpoint": "end-to-end success despite obstacle; replan count",
          "controls": ["planning_disabled_greedy", "random_policy", "perturbation_without_replanning"],
          "acceptance": "5/5 succeed despite obstacle; planning-disabled fails >=4/5",
          "claim_boundary": "coordinator-owned planning; obstacle discovered by collision, never by reading ground truth."},
    "D": {"name": "adaptive learning",
          "hypothesis": "Acquisition through the characterized per-cue Icarus path changes subsequent retrieval behaviour (before/after probe), and this change is absent when learning is disabled.",
          "operational_definition": "Behavioural readout change on the acquired cue (post - pre probe) per independent acquisition; weight-hash/footprint recorded as secondary.",
          "unit": "one independent substrate acquisition (8 reps) for the substrate claim; one task seed for the loop claim",
          "repetitions": {"independent_acquisitions": 8, "task_seeds": 5},
          "primary_endpoint": "acquisitions with readout >= 41.5 Hz post-acquisition and pre-acquisition baseline <= innate level, over 8 reps",
          "controls": ["learning_disabled", "wrong_cue", "innate_baseline", "retention_blanks", "no_port_stability"],
          "acceptance": ">=4/5 task seeds show verified behavioural change AND learning-disabled shows none in >=4/5; substrate replication reported over 8 acquisitions with Clopper-Pearson CI",
          "claim_boundary": "Icarus local plasticity in the GNG521-class regime only (OD-10(a)); ALS episode-feature port-stepping remains an explicit limitation; n=1 ICA-M1-1 result is exploratory, not replication."},
    "E": {"name": "continuity and self-regulation",
          "hypothesis": "State preserved across a kill/resume execution boundary restores goal, plan validity and progress without repeating completed actions; staged failure is detected and re-planned.",
          "operational_definition": "Resumed run in a NEW process reproduces the uninterrupted twin's env state_hash trajectory and final hash; 0 repeated completed actions; GOAL_UNREACHABLE stop-and-report on the impossible variant.",
          "unit": "one task execution (env seed), resumed vs uninterrupted twin pair",
          "repetitions": {"task_seeds": 5},
          "primary_endpoint": "resume-equivalence (trajectory + final hash); failure detection; repeated-action count",
          "controls": ["restart_from_scratch", "uninterrupted_twin", "impossible_task_stop_and_report"],
          "acceptance": "5/5 resume-equivalent; restart-from-scratch fails >=4/5; impossible 5/5 with reason codes",
          "claim_boundary": "coordinator/environment continuity only; NO mid-episode neural-simulation recovery is claimed (ALS episode boundary, Icarus trial/episode boundary — segmented stepping measured, not spike-equivalent)."},
}
END_TO_END = {
    "name": "E2E — unified loop",
    "task": "unfamiliar multi-stage resource acquisition + delivery (M1-GRIDFETCH variant with seeded layout): interpret objective -> build known map -> retrieve prior association -> identify dependencies -> plan -> execute -> hit obstacle -> detect -> replan -> complete -> resume boundary -> T2 retrieval",
    "success_definition": "machine-verified: env objective flag + final state_hash + journal chain + no repeated completed actions + T2 retrieval above frozen threshold with controls failing",
    "acceptance": "all five criteria in ONE integrated run on 5/5 seeds; full system beats ALS-only, Icarus-only and stateless on the composite in >=4/5 seeds",
}
STATISTICS = {
    "interval": "Clopper-Pearson exact binomial CI (implemented exactly via binomial CDF bisection; boundary-tested in validate)",
    "primary_proportions": "per-criterion success proportions with CP 95% CI; effect sizes reported as proportions, not only PASS/FAIL",
    "denominators": {
        "acquisition_claims": "8 independent substrate acquisitions (repeated retrieval probes are NEVER pooled as independent reps)",
        "task_claims": "5 env seeds per condition",
        "resume_claims": "5 twin pairs",
    },
    "multiple_comparisons": "criteria are separate pre-registered hypotheses; no pooling across criteria; each reported with its own CI; no post-hoc method selection",
    "guard_events": "any guard event => condition FAIL (absolute precedence), reported with spike counts; never overridden",
    "incomplete_reps": "excluded with documented reason; no replacement, no additional repetitions (Gate 1 forbids them)",
    "missing_data": "missing artefact = failed condition, not imputed",
}
FAILURE_TAXONOMY = [
    {"code": "GUARD_FIRED", "precedence": 1, "verdict": "FAIL", "note": "absolute; overrides any positive metric"},
    {"code": "INCOMPLETE_TASK", "precedence": 2, "verdict": "FAIL", "note": "no success verdict for incomplete runs"},
    {"code": "REPEATED_COMPLETED_ACTION", "precedence": 3, "verdict": "FAIL", "note": "resume must not repeat completed actions"},
    {"code": "SHUFFLED_CUE_ACCEPTED", "precedence": 4, "verdict": "FAIL", "note": "shuffled cue is never correct retrieval"},
    {"code": "CONTROL_NOT_DISCRIMINATING", "precedence": 5, "verdict": "INCONCLUSIVE", "note": "if a negative control passes, the mechanism is not established"},
    {"code": "READout_ALONE_CLAIMED", "precedence": 6, "verdict": "INVALID", "note": "elevated MN9_L without registered association is innate activity, not retrieval"},
]
EXECUTION_RESTRICTIONS = [
    "Gate 1 authorizes preparation only; the matrix is NOT executed.",
    "No Icarus acquisition runs, no ALS learning runs, no pilots, no exploratory substrate-state-altering runs.",
    "No full-drive acquisition path; per-cue characterized path only.",
    "No changes to frozen parameters (threshold 41.5 Hz, guard 150000, learning rule, GNG521 protocol, mapping 8a757c7).",
    "No replacement or additional repetitions.",
    "Protocol validation must not contain an acquisition path (enforced by ast-check).",
]

SOURCE_FILES = ["src/m1/coordinator.py", "src/m1/environment.py", "src/m1/state.py",
                "src/m1/journal.py", "src/m1/ports.py", "src/m1/reference.py",
                "src/m1/real_als.py", "src/m1/real_icarus.py", "src/m1/location_mapping.py",
                "src/m1/planner.py", "src/m1/persistence.py", "src/m1/evaluation.py",
                "src/m1/experiment.py", "src/m1/scenario.py", "src/m1/resume_worker.py"]

FORBIDDEN_MODULES = {"src", "fly", "torch", "numpy", "scipy", "src.m1", "src.m1.experiment",
                     "src.m1.real_probe", "src.m1.real_icarus", "src.m1.coordinator"}
FORBIDDEN_CALLS = {"run_experiment", "run_perturbation_probe", "run_impossible_condition",
                   "run_probe", "acquire", "acquire_location", "present_cue", "run_trial",
                   "als_step", "step_once", "simulate_lif", "main"}
GIT_READONLY = {"rev-parse", "log", "status", "merge-base", "diff", "cat-file", "show"}


# --------------------------------------------------------------------------
# Clopper-Pearson (exact, stdlib-only)
# --------------------------------------------------------------------------
def _binom_cdf(k: int, n: int, p: float) -> float:
    return sum(math.comb(n, i) * p ** i * (1 - p) ** (n - i) for i in range(k + 1))


def clopper_pearson(k: int, n: int, alpha: float = 0.05):
    if not (0 <= k <= n and n > 0):
        raise ValueError("require 0 <= k <= n, n > 0")
    if k == 0:
        lower = 0.0
    else:
        lo, hi = 0.0, 1.0
        for _ in range(200):
            mid = (lo + hi) / 2
            if _binom_cdf(k - 1, n, mid) > 1 - alpha / 2:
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
            if _binom_cdf(k, n, mid) > alpha / 2:
                lo = mid
            else:
                hi = mid
        upper = (lo + hi) / 2
    return lower, upper


# --------------------------------------------------------------------------
# Scoring rules (used ONLY by validator boundary tests — never by execution)
# --------------------------------------------------------------------------
def score_trial(outcome: dict) -> dict:
    for f in FAILURE_TAXONOMY:
        key = f["code"].lower()
        if outcome.get(key):
            return {"verdict": f["verdict"], "reason": f["note"], "code": f["code"]}
    if not outcome.get("completed"):
        return {"verdict": "FAIL", "reason": "incomplete task receives no success verdict", "code": "INCOMPLETE_TASK"}
    if outcome.get("retrieval_claimed") and not (outcome.get("association_registered") and outcome.get("readout_hz", 0) >= MAPPING["retrieval_threshold_hz"]):
        return {"verdict": "INVALID", "reason": "readout alone is not retrieval", "code": "READOUT_ALONE_CLAIMED"}
    return {"verdict": "PASS", "reason": "all gates clear", "code": "OK"}


# --------------------------------------------------------------------------
# Generation
# --------------------------------------------------------------------------
def _sha256_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _fingerprint() -> dict:
    fp = {"platform": platform.platform(), "python": platform.python_version(),
          "protocol_date": PROTOCOL_DATE}
    for pkg in ("numpy", "scipy", "torch", "pytest"):
        try:
            fp[f"hybrid_venv_{pkg}"] = _md.version(pkg)
        except Exception:
            fp[f"hybrid_venv_{pkg}"] = "ABSENT"
    # Icarus venv is fingerprinted separately (no torch there by design); the
    # values below were captured from C:/Users/user/fly-cognition/.venv at
    # freeze time and are constants of the frozen protocol.
    fp["icarus_venv_python"] = "3.11.9"
    fp["icarus_venv_numpy"] = "1.26.4"
    fp["icarus_venv_scipy"] = "1.17.1"
    fp["icarus_venv_torch"] = "ABSENT (fly/ needs no torch)"
    return fp


def _git_head() -> str:
    return subprocess.run(["git", "rev-parse", "HEAD"], cwd=REPO, capture_output=True, text=True, check=True).stdout.strip()


def _precision_block() -> dict:
    return {
        "note": "adequacy is judged against the frozen go/no-go thresholds, not against reliability estimates; widths computed exactly at freeze time",
        "cp_widths": {
            f"n={n}": {f"{k}/{n}": [round(clopper_pearson(k, n)[0], 4), round(clopper_pearson(k, n)[1], 4)]
                       for k in range(n + 1)}
            for n in (5, 8)
        },
        "claim_boundary": "even a perfect n=8 gives CP lower bound 0.631 (width 0.369); a perfect n=5 gives 0.478 (width 0.522). "
                          "Sample sizes support the pre-registered threshold verdicts only; they CANNOT establish highly reliable "
                          "performance. Reports must present threshold verdict + CI, never a reliability estimate.",
    }


def build_prereg() -> dict:
    statistics = dict(STATISTICS)
    statistics["precision"] = _precision_block()
    return {
        "protocol_id": PROTOCOL_ID,
        "protocol_version": PROTOCOL_VERSION,
        "protocol_date": PROTOCOL_DATE,
        "baseline_commit": BASELINE_COMMIT,
        "package_commit": _git_head(),
        "substrate_baselines": {"icarus_commit": ICARUS_COMMIT, "icarus_pristine_hash": ICARUS_PRISTINE_HASH,
                                "icarus_api_version": ICARUS_API_VERSION, "als_checkpoint": "seed_000/checkpoint.pt (step 3200)"},
        "source_hashes": {f: _sha256_file(REPO / f) for f in SOURCE_FILES},
        "environment_fingerprint": _fingerprint(),
        "location_mapping": MAPPING,
        "criteria": CRITERIA,
        "end_to_end": END_TO_END,
        "statistics": statistics,
        "failure_taxonomy": FAILURE_TAXONOMY,
        "execution_restrictions": EXECUTION_RESTRICTIONS,
        "authorization": {
            "gate": "GATE1_PREPARE_ONLY",
            "execution_authorized": EXECUTION_AUTHORIZED,
            "gate2_execution_authorized": False,
            "note": "Any Gate 2 execution requires a separate, explicit, auditable user authorization action. This file contains no execution token.",
        },
    }


def build_seed_manifest() -> dict:
    acq = []
    for rep in range(STAGE3_SEEDS["icarus_acquisition"]["n_reps"]):
        base = STAGE3_SEEDS["icarus_acquisition"]["base"] + rep * STAGE3_SEEDS["icarus_acquisition"]["rep_stride"]
        acq.append({"rep": rep, "trial_seeds": [base + t for t in range(STAGE3_SEEDS["icarus_acquisition"]["trials_per_rep"])]})
    blanks = []
    for rep in range(STAGE3_SEEDS["icarus_retention_blanks"]["n_reps"]):
        base = STAGE3_SEEDS["icarus_retention_blanks"]["base"] + rep * STAGE3_SEEDS["icarus_retention_blanks"]["rep_stride"]
        blanks.append({"rep": rep, "blank_seeds": [base + b for b in range(STAGE3_SEEDS["icarus_retention_blanks"]["blanks_per_rep"])]})
    return {
        "protocol_id": PROTOCOL_ID,
        "historical_allocations": HISTORICAL_SEEDS,
        "stage3_allocations": {
            "env_seeds": list(range(100, 105)),
            "als_torch_seeds": list(range(500_000, 500_005)),
            "icarus_acquisition_reps": acq,
            "icarus_retention_blank_reps": blanks,
            "icarus_retrieval_probe_seeds": list(range(4_200_000, 4_200_100)),
            "icarus_wrongcue_innate_probe_seeds": list(range(4_300_000, 4_300_100)),
        },
        "independence_rules": [
            "repeated retrieval probes of one acquired association are NOT independent acquisition repetitions",
            "training (acquisition) seeds and probe seeds are separate streams and must not overlap",
            "substrate initialization is per-rep (fresh pristine substrate per acquisition)",
            "env seeds, ALS torch seeds and Icarus seeds are independent streams",
            "FRESH INSTANCE PER EXPERIMENTAL UNIT (review finding A): RealIcarusAssociativeMemory._load() caches "
            "self._substrate and RealALSWorkingMemory._load() caches self._shim, so one adapter instance holds one "
            "mutable substrate for its whole lifetime. Therefore every acquisition rep MUST construct a new "
            "RealIcarusAssociativeMemory, and every task seed MUST construct a new RealALSWorkingMemory(seed=als_seed) "
            "and a new RealIcarusAssociativeMemory. Sharing an adapter across units reuses learned associations and "
            "violates independence. Within one unit, T1->T2 sharing of the Icarus adapter is intentional (that is the "
            "memory under test); across units it is forbidden.",
        ],
    }


def _write_json(path: Path, obj: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def cmd_generate(outdir: str) -> int:
    out = Path(outdir)
    _write_json(out / "preregistration.json", build_prereg())
    _write_json(out / "seed_manifest.json", build_seed_manifest())
    print(f"generated {out}/preregistration.json and seed_manifest.json (execution_authorized={EXECUTION_AUTHORIZED})")
    return 0


# --------------------------------------------------------------------------
# Validation (non-experimental only)
# --------------------------------------------------------------------------
def _expand(spec) -> set[int]:
    if isinstance(spec, list):
        return set(spec)
    if isinstance(spec, dict):
        rng = spec.get("range") or spec.get("nominal_range")
        if rng:
            return set(range(rng[0], rng[1] + 1))
    return set()


def cmd_validate(outdir: str) -> int:
    out = Path(outdir)
    pre = json.loads((out / "preregistration.json").read_text())
    seeds = json.loads((out / "seed_manifest.json").read_text())
    checks: list[dict] = []

    def check(name: str, ok: bool, detail: str = "") -> None:
        checks.append({"check": name, "ok": bool(ok), "detail": detail})

    # 1-2. schema + documents agree (schema = required top-level keys)
    required = {"protocol_id", "protocol_version", "baseline_commit", "source_hashes",
                "environment_fingerprint", "location_mapping", "criteria", "end_to_end",
                "statistics", "failure_taxonomy", "execution_restrictions", "authorization"}
    check("schema_keys_present", required <= set(pre), f"missing: {sorted(required - set(pre))}")
    check("criteria_A_E_present", set("ABCDE") <= set(pre["criteria"]))

    # 3. execution remains disabled — literal flag check
    check("execution_authorized_false", pre["authorization"]["execution_authorized"] is False
          and pre["authorization"]["gate2_execution_authorized"] is False)

    # 4. seed disjointness: stage3 blocks pairwise disjoint
    blocks = {}
    for k, v in seeds["stage3_allocations"].items():
        if k in ("icarus_acquisition_reps", "icarus_retention_blank_reps"):
            s = set()
            for rep in v:
                s |= set(rep.get("trial_seeds") or rep.get("blank_seeds"))
            blocks[k] = s
        else:
            blocks[k] = set(v)
    names = list(blocks)
    disjoint = all(not (blocks[a] & blocks[b]) for i, a in enumerate(names) for b in names[i + 1:])
    check("stage3_seed_blocks_pairwise_disjoint", disjoint)

    # 5. stage3 disjoint from every historical allocation
    hist: set[int] = set()
    for k, v in seeds["historical_allocations"].items():
        hist |= _expand(v)
    overlap = {k: sorted(blocks[k] & hist)[:5] for k in blocks if blocks[k] & hist}
    check("stage3_disjoint_from_all_historical_seeds", not overlap, f"overlap: {overlap}")

    # 6. source hashes match disk
    bad = {f: (pre["source_hashes"][f], _sha256_file(REPO / f)) for f in SOURCE_FILES
           if pre["source_hashes"].get(f) != _sha256_file(REPO / f)}
    check("source_hashes_match_disk", not bad, str(bad))

    # 7. baseline commit is an ancestor of HEAD
    r = subprocess.run(["git", "merge-base", "--is-ancestor", BASELINE_COMMIT, "HEAD"], cwd=REPO)
    check("baseline_commit_is_ancestor_of_HEAD", r.returncode == 0, BASELINE_COMMIT)
    check("prereg_records_baseline", pre["baseline_commit"] == BASELINE_COMMIT)

    # 8. frozen acquisition parameters pinned in the actual source file
    lm = (REPO / "src/m1/location_mapping.py").read_text()
    check("mapping_pinned_to_8a757c7", '8a757c7' in lm and 'GNG521' in lm and '41.5' in lm and '10331' in lm)
    check("frozen_threshold_in_prereg", pre["location_mapping"]["retrieval_threshold_hz"] == 41.5
          and pre["location_mapping"]["readout_body_id"] == 10331
          and pre["location_mapping"]["mapping_version"] == ICARUS_COMMIT)
    check("guard_precedence_first_in_taxonomy", pre["failure_taxonomy"][0]["code"] == "GUARD_FIRED"
          and pre["failure_taxonomy"][0]["precedence"] == 1)
    check("full_drive_forbidden_in_prereg", "FORBIDDEN" in pre["location_mapping"]["acquisition"]["full_drive_acquisition"])

    # 8b. allowed entry points: per-cue path only, full-drive acquire excluded
    acq = pre["location_mapping"]["acquisition"]
    check("allowed_entry_points_per_cue_only",
          acq.get("allowed_entry_points") == ["RealIcarusAssociativeMemory.acquire_location",
                                              "RealIcarusAssociativeMemory.retrieve_location",
                                              "RealIcarusAssociativeMemory.probe"]
          and any("acquire" in f and "full-drive" in f for f in acq.get("forbidden_entry_points", [])),
          str(acq.get("allowed_entry_points")))

    # 8c. fresh-instance-per-unit rule recorded (adapters cache substrate state)
    rules = " ".join(seeds["independence_rules"])
    check("fresh_instance_per_unit_rule_present",
          "FRESH INSTANCE PER EXPERIMENTAL UNIT" in rules and "_substrate" in rules and "_shim" in rules)

    # 8d. precision block present and matches recomputation
    prec = pre["statistics"].get("precision", {})
    ok_prec = "cp_widths" in prec and "claim_boundary" in prec
    if ok_prec:
        for n in (5, 8):
            for k in range(n + 1):
                lo, hi = clopper_pearson(k, n)
                got = prec["cp_widths"][f"n={n}"][f"{k}/{n}"]
                ok_prec = ok_prec and abs(got[0] - round(lo, 4)) < 1e-9 and abs(got[1] - round(hi, 4)) < 1e-9
    check("precision_block_matches_recomputation", ok_prec)

    # 9. statistical boundary tests (Clopper-Pearson, two-sided 95%: tail = alpha/2)
    lo5, hi5 = clopper_pearson(5, 5)
    lo0, hi0 = clopper_pearson(0, 5)
    check("cp_5of5_lower_analytic", abs(lo5 - 0.025 ** 0.2) < 1e-6 and hi5 == 1.0, f"lower={lo5:.6f} (expect {0.025**0.2:.6f})")
    check("cp_0of5_upper_analytic", abs(hi0 - (1 - 0.025 ** 0.2)) < 1e-6 and lo0 == 0.0, f"upper={hi0:.6f}")
    check("cp_8of8_textbook", abs(clopper_pearson(8, 8)[0] - 0.6306) < 1e-3, f"{clopper_pearson(8,8)[0]:.4f}")
    ok_mid = all(clopper_pearson(k, 5)[0] <= k / 5 <= clopper_pearson(k, 5)[1] for k in range(6))
    check("cp_contains_point_estimate", ok_mid)
    try:
        clopper_pearson(6, 5)
        check("cp_rejects_invalid", False)
    except ValueError:
        check("cp_rejects_invalid", True)

    # 10. adversarial scorer boundary tests (scorer logic only; no experiment run)
    check("adversarial_guard_overrides_perfect_retrieval",
          score_trial({"completed": True, "guard_fired": True, "retrieval_claimed": True,
                       "association_registered": True, "readout_hz": 84.0})["verdict"] == "FAIL")
    check("adversarial_reused_state_not_independent",
          score_trial({"completed": True, "repeated_completed_action": True})["verdict"] == "FAIL"
          and not (blocks["icarus_acquisition_reps"] & blocks["icarus_retrieval_probe_seeds"]))
    check("adversarial_incomplete_task_no_success",
          score_trial({"completed": False})["verdict"] == "FAIL")
    check("adversarial_resume_repeat_fails",
          score_trial({"completed": True, "repeated_completed_action": True})["code"] == "REPEATED_COMPLETED_ACTION")
    check("adversarial_shuffled_cue_rejected",
          score_trial({"completed": True, "shuffled_cue_accepted": True})["verdict"] == "FAIL")
    check("adversarial_readout_alone_invalid",
          score_trial({"completed": True, "retrieval_claimed": True, "association_registered": False,
                       "readout_hz": 79.0})["verdict"] == "INVALID")
    check("adversarial_clean_pass",
          score_trial({"completed": True, "retrieval_claimed": True, "association_registered": True,
                       "readout_hz": 84.0})["verdict"] == "PASS")

    # 11. determinism: regeneration is byte-identical
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        cmd_generate(td)
        same = ((Path(td) / "preregistration.json").read_bytes() == (out / "preregistration.json").read_bytes()
                and (Path(td) / "seed_manifest.json").read_bytes() == (out / "seed_manifest.json").read_bytes())
    check("generation_is_deterministic", same)

    # 12. no execution path: AST self-check
    ast_ok, ast_detail = ast_check_self()
    check("ast_check_no_execution_path", ast_ok, ast_detail)

    # 13. no experimental outcomes fabricated in results dir
    files = sorted(p.name for p in out.glob("*.json"))
    check("results_dir_contains_only_prereg_files",
          set(files) <= {"preregistration.json", "seed_manifest.json", "validation_report.json",
                         "FROZEN_PROTOCOL_MANIFEST.json"}, str(files))

    passed = all(c["ok"] for c in checks)
    report = {"protocol_id": PROTOCOL_ID, "validation_of": str(out),
              "non_experimental": True, "checks": checks, "all_passed": passed,
              "note": "This report validates protocol documents only. No experiment was executed."}
    _write_json(out / "validation_report.json", report)
    for c in checks:
        print(("PASS " if c["ok"] else "FAIL ") + c["check"] + (f"  [{c['detail']}]" if c["detail"] and not c["ok"] else ""))
    print(f"ALL_PASSED={passed}")
    return 0 if passed else 1


def ast_check_self() -> tuple[bool, str]:
    tree = ast.parse(Path(__file__).read_text())
    problems = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for a in node.names:
                root = a.name.split(".")[0]
                if a.name in FORBIDDEN_MODULES or root in FORBIDDEN_MODULES:
                    problems.append(f"forbidden import: {a.name}")
        if isinstance(node, ast.ImportFrom):
            mod = (node.module or "").split(".")[0]
            if node.module in FORBIDDEN_MODULES or mod in FORBIDDEN_MODULES:
                problems.append(f"forbidden from-import: {node.module}")
        if isinstance(node, ast.Call):
            f = node.func
            name = f.id if isinstance(f, ast.Name) else (f.attr if isinstance(f, ast.Attribute) else "")
            if name in FORBIDDEN_CALLS:
                problems.append(f"forbidden call: {name}")
            if name == "run" and isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name) and f.value.id == "subprocess":
                args = node.args[0] if node.args else None
                if not (isinstance(args, ast.List) and len(args.elts) >= 2
                        and isinstance(args.elts[0], ast.Constant) and args.elts[0].value == "git"
                        and isinstance(args.elts[1], ast.Constant) and args.elts[1].value in GIT_READONLY):
                    problems.append("subprocess.run not allowlisted to read-only git (argv[0] must be literal 'git', argv[1] a read-only git subcommand)")
    return (not problems), "; ".join(problems) if problems else "imports/calls clean; subprocess limited to read-only git"


def cmd_ast_check() -> int:
    ok, detail = ast_check_self()
    print(("PASS " if ok else "FAIL ") + "ast_check_no_execution_path" + ("" if ok else f"  [{detail}]"))
    return 0 if ok else 1


# --------------------------------------------------------------------------
# Freeze: hash-pin the protocol package + record the exact Gate 2 command.
# freeze-check re-verifies the hashes; ANY change to a pinned file fails it,
# which is what makes "protocol change invalidates authorization" enforceable.
# --------------------------------------------------------------------------
FREEZE_FILES = ["results/m1_stage3/preregistration.json",
                "results/m1_stage3/seed_manifest.json",
                "results/m1_stage3/validation_report.json",
                "scripts/stage3_prereg.py"]
GATE2_COMMAND_TEMPLATE = (
    "python -m src.m1.stage3_matrix --prereg results/m1_stage3/preregistration.json "
    "--expect-prereg-sha256 {prereg_sha} --seeds results/m1_stage3/seed_manifest.json "
    "--out results/m1_stage3/execution"
)


def _freeze_manifest(outdir: Path) -> dict:
    prereg_sha = _sha256_file(outdir / "preregistration.json")
    return {
        "record": "FROZEN_PROTOCOL_MANIFEST",
        "protocol_id": PROTOCOL_ID,
        "protocol_version": PROTOCOL_VERSION,
        "baseline_commit": BASELINE_COMMIT,
        "review_commit": _git_head(),
        "pinned_file_sha256": {f: _sha256_file(REPO / f) for f in FREEZE_FILES},
        "gate2_execution_command": GATE2_COMMAND_TEMPLATE.format(prereg_sha=prereg_sha),
        "gate2_runner_note": ("src/m1/stage3_matrix.py is delivered and hash-pinned at Gate 2 only; it does not exist "
                              "in Gate 1 and must verify --expect-prereg-sha256 before any acquisition. The command "
                              "string above is inert documentation until a separate explicit Gate 2 authorization."),
        "invalidation_rule": ("any change to any pinned file changes its sha256 and fails freeze-check; such a change "
                              "invalidates any Gate 2 authorization and requires renewed independent review"),
        "authorization": {"execution_authorized": EXECUTION_AUTHORIZED,
                          "gate2_execution_authorized": False},
    }


def cmd_freeze(outdir: str) -> int:
    out = Path(outdir)
    manifest = _freeze_manifest(out)
    _write_json(out / "FROZEN_PROTOCOL_MANIFEST.json", manifest)
    print(f"frozen manifest written: {out}/FROZEN_PROTOCOL_MANIFEST.json")
    for f, h in manifest["pinned_file_sha256"].items():
        print(f"  {h[:16]}…  {f}")
    print(f"  gate2 command: {manifest['gate2_execution_command']}")
    return 0


def cmd_freeze_check(outdir: str) -> int:
    out = Path(outdir)
    manifest = json.loads((out / "FROZEN_PROTOCOL_MANIFEST.json").read_text())
    ok = True
    for f, expected in manifest["pinned_file_sha256"].items():
        actual = _sha256_file(REPO / f)
        status = "OK  " if actual == expected else "DRIFT"
        if actual != expected:
            ok = False
        print(f"{status} {f}  expected={expected[:16]}… actual={actual[:16]}…")
    auth_ok = manifest["authorization"]["execution_authorized"] is False
    print(f"{'OK  ' if auth_ok else 'FAIL'} execution_authorized still false")
    print(f"FREEZE_INTACT={ok and auth_ok}")
    return 0 if (ok and auth_ok) else 1


def cli() -> int:
    ap = argparse.ArgumentParser(description="M1 Stage 3 Gate 1 preregistration tool (no execution path)")
    ap.add_argument("command", choices=["generate", "validate", "ast-check", "freeze", "freeze-check"])
    ap.add_argument("--outdir", default=str(REPO / "results" / "m1_stage3"))
    args = ap.parse_args()
    if args.command == "generate":
        return cmd_generate(args.outdir)
    if args.command == "validate":
        return cmd_validate(args.outdir)
    if args.command == "ast-check":
        return cmd_ast_check()
    if args.command == "freeze":
        return cmd_freeze(args.outdir)
    return cmd_freeze_check(args.outdir)


if __name__ == "__main__":
    raise SystemExit(cli())
