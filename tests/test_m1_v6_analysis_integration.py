"""The integration test: V6's analysis on the REAL executor records.

The analysis's own suite uses SYNTHETIC fixtures. A synthetic fixture
cannot show that the analysis consumes the records the executor actually
writes -- a field-name or shape mismatch between the producer and the
consumer would pass every synthetic test and fail on the first real run.

So this file produces REAL records -- on a VERIFICATION seed, outside the
protocol band and outside every M1 band -- and feeds them to the analysis.
It answers the focused review's first question mechanically: does the
analysis consume the actual unit records correctly?

NO EXPERIMENTAL SEED IS CONSUMED AND NO PROTOCOL UNIT IS RUN. The seed is
6,000,000: below the protocol band (10,500,000+) and outside the M1
harness band (7,000,000-10,000,000). This file is a VERIFICATION, not
part of the frozen package's contract: it is deliberately NOT among the
manifest's 42 pins, so the reference manifest does not move.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.m1.v6_analysis import analyse
from src.m1.v6_contract import V6Plan

PREREG_PATH = ROOT / "results" / "m1_stage3_v6" / "preregistration.json"
SEED_MANIFEST_PATH = ROOT / "results" / "m1_stage3_v6" / "seed_manifest.json"

ARMS = ("intact", "shuffled", "blanked", "no-als")

#: A VERIFICATION seed: outside the protocol band, outside every M1 band.
VERIFY_SEED = 6_000_000


@pytest.fixture(scope="session")
def prereg() -> dict:
    return json.loads(PREREG_PATH.read_text(encoding="utf-8"))


@pytest.fixture(scope="session")
def seed_manifest() -> dict:
    return json.loads(SEED_MANIFEST_PATH.read_text(encoding="utf-8"))


def test_the_verification_seed_is_outside_the_protocol_band(seed_manifest):
    band = seed_manifest["seed_band"]
    assert VERIFY_SEED < band["start"]
    space = band["exclusions"]["m1_harness_band_space"]
    assert not (space["start"] <= VERIFY_SEED <= space["end"])
    assert VERIFY_SEED not in {u["seed_base"] for u in seed_manifest["units"]}


def test_the_analysis_consumes_the_REAL_executor_records(prereg):
    from scripts.v6_executor import execute_unit
    plan = V6Plan.from_dict(prereg["plan"])
    units = []
    for arm, donor in (("intact", None), ("shuffled", [3, 5]),
                       ("blanked", None), ("no-als", None)):
        result = execute_unit("L_A", VERIFY_SEED, arm, plan,
                              donor_cell=donor,
                              encoded_cell=[3, 4] if arm != "no-als" else None,
                              gate_plan_sha256=_frozen_gate_plan_sha256())
        a = result.artefacts
        a["integrity"] = result.integrity
        a["manifest_unit"] = {"replicate": 0, "arm": arm,
                              "seed_base": VERIFY_SEED,
                              "encoded_cell": [3, 4] if arm != "no-als"
                              else None,
                              "donor_cell": [3, 5] if arm == "shuffled"
                              else None,
                              "expected_class": ([3, 4] if arm == "intact"
                                                 else [3, 5] if arm == "shuffled"
                                                 else "NO_CONTENT")}
        units.append(a)
    # The SET-LEVEL report is attached by the production CLI once the
    # whole arm family has run -- the distinctness check is the one
    # verdict a single unit cannot decide. The analysis REQUIRES it, so
    # this test consumes exactly what the CLI writes.
    from src.m1.v6_contract import run_integrity_checks
    unit_set = [{"arm": a["arm"], "replicate": 0,
                 "state_sha256": a["state_fingerprints"].get("checkpoint")}
                for a in units]
    for a in units:
        a["units"] = unit_set
    set_report = run_integrity_checks(units[0]) if units else {"checks": []}
    set_checks = {c.get("check"): c for c in (set_report.get("checks") or [])}
    for a in units:
        a["set_integrity"] = {
            "checks": [dict(c) for c in (set_report.get("checks") or [])],
            "all_passed": set_report.get("all_passed"),
            "arm_state_distinct": dict(set_checks.get(
                "I3_arm_state_distinct") or {}),
        }
    # The VERIFICATION run is not the protocol's allocation -- its seed is
    # outside the band -- so the analysis is given the allocation THIS
    # run corresponds to. The protocol's own allocation is refused over
    # a foreign run, which is the point of the check.
    verification = {"units": [
        {"replicate": 0, "arm": u["arm"], "seed_base": VERIFY_SEED,
         "encoded_cell": u["manifest_unit"]["encoded_cell"],
         "donor_cell": u["manifest_unit"]["donor_cell"],
         "expected_class": u["manifest_unit"]["expected_class"]}
        for u in units]}
    report = analyse(units, prereg, seed_manifest=verification)
    observed = {u["arm"]: u["phase_test"]["target_with_readback"]
                for u in units}
    assert observed["intact"] == [3, 4]
    assert observed["shuffled"] == [3, 5]
    assert observed["blanked"] is None
    assert observed["no-als"] is None
    assert report["population"]["n_units_total"] == 32
    assert report["population"]["n_records"] == 4
    for arm in ARMS:
        assert report["per_arm"][arm]["end_to_end"]["denominator"] == 8
    assert report["per_arm"]["no-als"]["capability_level"]["denominator"] == 0
    assert report["per_arm"]["no-als"]["end_to_end"]["successes"] == 0
    for arm in ("intact", "shuffled", "blanked"):
        assert report["per_arm"][arm]["capability_level"]["denominator"] == 1
        assert report["per_arm"][arm]["capability_level"]["successes"] == 1


def _frozen_gate_plan_sha256() -> str:
    """The gate's OWN certified plan hash, read from the frozen gate record.

    This is what the production CLI stamps into each unit (F-AN-3). The
    executor never supplies it: a value the executor wrote here would make
    I7 compare its own plan hash with itself.
    """
    record = json.loads((ROOT / "results" / "m1_stage3_v6" /
                         "validation_report.json").read_text(encoding="utf-8"))
    return next(g["state_sha256"] for g in record["gate_results"]["gates"]
                if g["name"] == "V6-G2")
