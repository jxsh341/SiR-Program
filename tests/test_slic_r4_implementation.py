"""SLIC-R4 implementation tests.

These validate the INSTRUMENT against constructed cases with known behaviour.
The experimental population is never executed: the tests assert that the
executor REFUSES it under a Stage A authorization.
"""
from __future__ import annotations

import ast
import json
import subprocess
import sys
from pathlib import Path

import pytest

SIR = Path(__file__).resolve().parents[1]
for extra in (SIR, SIR / "prototypes/reasoning", SIR / "scripts"):
    if str(extra) not in sys.path:
        sys.path.insert(0, str(extra))

PROTOCOL_DIR = SIR / "results/slic_r4_protocol"
IMPLEMENTATION_DIR = SIR / "results/slic_r4_implementation"
VALIDATION_RUN = SIR / "results/slic_r4_run_validation"
STAGE_A = SIR / "authorization/slic_r4_implementation_2026-11-25.json"
EXECUTOR = SIR / "prototypes/reasoning/slic_r4_executor.py"
INSTRUMENT_MODULES = [SIR / "prototypes/reasoning/slic_r4_shadow.py",
                      SIR / "prototypes/reasoning/slic_r4_executor.py",
                      SIR / "scripts/slic_r4_make_validation_population.py",
                      SIR / "scripts/slic_r4_build_experimental_manifest.py"]


@pytest.fixture(scope="module")
def shadow_run():
    return json.loads((VALIDATION_RUN / "shadow_arm.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def production_run():
    return json.loads((VALIDATION_RUN / "production_arm.json").read_text(encoding="utf-8"))


def test_the_executor_refuses_the_experimental_population_under_stage_a(tmp_path):
    outdir = tmp_path / "experimental"
    run = subprocess.run([sys.executable, str(EXECUTOR), "--population", "experimental",
                          "--authorization", str(STAGE_A), "--outdir", str(outdir)],
                         capture_output=True, text=True, cwd=SIR)
    assert run.returncode != 0
    assert "REFUSED experimental_population_not_authorized" in (run.stdout + run.stderr)
    assert not outdir.exists()


def test_the_worker_also_refuses_the_experimental_population(tmp_path):
    run = subprocess.run([sys.executable, str(EXECUTOR), "--pass-only", "--pass-id", "1",
                          "--population", "experimental", "--authorization", str(STAGE_A),
                          "--outdir", str(tmp_path / "worker")],
                         capture_output=True, text=True, cwd=SIR)
    assert run.returncode != 0
    assert "REFUSED experimental_population_not_authorized" in (run.stdout + run.stderr)


def test_the_worker_refuses_without_an_authorization(tmp_path):
    run = subprocess.run([sys.executable, str(EXECUTOR), "--pass-only", "--pass-id", "1",
                          "--population", "validation",
                          "--authorization", str(tmp_path / "absent.json"),
                          "--outdir", str(tmp_path / "worker")],
                         capture_output=True, text=True, cwd=SIR)
    assert run.returncode != 0
    assert "REFUSED authorization_present" in (run.stdout + run.stderr)
    assert not (tmp_path / "worker").exists() or not list((tmp_path / "worker").glob("*.json"))


def test_the_constructed_cases_have_the_expected_outcomes(shadow_run):
    records = {record["id"]: record for record in shadow_run["answers"]}
    expectations = {"VAL-01-DERIVABLE": (0, False),
                    "VAL-02-NEG-DERIVABLE-COMPLEMENT": (0, False),
                    "VAL-03-ROUTE-BLOCKED-BY-ABSENT-PREMISE": (0, False),
                    "VAL-04-NO-ROUTE": (0, False),
                    "VAL-05-DEEP-CHAIN-BUDGET": (61, True)}
    for unit_id, (additional, recovery) in expectations.items():
        shadow = records[unit_id]["shadow"]
        assert shadow["n_additional_literals"] == additional, unit_id
        assert bool(shadow["recovery_claimed"]) is recovery, unit_id


def test_the_blocked_route_is_discovered_but_not_evaluable(shadow_run):
    records = {record["id"]: record for record in shadow_run["answers"]}
    complement = records["VAL-03-ROUTE-BLOCKED-BY-ABSENT-PREMISE"]["shadow"]["evaluation"]["complement"]
    assert complement["n_candidate_rules"] >= 1
    assert complement["in_production_closure"] is False
    assert complement["evaluable"] is False
    assert complement["backward_provable"] is False


def test_the_budget_case_is_an_h2_signal(shadow_run, production_run):
    records = {record["id"]: record for record in shadow_run["answers"]}
    production = {record["id"]: record for record in production_run["answers"]}
    case = records["VAL-05-DEEP-CHAIN-BUDGET"]
    assert production["VAL-05-DEEP-CHAIN-BUDGET"]["execution_status"] == "resource_limit"
    assert case["shadow"]["n_additional_literals"] == 61
    assert case["shadow"]["backward_provable_but_absent_from_closure"] == ["query"]
    assert case["relaxed_arm"]["verification_status"] == "verified"


def test_non_interference_is_measured(shadow_run):
    for record in shadow_run["answers"]:
        ni = record["non_interference"]
        assert ni["production_certificate_unchanged"] is True
        assert ni["journal_unchanged"] is True
        assert ni["shadow_origin_entries_in_promotion_ledger"] == 0
        assert ni["shadow_wrote_production_state"] is False


def test_the_repeat_passes_agree():
    measured = json.loads((VALIDATION_RUN / "repeatability.json").read_text(encoding="utf-8"))
    assert measured["n_passes"] == 3
    assert measured["agreement_rate"] == 1.0


def test_a_recovery_requires_a_verified_certificate(shadow_run):
    for record in shadow_run["answers"]:
        shadow = record["shadow"]
        if shadow["recovery_claimed"]:
            assert any(row.get("relaxed_certificate_verified") is True
                       for row in shadow["evaluation"].values())


def test_the_instrument_has_no_label_path():
    forbidden = ("slic_r1_labels", "load_labels", "proofwriter_test.jsonl",
                 "folio_validation.jsonl", "expected_judgment")
    for path in INSTRUMENT_MODULES:
        source = path.read_text(encoding="utf-8")
        tree = ast.parse(source)
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    assert not any(token in alias.name for token in forbidden)
            elif isinstance(node, ast.ImportFrom):
                assert not any(token in (node.module or "") for token in forbidden)
            elif isinstance(node, ast.Constant) and isinstance(node.value, str):
                assert not any(token in node.value for token in forbidden)


def test_the_instrument_has_no_production_write_surface():
    banned = ("promoter", "promote", "trustgate", "trust_gate")
    for path in INSTRUMENT_MODULES:
        source = path.read_text(encoding="utf-8")
        tree = ast.parse(source)
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    assert not any(token.lower() in alias.name.lower() for token in banned)
            elif isinstance(node, ast.ImportFrom):
                assert not any(token.lower() in (node.module or "").lower() for token in banned)


def test_the_experimental_manifest_is_inert_and_matches_the_frozen_populations():
    manifest = json.loads((IMPLEMENTATION_DIR / "experimental_unit_manifest.json")
                          .read_text(encoding="utf-8"))
    populations = json.loads((PROTOCOL_DIR / "POPULATIONS.json").read_text(encoding="utf-8"))
    assert manifest["n_units"] == 206
    assert {u["id"] for u in manifest["units"]} == {u["id"] for u in populations["units"]}


def test_the_stage_a_record_does_not_authorize_execution():
    record = json.loads(STAGE_A.read_text(encoding="utf-8"))
    assert record["implementation_authorized"] is True
    assert record["experimental_execution_authorized"] is False
    assert record["experiment_execution_authorized"] is False


def test_the_frozen_r1_r3_baseline_is_untouched():
    run = subprocess.run([sys.executable, str(SIR / "scripts/slic_r3_freeze_check.py"), "--check"],
                         capture_output=True, text=True, cwd=SIR)
    assert run.returncode == 0, run.stdout + run.stderr
    assert "R3 FREEZE INTACT" in run.stdout
