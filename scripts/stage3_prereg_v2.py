"""Stage 3 Gate 2 v2 — protocol package generator / validator / freeze-check.

M1-STAGE3-GATE2 v2.0.0 supersedes M1-STAGE3-GATE1 v1.0.0 for EXECUTION only.
The v1 package (results/m1_stage3/) is frozen and immutable and is never
rewritten by this script; the v2 package lives in results/m1_stage3_v2/.

Usage:
    python scripts/stage3_prereg_v2.py generate
    python scripts/stage3_prereg_v2.py validate
    python scripts/stage3_prereg_v2.py freeze-check
"""
from __future__ import annotations

import hashlib
import json
import platform
import sys
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
OUT = REPO / "results" / "m1_stage3_v2"
sys.path.insert(0, str(REPO))

from src.m1 import location_mapping as lm  # noqa: E402

PROTOCOL_ID = "M1-STAGE3-GATE2"
PROTOCOL_VERSION = "2.0.0"
PREREG = OUT / "preregistration.json"
SEEDS = OUT / "seed_manifest.json"
VALIDATION = OUT / "validation_report.json"
MANIFEST = OUT / "FROZEN_PROTOCOL_MANIFEST.json"

# --------------------------------------------------------------------------
# Seed streams — all NEW (the v1 streams 100-104 / 500000-500004 /
# 4_000_000+ are consumed by the 2026-11-12 v1 execution and are NOT reused).
# --------------------------------------------------------------------------
ENV_SEEDS = [200, 201, 202, 203, 204]          # T1 task sessions
T2_ENV_SEEDS = [300, 301, 302, 303, 304]       # T2 sessions (fresh session, different seed)
ALS_SEEDS = [600000, 600001, 600002, 600003, 600004]
ACQ_REP_BASES = [4_100_000 + 100 * i for i in range(8)]
TASK_UNIT_ACQ_BASES = [4_100_800 + 100 * i for i in range(5)]  # T1 acquisitions inside session units
PROBE_SEEDS = [4_400_000 + i for i in range(5)]                  # task-unit retrieval probes (by env seed)
WRONG_CUE_SEEDS = [4_500_000 + i for i in range(5)]              # task-unit wrong-cue probes
REP_PROBE_SEEDS = [{"rep": i, "pre": 4_400_100 + 2 * i, "post": 4_400_101 + 2 * i} for i in range(8)]
REP_WRONGCUE_SEEDS = [4_500_100 + i for i in range(8)]
BLANK_REPS = [{"rep": i, "seeds": [4_600_000 + 100 * i + k for k in range(5)]} for i in range(8)]
TASK_BLANKS = [{"env_seed": ENV_SEEDS[i], "seeds": [4_700_000 + 100 * i + k for k in range(5)]}
               for i in range(5)]

ACQUIRED_LOCATION = "L_A"          # the only acquisition-characterized cue (n=1)
SHUFFLED_CUE_LOCATION = "L_B"       # the cue the shuffled-cue control binds instead
RETRIEVAL_THRESHOLD_HZ = 41.5
READOUT_BODY_ID = 10331
MAX_SPIKES_PER_TRIAL = 150_000
N_TRIALS = 20
TRIAL_DURATION_MS = 1000.0

#: the unit families of the v2 matrix (each with its protocol role)
UNIT_FAMILIES = [
    ("acq-rep", "A/D", "8 independent substrate acquisitions (characterized path), "
                      "with pre/post/wrong-cue probes and 5 retention blanks"),
    ("t1t2", "A", "T1 acquisition session -> T2 fresh-session cue-only retrieval"),
    ("t1t2-shuffled-cue", "A", "negative control: the location is bound to a DIFFERENT cue"),
    ("t1t2-memory-disabled", "A", "negative control: no associative memory in T2"),
    ("t1t2-observation-only", "A", "negative control: location reconstructed from observation only"),
    ("chain", "B", "dependency chain key->door->resource->deliver with substrates in the loop"),
    ("perturbation", "B", "lose-key perturbation: the later action must change"),
    ("obstacle", "C", "controlled obstacle after planning; replan count in [1,3]"),
    ("planning-disabled", "B/C", "negative control: greedy planning"),
    ("random-policy", "B", "negative control: random policy"),
    ("learning-disabled", "D", "negative control: plasticity disarmed -> no association"),
    ("impossible", "E", "GOAL_UNREACHABLE variant + reachable same-seed control"),
    ("resume-twin", "E", "kill at an action boundary -> checkpoint -> resume in a NEW process"),
    ("restart-from-scratch", "E", "negative control for continuity"),
    ("e2e", "E2E", "all criteria in ONE integrated run per seed"),
    ("e2e-als-only", "E2E", "comparison arm: ALS only"),
    ("e2e-icarus-only", "E2E", "comparison arm: Icarus only"),
    ("e2e-stateless", "E2E", "comparison arm: stateless coordinator"),
]


def sha256_file(p: Path) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def sha256_json(obj) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True, default=str).encode()).hexdigest()


def build_seed_manifest() -> dict:
    return {
        "protocol_id": PROTOCOL_ID,
        "protocol_version": PROTOCOL_VERSION,
        "generated": datetime.now(timezone.utc).isoformat(),
        "stage3_allocations": {
            "env_seeds": ENV_SEEDS,
            "t2_env_seeds": T2_ENV_SEEDS,
            "als_torch_seeds": ALS_SEEDS,
            "icarus_acquisition_reps": [
                {"rep": i, "seed_base": ACQ_REP_BASES[i],
                 "trial_seeds": [ACQ_REP_BASES[i] + t for t in range(N_TRIALS)]}
                for i in range(8)
            ],
            "task_unit_acquisition_bases": [
                {"env_seed": ENV_SEEDS[i], "seed_base": TASK_UNIT_ACQ_BASES[i],
                 "trial_seeds": [TASK_UNIT_ACQ_BASES[i] + t for t in range(N_TRIALS)]}
                for i in range(5)
            ],
            "retrieval_probe_seeds": PROBE_SEEDS,
            "wrongcue_probe_seeds": WRONG_CUE_SEEDS,
            "rep_probe_seeds": REP_PROBE_SEEDS,
            "rep_wrongcue_seeds": REP_WRONGCUE_SEEDS,
            "retention_blank_reps": BLANK_REPS,
            "task_unit_blanks": TASK_BLANKS,
        },
        "independence_rules": [
            "FRESH INSTANCE PER EXPERIMENTAL UNIT: every acquisition rep and every "
            "T1 session constructs a NEW RealIcarusAssociativeMemory (fresh pristine "
            "substrate) and a NEW RealALSWorkingMemory(seed=<unit record seed>).",
            "Within one T1->T2 unit the Icarus adapter IS shared on purpose: the "
            "association acquired in T1 is the memory under test in T2.",
            "Repeated retrieval probes of one acquired association are NOT independent "
            "acquisition repetitions.",
            "Acquisition seeds, probe seeds, wrong-cue seeds and blank-trial seeds are "
            "disjoint streams and must never overlap.",
            "Env seeds, ALS torch seeds and Icarus seeds are independent streams.",
            "The v1 seed streams (env 100-104, ALS 500000-500004, acquisition "
            "4_000_000+, probe 4_200_000+, wrong-cue 4_300_000+) are CONSUMED by the "
            "2026-11-12 v1 execution and are never reused.",
        ],
        "historical_allocations": {
            "v1_gate2_execution_2026_11_12": {
                "env_seeds": [100, 101, 102, 103, 104],
                "als_torch_seeds": [500000, 500001, 500002, 500003, 500004],
                "icarus_acquisition_range": [4_000_000, 4_000_799],
                "retrieval_probe_range": [4_200_000, 4_200_004],
                "wrongcue_probe_range": [4_300_000, 4_300_004],
                "note": "consumed by the authorised v1 execution; never re-run, never reused",
            },
            "icarus_ica_m1_1": {
                "acquisition_seed_base": "3_300_000 + k*10_000 (Icarus n=8 protocol, reviewed, not executed)",
                "probe_space": "3_400_000 + k*10_000",
            },
            "hybrid_stage1_probe_acquisition": {"n_trials": 20, "range": [3_300_000, 3_300_019]},
            "hybrid_stage1_probe_blanks": {"range": [3_400_000, 3_400_004]},
            "stage2_real_test_acquisition": {"n_trials": 20, "range": [3_500_000, 3_500_019]},
            "stage2_real_test_blanks": {"range": [3_600_000, 3_600_004]},
        },
    }


def build_preregistration() -> dict:
    return {
        "protocol_id": PROTOCOL_ID,
        "protocol_version": PROTOCOL_VERSION,
        "protocol_date": datetime.now(timezone.utc).date().isoformat(),
        "supersedes": {
            "protocol_id": "M1-STAGE3-GATE1",
            "protocol_version": "1.0.0",
            "reason": [
                "RC1: the v1 runner passed an EMPTY drive_body_ids, so the acquisition "
                "stimulated the cue alone and produced 0.0 Hz at MN9_L in 8/8 reps; the "
                "characterized ICA-M01-1 acquisition (cue GNG521 2 bodies + drive sugar_R "
                "17 bodies at 200 Hz) ran guard-silent and retrieved at 84.0 Hz. The v1 "
                "text 'full_drive_acquisition: FORBIDDEN (Stage 1: 163356 > 150000)' "
                "generalised a DIFFERENT configuration — the whole sugar_R population "
                "used as the CUE (Hybrid attempt A, Icarus "
                "docs/ICA_M1_LOCATION_ENCODING_AUDIT.md §5).",
                "RC2: the v1 runner's Icarus allowlist forbade present_cue, which the "
                "frozen coordinator calls on every step when an associative memory is "
                "attached; 30/30 substrate-wired task units failed at step 1. present_cue "
                "is the READ-ONLY probe path (no drive, no plasticity — fly/api.py:430-441).",
                "RC3: eight preregistered elements had no corresponding unit in the v1 "
                "runner (T1->T2 sessions, shuffled-cue and observation-only controls, "
                "perturbation probes, retention blanks, before/after probes, resume twin "
                "pairs, impossible variant, integrated E2E run).",
            ],
            "v1_artifacts_immutable": "results/m1_stage3/ and results/m1_stage3/execution/ "
                                      "are never rewritten; the v1 verdict stands.",
        },
        "authorization": {
            "execution_authorized": False,
            "gate": "GATE2_PREPARE_ONLY",
            "gate2_execution_authorized": False,
            "note": "Gate 2 execution requires a separate, explicit, auditable human "
                    "authorization action. This file contains no execution token.",
        },
        "location_mapping": {
            "mapping_id": lm.MAPPING_ID,
            "mapping_version": lm.MAPPING_VERSION,
            "readout_body_id": READOUT_BODY_ID,
            "retrieval_threshold_hz": RETRIEVAL_THRESHOLD_HZ,
            "acquired_location": ACQUIRED_LOCATION,
            "canonical_cells": {k: list(v) for k, v in lm.CANONICAL_CELLS.items()},
            "acquisition": {
                "path": "per-cue location acquisition, characterized GNG521-class regime "
                        "(cue = the 2-body GNG521 population, drive = sugar_R 17 bodies)",
                "cue": {"location_id": ACQUIRED_LOCATION, "grn": lm.grn_for_location(ACQUIRED_LOCATION),
                        "body_ids": list(lm.cue_for_location(ACQUIRED_LOCATION))},
                "drive": {"name": "sugar", "rate_hz": 200.0, "body_ids_source": "sugar_R (17 bodies)"},
                "n_trials": N_TRIALS,
                "duration_ms": TRIAL_DURATION_MS,
                "allowed_entry_points": [
                    "RealIcarusAssociativeMemory.acquire_location",
                    "RealIcarusAssociativeMemory.retrieve_location",
                    "RealIcarusAssociativeMemory.present_cue",
                    "RealIcarusAssociativeMemory.probe",
                ],
                "guarded_acquire_rule": (
                    "The coordinator's in-episode acquire(cue='resource_location', "
                    "drive={'kind': 'resource_location', 'value': [x, y]}, n_trials, "
                    "seed_base) is permitted ONLY through the characterized per-cue "
                    "path: the runner's guard resolves the cell to its location id "
                    "(location_id_for_cell) and delegates to acquire_location — the "
                    "2-body GNG521-class cue plus the characterized sugar_R drive, "
                    "at most n_trials=20, with the substrate's own stability guard "
                    "absolute. Any other cue, drive or trial count is refused."
                ),
                "forbidden_entry_points": [
                    "any acquire() call outside the guarded_acquire_rule (unrestricted "
                    "acquisition / full-drive path, e.g. the whole sugar_R population "
                    "as cue — Icarus audit §5)",
                    "RealIcarusAssociativeMemory.erase",
                ],
                "read_only_entry_points": [
                    "RealIcarusAssociativeMemory.present_cue (probe path: cue alone, no drive, "
                    "no plasticity — fly/api.py:430-441)",
                    "RealIcarusAssociativeMemory.probe",
                    "RealIcarusAssociativeMemory.retrieve_location",
                ],
                "guard": {
                    "max_spikes_per_trial": MAX_SPIKES_PER_TRIAL,
                    "name": "stability guard",
                    "precedence": "ABSOLUTE — a guard event fails the condition regardless "
                                  "of any other metric",
                    "evidence": "per-trial spike counts are recorded for every acquisition; "
                                "a guard event is recorded with its spike count",
                },
                "cue_broadening_rule": "The cue population MUST remain the 2-body GNG521 "
                                       "population. Using the whole sugar_R population as a "
                                       "cue is the configuration that trips the guard and is "
                                       "forbidden (Icarus audit §5).",
            },
            "canonical_cell_rule": "The resource is placed at the canonical cell of the "
                                   "acquired location (L_A), so a cue-retrieved location id "
                                   "resolves to an exact actionable cell; the forward hash "
                                   "mapping and the reverse canonical mapping agree by "
                                   "construction.",
        },
        "criteria": {
            "A": {
                "name": "integrated memory",
                "primary_endpoint": "T2 correct-location use WITH an Icarus retrieval "
                                    "(registered association AND readout >= 41.5 Hz AND above "
                                    "the cue's innate MN9_L baseline), per seed; plus the "
                                    "acquisition success fraction over 8 reps",
                "acceptance": ">=4/5 task seeds satisfy the conjunction AND the memory-disabled "
                              "control satisfies it in <=1/5 AND the shuffled-cue control in "
                              "<=1/5 AND >=7/8 independent acquisitions succeed",
                "controls": ["memory_disabled", "shuffled_cue (REPLACE, not append)",
                             "learning_disabled", "observation_only_reconstruction"],
                "claim_boundary": "persistent associative memory only within the characterized "
                                  "regime (GNG521 cue, single readout, one task family); not "
                                  "episodic memory, not general knowledge.",
            },
            "B": {
                "name": "multi-step reasoning",
                "primary_endpoint": "dependency-chain completion (env-verified) and "
                                    "perturbed-intermediate response (later action changes)",
                "acceptance": "5/5 chains complete AND 5/5 perturbation responses change the "
                              "later action",
                "controls": ["planning_disabled_greedy", "random_policy"],
                "claim_boundary": "attribution: coordinator (OD-4a); NOT ALS, NOT Icarus.",
            },
            "C": {
                "name": "goal-directed planning",
                "primary_endpoint": "completion despite a controlled obstacle injected on the "
                                    "agent's route after planning; replan count in [1,3]; no "
                                    "repeated failed action",
                "acceptance": "5/5 succeed despite obstacle AND replan count in [1,3] AND the "
                              "planning-disabled control fails >=4/5",
                "controls": ["planning_disabled_greedy", "random_policy"],
            },
            "D": {
                "name": "adaptive learning",
                "primary_endpoint": "before/after behavioural readout change on the acquired "
                                    "cue, per independent acquisition; weight-hash/footprint "
                                    "change; retention blanks (5 per rep) with unchanged hash "
                                    "and still retrieved; no-port stability; wrong-cue and "
                                    "innate-baseline probes",
                "acceptance": ">=4/5 task seeds show a verified change AND the learning-disabled "
                              "control shows no change in >=4/5 AND >=7/8 acquisitions succeed",
                "controls": ["learning_disabled"],
                "claim_boundary": "ALS in-loop learning = episode-feature port-stepping; the "
                                  "Icarus acquisition claim is n=1-exploratory in its own repo "
                                  "and is replicated here as 8 independent reps of one "
                                  "configuration.",
            },
            "E": {
                "name": "continuity and self-regulation",
                "primary_endpoint": "kill at an action boundary -> checkpoint -> resume in a NEW "
                                    "process; identical final state_hash to the uninterrupted "
                                    "twin; 0 repeated completed actions; staged failure "
                                    "re-planned; impossible variant -> GOAL_UNREACHABLE",
                "acceptance": "5/5 resumed runs match their twin AND 0 repeated completed "
                              "actions AND the restart-from-scratch control fails >=4/5 AND the "
                              "impossible variant reports GOAL_UNREACHABLE in 5/5",
                "controls": ["restart_from_scratch", "uninterrupted_twin", "reachable_same_seed"],
                "claim_boundary": "coordinator/environment continuity only; no mid-episode "
                                  "neural-simulation recovery claimed.",
            },
        },
        "end_to_end": {
            "name": "E2E — unified loop",
            "acceptance": "all five criteria in ONE integrated run per seed; the full system "
                          "beats ALS-only, Icarus-only and stateless on the composite in >=4/5 seeds",
            "task": "T1 acquisition of the resource-location association (Icarus, characterized "
                    "path) -> T2 fresh session with the resource location withheld -> cue-only "
                    "retrieval -> dependency chain -> obstacle -> replan -> delivery, with the "
                    "ALS working state and the Icarus association both in the loop",
            "comparison_arms": ["e2e-als-only", "e2e-icarus-only", "e2e-stateless"],
        },
        "statistics": {
            "denominators": {
                "acquisition_claims": "8 independent substrate acquisitions (repeated retrieval "
                                      "probes are NEVER pooled as independent reps)",
                "task_claims": "5 env seeds per condition",
                "resume_claims": "5 twin pairs",
            },
            "interval": "Clopper-Pearson exact binomial CI (binomial-CDF bisection, stdlib only)",
            "guard_events": "any guard event => condition FAIL (absolute precedence), reported "
                            "with spike counts; never overridden",
            "incomplete_reps": "excluded with a documented reason; no replacement, no additional "
                               "repetitions",
            "missing_data": "missing artefact = failed condition, not imputed",
            "multiple_comparisons": "criteria are separate pre-registered hypotheses; no pooling; "
                                    "each reported with its own CI",
            "precision_claim_boundary": "even a perfect n=8 gives a CP lower bound of 0.631 and a "
                                        "perfect n=5 gives 0.478; the sample sizes support the "
                                        "pre-registered threshold verdicts ONLY and cannot "
                                        "establish highly reliable performance",
        },
        "failure_taxonomy": [
            {"code": "GUARD_FIRED", "note": "absolute; overrides any positive metric",
             "precedence": 1, "verdict": "FAIL"},
            {"code": "INCOMPLETE_TASK", "note": "no success verdict for incomplete runs",
             "precedence": 2, "verdict": "FAIL"},
            {"code": "REPEATED_COMPLETED_ACTION", "note": "resume must not repeat completed actions",
             "precedence": 3, "verdict": "FAIL"},
            {"code": "SHUFFLED_CUE_ACCEPTED", "note": "shuffled cue is never correct retrieval",
             "precedence": 4, "verdict": "FAIL"},
            {"code": "CONTROL_NOT_DISCRIMINATING", "note": "if a negative control passes, the "
                                                         "mechanism is not established",
             "precedence": 5, "verdict": "INCONCLUSIVE"},
            {"code": "READOUT_ALONE_CLAIMED", "note": "elevated MN9_L without a registered "
                                                      "association is innate activity",
             "precedence": 6, "verdict": "INVALID"},
        ],
        "execution_restrictions": [
            "The stability guard is absolute and is the substrate's own check; no threshold, "
            "stimulus parameter or scoring rule is tuned after observation.",
            "The cue population stays the 2-body GNG521 population; the whole sugar_R population "
            "is never used as a cue (that configuration trips the guard).",
            "The unrestricted full-drive acquisition path (RealIcarusAssociativeMemory.acquire) "
            "and erasure (erase) remain forbidden to the runner.",
            "One adapter instance per experimental unit; the Icarus adapter is shared only "
            "within one T1->T2 unit.",
            "No condition may be added, replaced or repeated after authorization without a new "
            "preregistered version.",
            "No historical n=8 result is promoted; every claim comes from this package's own "
            "execution.",
        ],
        "environment_fingerprint": {
            "platform": platform.platform(),
            "python": sys.version.split()[0],
            "hybrid_venv_torch": "2.15.0+cpu",
            "hybrid_venv_numpy": "2.4.3",
            "hybrid_venv_scipy": "1.17.1",
            "icarus_venv_numpy": "1.26.4 (the Icarus repo's own venv; the Hybrid runs both "
                                 "substrates in the Hybrid venv because Icarus's venv has no "
                                 "torch — recorded as an explicit deviation)",
            "note": "the acquisition was measured in the Hybrid venv to reproduce the "
                    "characterized footprint assoc_43313db60de5 and an 85.0 Hz readout; the "
                    "Icarus-repo n=8 protocol review requires the Icarus venv, which is "
                    "recorded here as a deviation to be closed by the next Icarus-side run",
        },
        "substrate_baselines": {
            "als_commit": "f901870",
            "als_checkpoint": "results/base/seed_000/checkpoint.pt (step 3200)",
            "icarus_commit": "8a757c7",
            "icarus_pristine_hash": "384406e9278ae0c0",
            "icarus_api_version": "1.1.0",
        },
        "unit_families": [
            {"family": f, "criteria": c, "purpose": p} for f, c, p in UNIT_FAMILIES
        ],
    }


def validate() -> dict:
    checks = []

    def ck(name, ok, detail=""):
        checks.append({"check": name, "ok": bool(ok), "detail": str(detail)})

    pre = json.loads(PREREG.read_text(encoding="utf-8"))
    seeds = json.loads(SEEDS.read_text(encoding="utf-8"))
    alloc = seeds["stage3_allocations"]

    ck("protocol_id", pre["protocol_id"] == PROTOCOL_ID)
    ck("protocol_version", pre["protocol_version"] == PROTOCOL_VERSION)
    ck("execution_authorized_false", pre["authorization"]["execution_authorized"] is False
       and pre["authorization"]["gate2_execution_authorized"] is False)
    ck("threshold_41_5", pre["location_mapping"]["retrieval_threshold_hz"] == 41.5)
    ck("readout_10331", pre["location_mapping"]["readout_body_id"] == 10331)
    ck("guard_150000", pre["location_mapping"]["acquisition"]["guard"]["max_spikes_per_trial"] == 150000)
    ck("guard_absolute", "ABSOLUTE" in pre["location_mapping"]["acquisition"]["guard"]["precedence"])
    ck("drive_specified", pre["location_mapping"]["acquisition"]["drive"]["body_ids_source"]
       == "sugar_R (17 bodies)")
    ck("cue_is_2_body_gnG521", len(pre["location_mapping"]["acquisition"]["cue"]["body_ids"]) == 2)
    ck("present_cue_is_read_only", any("present_cue" in e for e in
       pre["location_mapping"]["acquisition"]["read_only_entry_points"])
       and any("present_cue" in e for e in pre["location_mapping"]["acquisition"]["allowed_entry_points"]))
    ck("guarded_acquire_rule_present", "guarded_acquire_rule" in pre["location_mapping"]["acquisition"]
       and "acquire_location" in pre["location_mapping"]["acquisition"]["guarded_acquire_rule"])
    ck("full_drive_forbidden", any("unrestricted" in e and "full-drive" in e for e in
       pre["location_mapping"]["acquisition"]["forbidden_entry_points"]))
    ck("erase_forbidden", any("erase" in e for e in
       pre["location_mapping"]["acquisition"]["forbidden_entry_points"]))
    ck("all_criteria_present", set(pre["criteria"]) == {"A", "B", "C", "D", "E"})
    ck("e2e_present", "end_to_end" in pre)

    # matrix completeness: every required protocol element has a unit family
    required = {f for f, _c, _p in UNIT_FAMILIES}
    expected_elements = {
        "T1->T2 cross-session retrieval": "t1t2",
        "shuffled-cue control": "t1t2-shuffled-cue",
        "observation-only control": "t1t2-observation-only",
        "memory-disabled control": "t1t2-memory-disabled",
        "perturbation probe": "perturbation",
        "controlled obstacle": "obstacle",
        "retention blanks + before/after probe": "acq-rep",
        "resume twin pairs": "resume-twin",
        "restart-from-scratch control": "restart-from-scratch",
        "impossible variant": "impossible",
        "integrated E2E run": "e2e",
        "E2E comparison arms": "e2e-als-only",
    }
    for label, fam in expected_elements.items():
        ck("matrix_element:%s" % label, fam in required, fam)

    # seeds: disjoint from every historical stream
    used = set()
    for rep in alloc["icarus_acquisition_reps"]:
        used.update(rep["trial_seeds"])
    for rep in alloc["task_unit_acquisition_bases"]:
        used.update(rep["trial_seeds"])
    used.update(alloc["retrieval_probe_seeds"])
    used.update(alloc["wrongcue_probe_seeds"])
    for r in alloc["rep_probe_seeds"]:
        used.update([r["pre"], r["post"]])
    used.update(alloc["rep_wrongcue_seeds"])
    for b in alloc["retention_blank_reps"]:
        used.update(b["seeds"])
    for b in alloc["task_unit_blanks"]:
        used.update(b["seeds"])
    v1 = set(range(4_000_000, 4_000_800)) | set(range(4_200_000, 4_200_005)) | set(range(4_300_000, 4_300_005))
    hist = set(range(3_300_000, 3_700_000))
    ck("all_icarus_seeds_disjoint_from_v1", not (used & v1), sorted(used & v1)[:5])
    ck("all_icarus_seeds_disjoint_from_history", not (used & hist), sorted(used & hist)[:5])
    allseeds = sorted(used)
    ck("no_duplicate_seeds", len(allseeds) == len(set(allseeds)))
    task_trials = {s for r in alloc["task_unit_acquisition_bases"] for s in r["trial_seeds"]}
    rep_trials = {s for r in alloc["icarus_acquisition_reps"] for s in r["trial_seeds"]}
    ck("task_acq_disjoint_from_rep_acq", not (task_trials & rep_trials))
    ck("env_seeds_new", not (set(alloc["env_seeds"]) & set(range(100, 105))))
    ck("t2_seeds_disjoint_from_t1", not (set(alloc["t2_env_seeds"]) & set(alloc["env_seeds"])))
    ck("als_seeds_new", not (set(alloc["als_torch_seeds"]) & set(range(500000, 500005))))
    ck("probe_streams_disjoint",
       not (set(alloc["retrieval_probe_seeds"]) & set(alloc["wrongcue_probe_seeds"]))
       and not (set(alloc["rep_wrongcue_seeds"]) & ({r["pre"] for r in alloc["rep_probe_seeds"]}
                                                   | {r["post"] for r in alloc["rep_probe_seeds"]})))
    ck("eight_acquisition_reps", len(alloc["icarus_acquisition_reps"]) == 8)
    ck("five_env_seeds", len(alloc["env_seeds"]) == 5 and len(alloc["t2_env_seeds"]) == 5)

    # canonical cells: hash-consistent and reachable
    for loc, cell in lm.CANONICAL_CELLS.items():
        ck("canonical_cell_hash_consistent:%s" % loc, lm.location_id_for_cell(*cell) == loc)
        ck("canonical_cell_known:%s" % loc, lm.canonical_cell_for_location(loc) == cell)

    # CP boundary values (frozen statistical plan)
    from src.m1.stage3_matrix import clopper_pearson
    lo, _hi = clopper_pearson(8, 8, 0.05)
    _lo5, hi5 = clopper_pearson(0, 5, 0.05)
    ck("cp_8of8_lower_0.6306", abs(lo - 0.6306) < 0.001, lo)
    ck("cp_0of5_upper_0.5218", abs(hi5 - 0.5218) < 0.001, hi5)

    ok = all(c["ok"] for c in checks)
    report = {
        "record": "STAGE3_GATE2_V2_VALIDATION_REPORT",
        "protocol_id": PROTOCOL_ID,
        "protocol_version": PROTOCOL_VERSION,
        "generated": datetime.now(timezone.utc).isoformat(),
        "ok": ok,
        "n_checks": len(checks),
        "n_passed": sum(1 for c in checks if c["ok"]),
        "checks": checks,
        "prereg_sha256": sha256_file(PREREG),
        "seed_manifest_sha256": sha256_file(SEEDS),
    }
    VALIDATION.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return report


def freeze() -> dict:
    report = validate()
    if not report["ok"]:
        raise SystemExit("validation failed — refusing to freeze")
    manifest = {
        "record": "FROZEN_PROTOCOL_MANIFEST_V2",
        "protocol_id": PROTOCOL_ID,
        "protocol_version": PROTOCOL_VERSION,
        "frozen_at": datetime.now(timezone.utc).isoformat(),
        "authorization": {"execution_authorized": False, "gate2_execution_authorized": False},
        "pinned_file_sha256": {
            "results/m1_stage3_v2/preregistration.json": sha256_file(PREREG),
            "results/m1_stage3_v2/seed_manifest.json": sha256_file(SEEDS),
            "results/m1_stage3_v2/validation_report.json": sha256_file(VALIDATION),
            "scripts/stage3_prereg_v2.py": sha256_file(Path(__file__)),
        },
        "gate2_execution_command": (
            "python -m src.m1.stage3_matrix_v2 --prereg results/m1_stage3_v2/preregistration.json "
            "--expect-prereg-sha256 <prereg_sha256> --seeds results/m1_stage3_v2/seed_manifest.json "
            "--manifest results/m1_stage3_v2/FROZEN_PROTOCOL_MANIFEST.json "
            "--out results/m1_stage3_v2/execution --authorization <absolute path to the "
            "Gate 2 v2 authorization record>"
        ),
        "supersedes": "results/m1_stage3/FROZEN_PROTOCOL_MANIFEST.json (v1, immutable)",
        "invalidation_rule": "any change to any pinned file changes its sha256 and fails "
                             "freeze-check; such a change invalidates the v2 authorization and "
                             "requires renewed review",
        "runner_note": "src/m1/stage3_matrix_v2.py is hash-pinned at authorization time.",
    }
    MANIFEST.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return manifest


def freeze_check() -> dict:
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    ok = True
    for rel, expected in manifest["pinned_file_sha256"].items():
        actual = sha256_file(REPO / rel)
        good = actual == expected
        ok = ok and good
        print(("OK   " if good else "FAIL ") + rel + "  expected=" + expected[:12]
              + " actual=" + actual[:12])
    pre = json.loads(PREREG.read_text(encoding="utf-8"))
    if pre["authorization"]["execution_authorized"] is not False:
        ok = False
        print("FAIL execution_authorized must remain false in the frozen preregistration")
    else:
        print("OK   execution_authorized still false")
    print("FREEZE_INTACT_V2=" + str(ok))
    return {"ok": ok}


def main(argv=None) -> int:
    import argparse

    ap = argparse.ArgumentParser()
    ap.add_argument("command", choices=["generate", "validate", "freeze", "freeze-check"])
    args = ap.parse_args(argv)
    OUT.mkdir(parents=True, exist_ok=True)
    if args.command == "generate":
        PREREG.write_text(json.dumps(build_preregistration(), indent=2, sort_keys=True) + "\n",
                          encoding="utf-8")
        SEEDS.write_text(json.dumps(build_seed_manifest(), indent=2, sort_keys=True) + "\n",
                         encoding="utf-8")
        print("generated", PREREG, SEEDS)
        return 0
    if args.command == "validate":
        report = validate()
        print("validation ok=%s (%d/%d checks)" % (report["ok"], report["n_passed"], report["n_checks"]))
        for c in report["checks"]:
            if not c["ok"]:
                print("  FAIL", c["check"], c["detail"])
        return 0 if report["ok"] else 1
    if args.command == "freeze":
        m = freeze()
        print("frozen:", json.dumps(m["pinned_file_sha256"], indent=2))
        return 0
    if args.command == "freeze-check":
        return 0 if freeze_check()["ok"] else 1
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
