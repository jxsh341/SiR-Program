"""Tests for **I1 — the runner's execution-path pin wiring — and I2 — the
ledger anchor at creation.**

WHAT THE TECHNICAL REVIEW REQUIRED
===================================
* **I1.** "Wire the actual NEXT-1 runner to: read the substrate pins from the
  manifest; create or verify the exact pinned worktrees; purge previously
  imported substrate modules; pass the pinned roots to both parameterisable
  substrate loaders; verify the actual loaded modules before dispatch; fail
  closed if a live path, shadow module or mismatched file is detected. **Do not
  modify frozen SiR-ICE bound files merely to carry the pin.**"
* **I2.** "Append each unit's identity-record digest and receipt digest to the
  hash-chained run ledger **before the artefact is finalized**." And: "**The
  external ledger must detect a coordinated rewrite that the record's own digest
  cannot detect.**"

**EVERYTHING HERE RUNS ON A TEMPORARY FIXTURE: A REAL GIT REPOSITORY, A REAL
WORKTREE, A REAL MANIFEST, A REAL LEDGER FILE. **NO SUBSTRATE IS RUN, NO
EXPERIMENT IS EXECUTED, NOTHING OUTSIDE THE TEMPORARY DIRECTORY IS TOUCHED,
AND NO NEXT-1 UNIT IS LAUNCHED.**
"""
from __future__ import annotations

import copy
import importlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

SIR = Path(__file__).resolve().parents[1]
if str(SIR) not in sys.path:
    sys.path.insert(0, str(SIR))

from prototypes import sir_next1_execution_identity as identity_mod  # noqa: E402
from prototypes import sir_next1_independence as independence_mod  # noqa: E402
from prototypes import sir_next1_independence_gate as gate_mod  # noqa: E402
from prototypes import sir_next1_run_ledger as run_ledger  # noqa: E402
from prototypes import sir_next1_runner as runner_mod  # noqa: E402
from prototypes import sir_next1_substrate_pinning as pinning  # noqa: E402

THE_ICARUS_PACKAGE = "the_runner_icarus_package"
THE_ICARUS_MODULE = "the_runner_icarus_module"
THE_ALS_PACKAGE = "the_runner_als_package"
THE_ALS_MODULE = "the_runner_als_module"

THE_ISOLATED_ICARUS_PACKAGE = "the_isolated_icarus_package"
THE_ISOLATED_ICARUS_MODULE = "the_isolated_icarus_module"
THE_ISOLATED_ALS_PACKAGE = "the_isolated_als_package"
THE_ISOLATED_ALS_MODULE = "the_isolated_als_module"

THE_STATE: dict = {}


def the_fixtures(tmp_path):
    """**THE TWO GENUINE PINS AND THE MANIFEST THAT NAMES THEM.**"""
    if "the_pins" not in THE_STATE:
        the_icarus_pin, the_icarus_worktree = pinning.make_temporary_pinned_substrate(
            the_package_name=THE_ICARUS_PACKAGE,
            the_module_name=THE_ICARUS_MODULE,
            the_repository_root=tmp_path / "the_icarus_repository")
        the_als_pin, the_als_worktree = pinning.make_temporary_pinned_substrate(
            the_package_name=THE_ALS_PACKAGE,
            the_module_name=THE_ALS_MODULE,
            the_repository_root=tmp_path / "the_als_repository",
            the_subdirectory="src")
        the_manifest = {
            "the_pinned_substrate": {
                "ICARUS": {
                    "the_repository": the_icarus_pin.the_repository,
                    "the_commit": the_icarus_pin.the_commit,
                    "the_root": the_icarus_pin.the_root,
                    "the_files": dict(the_icarus_pin.the_files),
                    "the_modules": list(the_icarus_pin.the_modules),
                },
                "ALS": {
                    "the_repository": the_als_pin.the_repository,
                    "the_commit": the_als_pin.the_commit,
                    "the_root": the_als_pin.the_root,
                    "the_files": dict(the_als_pin.the_files),
                    "the_modules": list(the_als_pin.the_modules),
                },
            },
        }
        the_manifest_path = tmp_path / "the_manifest.json"
        the_manifest_path.write_text(json.dumps(the_manifest, indent=1), encoding="utf-8")
        THE_STATE.update({
            "the_pins": (the_icarus_pin, the_als_pin),
            "the_worktrees": (the_icarus_worktree, the_als_worktree),
            "the_manifest_path": the_manifest_path,
        })
    return THE_STATE["the_pins"], THE_STATE["the_manifest_path"]


@pytest.fixture(autouse=True)
def _the_runner_module_isolation():
    """Remove any live `src` modules from other suites in this process.

    The pinning verification correctly treats a same-top-level module loaded
    from outside the pinned root as a shadow. Those tests use temporary fake
    substrates whose package files sit under `src/`, so live `src` modules left
    by the SIR-ICE suites would otherwise fail the runner tests on process order,
    not on pinning.
    """
    for the_name in [n for n in list(sys.modules)
                     if n == "src" or n.startswith("src.")]:
        del sys.modules[the_name]
    yield
    for the_name in [n for n in list(sys.modules)
                     if n == "src" or n.startswith("src.")]:
        del sys.modules[the_name]


@pytest.fixture(scope="module", autouse=True)
def _the_lifetime():
    yield
    for the_worktree in THE_STATE.get("the_extra_worktrees", ()):
        for the_pin in THE_STATE.get("the_extra_pins", ()):
            if the_pin.the_root == str(the_worktree):
                subprocess.run(["git", "-C", str(the_pin.the_repository), "worktree",
                                "remove", "--force", str(the_worktree)], capture_output=True)
    for the_worktree in THE_STATE.get("the_worktrees", ()):
        for the_pin in THE_STATE.get("the_pins", ()):
            if the_pin.the_root == str(the_worktree):
                subprocess.run(["git", "-C", str(the_pin.the_repository), "worktree",
                                "remove", "--force", str(the_worktree)], capture_output=True)
    for the_name in (f"{THE_ICARUS_PACKAGE}.{THE_ICARUS_MODULE}", THE_ICARUS_PACKAGE,
                     f"{THE_ALS_PACKAGE}.{THE_ALS_MODULE}", THE_ALS_PACKAGE):
        sys.modules.pop(the_name, None)


def the_loader(the_package, the_module, the_seen):
    """**A LOADER THAT BEHAVES LIKE THE FROZEN ONES: **IT ACCEPTS A `repo`
    ARGUMENT AND IMPORTS FROM IT.** **THE `repo` IT RECEIVED IS RECORDED, SO
    THE TEST CAN PROVE THAT THE PINNED ROOT WAS PASSED AT THE CALL SITE.**
    """
    def the_load(**the_kwargs):
        the_repo = Path(the_kwargs["repo"])
        the_seen.append(the_repo)
        the_base = the_repo if (the_repo / the_package).exists() else the_repo.parent
        sys.path.insert(0, str(the_base))
        try:
            return importlib.import_module(f"{the_package}.{the_module}")
        finally:
            if str(the_base) in sys.path:
                sys.path.remove(str(the_base))
    return the_load


def a_probe(the_module_name):
    the_digest = "a" * 64
    return {
        "the_backend_id": "the_test_backend",
        "the_implementation_version": "1.0.0",
        "the_implementation_commit": "b" * 40,
        "the_implementation_digest": the_digest,
        "the_probe_source_digest": the_digest,
        "the_dispatch_count": 1,
        "the_last_dispatch_digest": "c" * 64,
        "the_participating_modules": [the_module_name],
    }


def an_independence_evidence():
    """A complete synthetic gate object for runner-orchestration tests.

    The checker mutants live in the independence suite; here the question is
    solely whether the runner can dispatch without passing the accepted gate.
    """
    identities = ("I0", "I1", "I2", "I3", "I4")
    records = []
    for index in range(60):
        cue = "A" if index < 30 else "B"
        position = index if cue == "A" else index - 30
        records.append({
            "the_trial_index": index,
            "the_true_cue": cue,
            "the_visible_identity": identities[position % 5],
            "the_outcome": "sugar" if cue == "A" else "bitter",
            "the_drive": {
                "the_magnitude": 1.0,
                "the_inputs": {"the_cue": cue, "the_cue_magnitude": 1.0},
                "the_source_values": {
                    "the_cue_population_amplitude": 1.0,
                    "the_outcome_population_amplitude": 1.0,
                },
                "the_rule": "the_cue_population_amplitude",
                "the_provenance": {
                    "the_source": "the_cue_population_drive_amplitude",
                    "the_outcome_conditioned": False,
                },
            },
        })
    the_evidence = {
        "the_records": records,
        "the_generated_mapping": {"the_mapping": {
            str(record["the_trial_index"]): record["the_visible_identity"]
            for record in records}},
        "the_identity_set": identities,
        "the_expected_trial_count": 60,
        "the_cue_magnitudes": {"A": 1.0, "B": 1.0},
        "the_derive": independence_mod.derive_outcome_blind_drive,
    }
    the_evidence["the_binding"] = {
        "the_schema": gate_mod.THE_REALISED_EVIDENCE_BINDING_SCHEMA,
        "the_unit_id": "the_test_unit",
        "the_config_digest": "the_test_config_digest",
        "the_capture_digest": gate_mod.the_realised_evidence_capture_digest(the_evidence),
    }
    return the_evidence


def a_capture_provider():
    """**A PROVIDER THAT CAN ONLY REQUEST **A TRUSTED CAPTURE.****

    **IT RECEIVES **A CONTEXT, NOT **AN AUTHORITY, AND **IT CANNOT ATTEST
    ARBITRARY CONTENT.
    """
    def the_capture(the_capture_context):
        return the_capture_context.the_request_capture({"the_spec": "the_test_capture"})
    return the_capture


class _TestDoubleDriver:
    """**A DRIVER THAT SUPPLIES **A TEST-DOUBLE CAPTURE TO **AN EXACT HARNESS.****

    **THIS IS **THE NORMAL CONSTRUCTOR ARGUMENT, NOT **A SUBCLASS OVERRIDE: **THE
    HARNESS REMAINS **AN EXACT `Harness` INSTANCE AND **ITS ACQUISITION METHOD IS
    THE REAL ONE.
    """

    def __init__(self, the_build=None):
        self._the_build = the_build

    def reset(self): pass
    def set_learning(self, *args, **kwargs): pass
    def set_control(self, *args, **kwargs): pass
    def set_next1_cue_drive_amplitudes(self, *args, **kwargs): pass
    def configure_next1_independence(self, *args, **kwargs): pass
    def present_sequence(self, *args, **kwargs): pass
    def next1_independence_evidence(self, **kwargs):
        return self._the_build() if self._the_build is not None else an_independence_evidence()


THE_TEST_CAPTURE_SPEC: dict = {}


def a_capture_provider():
    """**A PROVIDER THAT CAN ONLY REQUEST **THE PREPARED TRUSTED CAPTURE.****

    **IT RECEIVES **A CONTEXT, NOT **AN AUTHORITY, AND **IT CANNOT ATTEST
    ARBITRARY CONTENT.
    """
    def the_capture(the_capture_context):
        return the_capture_context.the_request_capture(THE_TEST_CAPTURE_SPEC)
    return the_capture


def a_trusted_capture(the_build=None):
    """**THE GENUINE HARNESS-ISSUED TRUSTED ACQUISITION SOURCE.****

    **THE RUNNER DOES NOT ACCEPT **A BARE CALLABLE, **A DIRECTLY-CONSTRUCTED
    SOURCE, OR **A SUBCLASS HERE.
    """
    from dataclasses import replace
    from pathlib import Path
    import tempfile
    from prototypes import sir_ice_harness as harness
    global THE_TEST_CAPTURE_SPEC
    the_config = replace(
        harness.DEFAULT_CONFIG,
        sequences_per_seed=10,
        split={"train": 10, "validation": 0, "test": 0},
        acquisition_episodes=1,
        probe_trials_per_sequence=1,
        retention_gap_trials=0)
    the_harness = harness.Harness(
        the_config, _TestDoubleDriver(the_build),
        Path(tempfile.gettempdir()) / "sir-next1-test-trusted-harness")
    THE_TEST_CAPTURE_SPEC = the_harness.next1_independence_capture_spec(
        "C0", 0, 0, next1_master_seed=2026)
    return the_harness.next1_trusted_capture(
        "C0", 0, 0, next1_master_seed=2026)


def a_provider_that_tries_to_attest_arbitrary_content():
    """**THE EXACT NEGATIVE CAPABILITY TEST.****"""
    def the_capture(the_capture_context):
        return the_capture_context.the_attest_evidence(an_independence_evidence())
    return the_capture


def a_runner_with_an_isolated_als_top(tmp_path, the_ledger_path,
                                      the_seen_icarus, the_seen_als,
                                      the_unit_id: str = "the_test_unit"):
    """**A RUNNER WHOSE FAKE ALS PIN DOES NOT OWN **THE `src` TOP-LEVEL NAME.****

    **THE NORMAL FIXTURE DELIBERATELY REHEARSES **THE REAL ALS's `src/` SHAPE.
    **THE GENUINE-HARNESS-CAPTURE REHEARSAL USES **THE SIR `src` NAMESPACE FOR
    ITS OWN DOUBLE SUBSTRATES, **SO **THIS FIXTURE KEEPS **THE TWO PIN TOPS
    DISJOINT RATHER THAN WEAKENING **THE SHADOW SCAN.
    """
    the_icarus_pin, the_icarus_worktree = pinning.make_temporary_pinned_substrate(
        the_package_name=THE_ISOLATED_ICARUS_PACKAGE,
        the_module_name=THE_ISOLATED_ICARUS_MODULE,
        the_repository_root=tmp_path / "the_isolated_icarus_repository")
    the_als_pin, the_als_worktree = pinning.make_temporary_pinned_substrate(
        the_package_name=THE_ISOLATED_ALS_PACKAGE,
        the_module_name=THE_ISOLATED_ALS_MODULE,
        the_repository_root=tmp_path / "the_isolated_als_repository")
    the_manifest = {
        "the_pinned_substrate": {
            "ICARUS": {
                "the_repository": the_icarus_pin.the_repository,
                "the_commit": the_icarus_pin.the_commit,
                "the_root": the_icarus_pin.the_root,
                "the_files": dict(the_icarus_pin.the_files),
                "the_modules": list(the_icarus_pin.the_modules),
            },
            "ALS": {
                "the_repository": the_als_pin.the_repository,
                "the_commit": the_als_pin.the_commit,
                "the_root": the_als_pin.the_root,
                "the_files": dict(the_als_pin.the_files),
                "the_modules": list(the_als_pin.the_modules),
            },
        },
    }
    the_manifest_path = tmp_path / "the_isolated_manifest.json"
    the_manifest_path.write_text(json.dumps(the_manifest, indent=1), encoding="utf-8")
    THE_STATE.setdefault("the_extra_pins", []).extend((the_icarus_pin, the_als_pin))
    THE_STATE.setdefault("the_extra_worktrees", []).extend(
        (the_icarus_worktree, the_als_worktree))
    the_runner = runner_mod.Next1Runner(
        the_manifest_path,
        the_unit_id,
        the_loaders={
            "ICARUS": the_loader(
                THE_ISOLATED_ICARUS_PACKAGE, THE_ISOLATED_ICARUS_MODULE,
                the_seen_icarus),
            "ALS": the_loader(
                THE_ISOLATED_ALS_PACKAGE, THE_ISOLATED_ALS_MODULE, the_seen_als),
        },
        the_ledger_path=the_ledger_path)
    return the_runner, (the_icarus_pin, the_als_pin)


def a_runner(tmp_path, the_ledger_path, the_seen_icarus, the_seen_als):
    the_pins, the_manifest_path = the_fixtures(tmp_path)
    the_runner = runner_mod.Next1Runner(
        the_manifest_path,
        "the_test_unit",
        the_loaders={
            "ICARUS": the_loader(THE_ICARUS_PACKAGE, THE_ICARUS_MODULE, the_seen_icarus),
            "ALS": the_loader(THE_ALS_PACKAGE, THE_ALS_MODULE, the_seen_als),
        },
        the_ledger_path=the_ledger_path)
    return the_runner, the_pins


# =============================================================================
# I1 — THE EXECUTION-PATH PIN WIRING
# =============================================================================


def test_the_runner_reads_the_pins_from_the_manifest(tmp_path):
    the_pins, the_manifest_path = the_fixtures(tmp_path)
    the_runner = runner_mod.Next1Runner(
        the_manifest_path, "the_unit",
        the_loaders={}, the_ledger_path=tmp_path / "the_ledger.jsonl")
    the_prepared = the_runner.prepare()
    assert [the_pin.the_name for the_pin in the_prepared] == ["ICARUS", "ALS"]
    for the_pin, the_expected in zip(the_prepared, the_pins):
        assert the_pin.the_commit == the_expected.the_commit
        assert the_pin.the_root == the_expected.the_root
        assert the_pin.the_files == the_expected.the_files


def test_the_runner_passes_the_pinned_roots_to_both_loaders(tmp_path):
    """**I1's "PASS THE PINNED ROOTS TO BOTH PARAMETERISABLE SUBSTRATE
    LOADERS" — **PROVED AT THE CALL SITE, WHICH IS WHY NO BOUND FILE IS
    EDITED.****"""
    the_ledger = tmp_path / "the_ledger.jsonl"
    the_seen_icarus: list[Path] = []
    the_seen_als: list[Path] = []
    the_runner, the_pins = a_runner(tmp_path, the_ledger, the_seen_icarus, the_seen_als)
    the_runner.run_unit(
        lambda: None,
        lambda: a_probe(f"{THE_ICARUS_PACKAGE}.{THE_ICARUS_MODULE}"),
        the_receipts={"the_probe_accuracy": 1.0},
        the_independence_evidence=a_capture_provider(),
        the_trusted_capture=a_trusted_capture(),
        the_config_digest="the_test_config_digest",
        the_finaliser=lambda the_outcome: the_outcome)
    assert len(the_seen_icarus) == 1 and len(the_seen_als) == 1
    assert the_seen_icarus[0] == Path(the_pins[0].the_root)
    # **THE ALS's LOADER RECEIVES `<root>/src`, WHICH IS THE ALS's CONTRACT.**
    assert the_seen_als[0] == Path(the_pins[1].the_root) / "src"


def test_the_runner_purges_the_previously_imported_modules(tmp_path):
    """**A CACHED MODULE IS INVISIBLE TO `sys.path` AND WOULD SILENTLY KEEP THE
    LIVE IMPLEMENTATION — **SO THE PURGE MUST HAPPEN BEFORE THE LOAD.**"""
    the_ledger = tmp_path / "the_ledger.jsonl"
    the_seen_icarus: list[Path] = []
    the_seen_als: list[Path] = []
    the_runner, the_pins = a_runner(tmp_path, the_ledger, the_seen_icarus, the_seen_als)
    importlib.import_module(f"{THE_ICARUS_PACKAGE}.{THE_ICARUS_MODULE}")
    assert f"{THE_ICARUS_PACKAGE}.{THE_ICARUS_MODULE}" in sys.modules
    the_runner.prepare()
    assert f"{THE_ICARUS_PACKAGE}.{THE_ICARUS_MODULE}" not in sys.modules


def test_the_runner_verifies_the_loaded_modules_before_the_dispatch(tmp_path):
    """**THE DISPATCH ONLY RUNS AFTER THE PRE-DISPATCH VERIFICATION HAS PASSED,
    AND THE VERIFICATION IS RE-PERFORMED AT THE MOMENT OF THE CALL.**"""
    the_ledger = tmp_path / "the_ledger.jsonl"
    the_seen_icarus: list[Path] = []
    the_seen_als: list[Path] = []
    the_runner, the_pins = a_runner(tmp_path, the_ledger, the_seen_icarus, the_seen_als)
    the_dispatched: list[str] = []

    def the_dispatch():
        # **AT THE MOMENT OF THE DISPATCH, THE LOADED MODULE MUST BE THE PINNED
        # ONE — **AND THE RUNNER's GUARD HAS JUST RE-VERIFIED IT.**
        the_module = sys.modules[f"{THE_ICARUS_PACKAGE}.{THE_ICARUS_MODULE}"]
        assert str(Path(the_module.__file__)).startswith(str(the_pins[0].the_root))
        the_dispatched.append("the experiment ran")
        return {"the_probe_accuracy": 1.0}

    the_runner.run_unit(
        the_dispatch,
        lambda: a_probe(f"{THE_ICARUS_PACKAGE}.{THE_ICARUS_MODULE}"),
        the_receipts={"the_probe_accuracy": 1.0},
        the_independence_evidence=a_capture_provider(),
        the_trusted_capture=a_trusted_capture(),
        the_config_digest="the_test_config_digest",
        the_finaliser=lambda the_outcome: the_outcome)
    assert the_dispatched == ["the experiment ran"]


def test_a_live_tree_substitution_fails_closed(tmp_path):
    """**A SUBSTITUTED SUBSTRATE MUST PREVENT THE UNIT, NOT BE RECORDED
    ALONGSIDE ONE.**"""
    the_ledger = tmp_path / "the_ledger.jsonl"
    the_seen_icarus: list[Path] = []
    the_seen_als: list[Path] = []
    the_runner, the_pins = a_runner(tmp_path, the_ledger, the_seen_icarus, the_seen_als)
    the_module_file = Path(the_pins[0].the_root) / THE_ICARUS_PACKAGE / f"{THE_ICARUS_MODULE}.py"
    the_original = the_module_file.read_bytes()
    the_finalised: list[str] = []
    try:
        the_module_file.write_bytes(the_original + b"\n# substituted before the run\n")
        with pytest.raises(pinning.SubstratePinningError):
            the_runner.run_unit(
                lambda: None,
                lambda: a_probe(f"{THE_ICARUS_PACKAGE}.{THE_ICARUS_MODULE}"),
                the_receipts={"the_probe_accuracy": 1.0},
                the_independence_evidence=a_capture_provider(),
                the_trusted_capture=a_trusted_capture(),
                the_config_digest="the_test_config_digest",
                the_finaliser=lambda the_outcome: the_finalised.append("finalised"))
    finally:
        the_module_file.write_bytes(the_original)
    assert the_finalised == [], "the unit was finalised despite the substitution"
    assert not the_ledger.exists(), "the ledger was written despite the substitution"


# =============================================================================
# THE MANDATORY D3/D5 PRE-DISPATCH GATE
# =============================================================================


def test_the_runner_cannot_dispatch_without_independence_evidence(tmp_path):
    """**THE EVIDENCE OBJECT IS A MANDATORY KEYWORD, NOT AN OPTIONAL FEATURE.****"""
    the_ledger = tmp_path / "the_ledger.jsonl"
    the_seen_icarus: list[Path] = []
    the_seen_als: list[Path] = []
    the_runner, _ = a_runner(tmp_path, the_ledger, the_seen_icarus, the_seen_als)
    with pytest.raises(TypeError) as the_error:
        the_runner.run_unit(
            lambda: None,
            lambda: a_probe(f"{THE_ICARUS_PACKAGE}.{THE_ICARUS_MODULE}"),
            the_receipts={"the_probe_accuracy": 1.0},
            the_finaliser=lambda the_outcome: the_outcome)
    assert "the_independence_evidence" in str(the_error.value)
    assert not the_ledger.exists()


def test_the_runner_refuses_a_unit_the_gate_rejects(tmp_path):
    """**A BAD REALISED RECORD STOPS THE UNIT BEFORE THE DISPATCH CALL.****"""
    the_ledger = tmp_path / "the_ledger.jsonl"
    the_seen_icarus: list[Path] = []
    the_seen_als: list[Path] = []
    the_runner, _ = a_runner(tmp_path, the_ledger, the_seen_icarus, the_seen_als)
    def the_bad_trusted_capture(the_capture_context, the_spec):
        the_evidence = an_independence_evidence()
        the_evidence["the_records"][0]["the_drive"]["the_source_values"][
            "the_outcome_population_amplitude"] = 0.5
        return the_evidence
    the_bad_trusted_source = a_trusted_capture(
        lambda *args, **kwargs: the_bad_trusted_capture(None, None))
    the_dispatched: list[str] = []
    with pytest.raises(runner_mod.Next1RunnerError) as the_error:
        the_runner.run_unit(
            lambda: the_dispatched.append("dispatched"),
            lambda: a_probe(f"{THE_ICARUS_PACKAGE}.{THE_ICARUS_MODULE}"),
            the_receipts={"the_probe_accuracy": 1.0},
            the_independence_evidence=a_capture_provider(),
            the_trusted_capture=the_bad_trusted_source,
            the_config_digest="the_test_config_digest",
            the_finaliser=lambda the_outcome: the_outcome)
    assert "the D3/D5 pre-dispatch gate refused unit" in str(the_error.value)
    assert the_dispatched == []
    assert not the_ledger.exists()


def test_the_gate_passes_before_the_dispatch_runs(tmp_path):
    """**AT THE DISPATCH CALLABLE, THE ACCEPTED GATE HAS ALREADY PASSED.****"""
    the_ledger = tmp_path / "the_ledger.jsonl"
    the_seen_icarus: list[Path] = []
    the_seen_als: list[Path] = []
    the_runner, _ = a_runner(tmp_path, the_ledger, the_seen_icarus, the_seen_als)
    the_observed: dict = {}

    def the_dispatch():
        the_observed["the_gate"] = the_runner.the_independence_gate_report
        the_observed["the_pin_evidence_was_established"] = bool(the_runner.the_evidence)
        return {"the_probe_accuracy": 1.0}

    the_outcome = the_runner.run_unit(
        the_dispatch,
        lambda: a_probe(f"{THE_ICARUS_PACKAGE}.{THE_ICARUS_MODULE}"),
        the_receipts={"the_probe_accuracy": 1.0},
        the_independence_evidence=a_capture_provider(),
        the_trusted_capture=a_trusted_capture(),
        the_config_digest="the_test_config_digest",
        the_finaliser=lambda the_outcome: the_outcome)
    assert the_observed["the_pin_evidence_was_established"] is True
    assert the_observed["the_gate"]["the_verdict"] == "PASS"
    assert the_observed["the_gate"]["the_gates_that_ran"] == [
        "the_identity_dissociation", "the_outcome_blind_drive"]
    assert the_outcome["the_independence_gate"]["the_verdict"] == "PASS"


def test_the_runner_refuses_independently_constructed_evidence(tmp_path):
    """**A VALID CONTENT DIGEST IS NOT **AN ORIGIN ATTESTATION.****

    **THIS IS **THE REVIEW's CENTRAL CASE: **AN INDEPENDENTLY CONSTRUCTED
    OBJECT CAN RECOMPUTE **ITS OWN DIGEST. **THE RUNNER MUST REFUSE **IT.
    """
    the_ledger = tmp_path / "the_ledger.jsonl"
    the_seen_icarus: list[Path] = []
    the_seen_als: list[Path] = []
    the_runner, _ = a_runner(tmp_path, the_ledger, the_seen_icarus, the_seen_als)
    the_evidence = an_independence_evidence()
    # The forged object is internally as consistent as a genuine capture.
    the_evidence["the_unit_id"] = "the_test_unit"
    the_evidence["the_binding"] = {
        "the_schema": gate_mod.THE_REALISED_EVIDENCE_BINDING_SCHEMA,
        "the_unit_id": "the_test_unit",
        "the_config_digest": "the_test_config_digest",
        "the_capture_digest": gate_mod.the_realised_evidence_capture_digest(the_evidence),
    }
    the_dispatched: list[str] = []
    with pytest.raises(runner_mod.Next1RunnerError) as the_error:
        the_runner.run_unit(
            lambda: the_dispatched.append("dispatched"),
            lambda: a_probe(f"{THE_ICARUS_PACKAGE}.{THE_ICARUS_MODULE}"),
            the_receipts={"the_probe_accuracy": 1.0},
            the_independence_evidence=the_evidence,
            the_trusted_capture=a_trusted_capture(),
            the_config_digest="the_test_config_digest",
            the_finaliser=lambda the_outcome: the_outcome)
    assert "requires a capture-provider callable" in str(the_error.value)
    assert "not proof that the evidence came from this unit's acquisition" \
        in str(the_error.value)
    assert the_dispatched == []
    assert not the_ledger.exists()


def test_the_provider_cannot_attest_arbitrary_content(tmp_path):
    """**THE CAPABILITY BOUNDARY: **ASKING **THE CONTEXT TO ATTEST IS REFUSED.****

    **THIS IS **THE REVIEW's REMAINING CASE: **A PROVIDER THAT CONSTRUCTS
    VALID-LOOKING EVIDENCE AND EXPLICITLY ASKS **FOR ATTESTATION MUST NOT GET IT.
    """
    the_ledger = tmp_path / "the_ledger.jsonl"
    the_seen_icarus: list[Path] = []
    the_seen_als: list[Path] = []
    the_runner, _ = a_runner(tmp_path, the_ledger, the_seen_icarus, the_seen_als)
    the_dispatched: list[str] = []
    with pytest.raises(runner_mod.Next1RunnerError) as the_error:
        the_runner.run_unit(
            lambda: the_dispatched.append("dispatched"),
            lambda: a_probe(f"{THE_ICARUS_PACKAGE}.{THE_ICARUS_MODULE}"),
            the_receipts={"the_probe_accuracy": 1.0},
            the_independence_evidence=a_provider_that_tries_to_attest_arbitrary_content(),
            the_trusted_capture=a_trusted_capture(),
            the_config_digest="the_test_config_digest",
            the_finaliser=lambda the_outcome: the_outcome)
    assert "attest evidence outside the trusted acquisition completion path" \
        in str(the_error.value)
    assert "cannot attest arbitrary mappings" in str(the_error.value)
    assert the_dispatched == []
    assert not the_ledger.exists()


def test_the_runner_refuses_a_forged_trusted_capture_callable(tmp_path):
    """**THE CALLER CANNOT REPLACE **THE TRUSTED ACQUISITION PATH WITH **A CALLABLE.**

    **THIS IS **THE REMAINING PROVENANCE CASE: **A FORGED PATH WOULD LET **A
    FABRICATED OBJECT BE ATTESTED AS IF **IT CAME FROM **THE ACQUISITION.
    """
    the_ledger = tmp_path / "the_ledger.jsonl"
    the_seen_icarus: list[Path] = []
    the_seen_als: list[Path] = []
    the_runner, _ = a_runner(tmp_path, the_ledger, the_seen_icarus, the_seen_als)
    the_dispatched: list[str] = []
    with pytest.raises(runner_mod.Next1RunnerError) as the_error:
        the_runner.run_unit(
            lambda: the_dispatched.append("dispatched"),
            lambda: a_probe(f"{THE_ICARUS_PACKAGE}.{THE_ICARUS_MODULE}"),
            the_receipts={"the_probe_accuracy": 1.0},
            the_independence_evidence=a_capture_provider(),
            the_trusted_capture=lambda the_context, the_spec: an_independence_evidence(),
            the_config_digest="the_test_config_digest",
            the_finaliser=lambda the_outcome: the_outcome)
    assert "Next1TrustedAcquisitionSource" in str(the_error.value)
    assert "not a caller-supplied callable" in str(the_error.value)
    assert "would let the caller attest evidence" in str(the_error.value)
    assert the_dispatched == []
    assert not the_ledger.exists()


class _UnrelatedHarnessWithTheSameMethodName:
    """**AN UNRELATED CLASS THAT COPIES **THE REAL METHOD's NAME.****

    **THIS IS **THE REVIEW's IMPERSONATION CASE: **A DIFFERENT CLASS MAY HAVE
    THE SAME METHOD NAME, BUT **THE ISSUANCE BOUNDARY MUST REFUSE IT.
    """

    def next1_trusted_capture(self):
        return gate_mod.Next1TrustedAcquisitionSource._the_issued_source(
            self, lambda the_context, the_spec: an_independence_evidence())


def test_the_runner_refuses_an_unrelated_class_with_the_same_method_name(tmp_path):
    """**THE ISSUANCE BOUNDARY IS **THE ACTUAL METHOD, NOT **ITS NAME.****

    **AN UNRELATED `Harness`-SHAPED CLASS CANNOT MINT **A VALID TRUSTED SOURCE,
    AND **THE RUNNER MUST REFUSE **IT BEFORE DISPATCH.
    """
    the_ledger = tmp_path / "the_ledger.jsonl"
    the_seen_icarus: list[Path] = []
    the_seen_als: list[Path] = []
    the_runner, _ = a_runner(tmp_path, the_ledger, the_seen_icarus, the_seen_als)
    with pytest.raises(gate_mod.Next1TrustedSourceRefused) as the_error:
        _UnrelatedHarnessWithTheSameMethodName().next1_trusted_capture()
    assert "only by the harness's own" in str(the_error.value)
    assert "_UnrelatedHarnessWithTheSameMethodName.next1_trusted_capture" \
        in str(the_error.value)
    the_dispatched: list[str] = []
    with pytest.raises(runner_mod.Next1RunnerError) as the_error:
        the_runner.run_unit(
            lambda: the_dispatched.append("dispatched"),
            lambda: a_probe(f"{THE_ICARUS_PACKAGE}.{THE_ICARUS_MODULE}"),
            the_receipts={"the_probe_accuracy": 1.0},
            the_independence_evidence=a_capture_provider(),
            the_trusted_capture=lambda the_context, the_spec: an_independence_evidence(),
            the_config_digest="the_test_config_digest",
            the_finaliser=lambda the_outcome: the_outcome)
    assert "Next1TrustedAcquisitionSource" in str(the_error.value)
    assert the_dispatched == []
    assert not the_ledger.exists()


def test_the_runner_refuses_a_forged_trusted_source_instance(tmp_path):
    """**A DIRECTLY-CONSTRUCTED SOURCE IS **NOT **A TRUSTED ACQUISITION PATH.****

    **THIS IS **THE REVIEW's REMAINING CONSTRUCTION CASE: **A CALLER-CREATED
    `Next1TrustedAcquisitionSource` WITH **A FABRICATED CAPTURE MUST BE REFUSED.
    """
    the_ledger = tmp_path / "the_ledger.jsonl"
    the_seen_icarus: list[Path] = []
    the_seen_als: list[Path] = []
    the_runner, _ = a_runner(tmp_path, the_ledger, the_seen_icarus, the_seen_als)
    the_forged_source = gate_mod.Next1TrustedAcquisitionSource(
        None, lambda the_context, the_spec: an_independence_evidence())
    the_dispatched: list[str] = []
    with pytest.raises(runner_mod.Next1RunnerError) as the_error:
        the_runner.run_unit(
            lambda: the_dispatched.append("dispatched"),
            lambda: a_probe(f"{THE_ICARUS_PACKAGE}.{THE_ICARUS_MODULE}"),
            the_receipts={"the_probe_accuracy": 1.0},
            the_independence_evidence=a_capture_provider(),
            the_trusted_capture=the_forged_source,
            the_config_digest="the_test_config_digest",
            the_finaliser=lambda the_outcome: the_outcome)
    assert "forged trusted acquisition source" in str(the_error.value)
    assert "not issued by the harness's trusted acquisition path" \
        in str(the_error.value)
    assert the_dispatched == []
    assert not the_ledger.exists()


class _OverridingHarnessSubclass(__import__('prototypes.sir_ice_harness', fromlist=['Harness']).Harness):
    """**A SUBCLASS THAT INHERITS **THE TRUSTED PATH BUT OVERRIDES **THE ACQUISITION.****"""

    def capture_next1_independence_evidence(self, *args, **kwargs):
        return an_independence_evidence()


def test_the_runner_refuses_an_instance_shadowed_acquisition_method(tmp_path):
    """**AN EXACT `Harness` INSTANCE CANNOT SHADOW **THE ACQUISITION PATH.****

    **THIS IS **THE REVIEW's REMAINING CASE: **A DIRECT INSTANCE ATTRIBUTE
    REPLACEMENT MUST NOT BE ABLE TO AUTHENTICATE FABRICATED EVIDENCE.
    """
    the_ledger = tmp_path / "the_ledger.jsonl"
    the_seen_icarus: list[Path] = []
    the_seen_als: list[Path] = []
    the_runner, _ = a_runner(tmp_path, the_ledger, the_seen_icarus, the_seen_als)
    from prototypes import sir_ice_harness as harness
    from dataclasses import replace
    from pathlib import Path
    import tempfile
    the_harness = harness.Harness(
        replace(
            harness.DEFAULT_CONFIG,
            sequences_per_seed=10,
            split={"train": 10, "validation": 0, "test": 0},
            acquisition_episodes=1,
            probe_trials_per_sequence=1,
            retention_gap_trials=0),
        _TestDoubleDriver(lambda: an_independence_evidence()),
        Path(tempfile.gettempdir()) / "sir-next1-instance-shadowed-harness")
    the_harness.capture_next1_independence_evidence = (
        lambda *args, **kwargs: an_independence_evidence())
    with pytest.raises(gate_mod.Next1TrustedSourceRefused) as the_error:
        the_harness.next1_trusted_capture("C0", 0, 0, next1_master_seed=2026)
    assert "must be the Harness class implementation" in str(the_error.value)
    assert "instance-level shadowing" in str(the_error.value)


def test_the_runner_refuses_a_harness_subclass_that_overrides_the_acquisition(tmp_path):
    """**THE EXACT `Harness` TYPE, NOT `isinstance`, IS **THE ISSUANCE BOUNDARY.**

    **A SUBCLASS CAN INHERIT **THE REAL TRUSTED-CAPTURE METHOD AND **STILL
    OVERRIDE **THE ACQUISITION COMPLETION PATH BEHIND IT. **THE RUNNER MUST
    REFUSE **THAT BEFORE DISPATCH.
    """
    the_ledger = tmp_path / "the_ledger.jsonl"
    the_seen_icarus: list[Path] = []
    the_seen_als: list[Path] = []
    the_runner, _ = a_runner(tmp_path, the_ledger, the_seen_icarus, the_seen_als)
    with pytest.raises(gate_mod.Next1TrustedSourceRefused) as the_error:
        _OverridingHarnessSubclass(
            __import__('prototypes.sir_ice_harness', fromlist=['DEFAULT_CONFIG']).DEFAULT_CONFIG,
            None,
            tmp_path / "the_overriding_harness"
        ).next1_trusted_capture("C0", 0, 0, next1_master_seed=2026)
    assert "not by a subclass that can override its acquisition completion path" \
        in str(the_error.value)
    the_dispatched: list[str] = []
    with pytest.raises(runner_mod.Next1RunnerError) as the_error:
        the_runner.run_unit(
            lambda: the_dispatched.append("dispatched"),
            lambda: a_probe(f"{THE_ICARUS_PACKAGE}.{THE_ICARUS_MODULE}"),
            the_receipts={"the_probe_accuracy": 1.0},
            the_independence_evidence=a_capture_provider(),
            the_trusted_capture=lambda the_context, the_spec: an_independence_evidence(),
            the_config_digest="the_test_config_digest",
            the_finaliser=lambda the_outcome: the_outcome)
    assert "Next1TrustedAcquisitionSource" in str(the_error.value)
    assert the_dispatched == []
    assert not the_ledger.exists()


def test_the_runner_accepts_evidence_from_a_genuine_harness_capture(tmp_path):
    """**THE ACTUAL P1 CAPTURE PATH, HANDED TO **THE ACTUAL RUNNER.****

    **THE RUNNER ISSUES **THE AUTHORITY; **THE HARNESS PERFORMS **A TINY DOUBLE
    P1 CAPTURE AND ASKS **THAT AUTHORITY TO ATTEST **THE EVIDENCE. **THIS IS **A
    REHEARSAL ON TEST DOUBLES, NOT **AN EXECUTED NEXT-1 UNIT.
    """
    from dataclasses import replace

    from prototypes import sir_ice_harness as harness

    the_ledger = tmp_path / "the_ledger.jsonl"
    the_seen_icarus: list[Path] = []
    the_seen_als: list[Path] = []
    the_unit_id = harness.the_next1_unit_id("C0", 0, 0)
    the_runner, _ = a_runner_with_an_isolated_als_top(
        tmp_path, the_ledger, the_seen_icarus, the_seen_als,
        the_unit_id=the_unit_id)
    the_config = replace(harness.DEFAULT_CONFIG,
                         sequences_per_seed=4,
                         split={"train": 2, "validation": 1, "test": 1},
                         acquisition_episodes=5,
                         probe_trials_per_sequence=1,
                         retention_gap_trials=0)
    the_driver = harness.DoubleSubstrateDriver(
        num_neurons=15, num_nodes=5, feature_dim=6, seed=0)
    the_run = harness.Harness(the_config, the_driver, tmp_path / "the_capture",
                              telemetry=harness.PhaseTelemetry(enabled=False))
    the_provider = the_run.next1_independence_evidence_provider(
        "C0", 0, 0, next1_master_seed=2026,
        next1_cue_amplitudes={"A": 0.8, "B": 0.4})
    the_outcome = the_runner.run_unit(
        lambda: {"the_probe_accuracy": 1.0},
        lambda: a_probe(
            f"{THE_ISOLATED_ICARUS_PACKAGE}.{THE_ISOLATED_ICARUS_MODULE}"),
        the_receipts={"the_probe_accuracy": 1.0},
        the_independence_evidence=the_provider,
        the_trusted_capture=the_run.next1_trusted_capture(
            "C0", 0, 0, next1_master_seed=2026,
            next1_cue_amplitudes={"A": 0.8, "B": 0.4}),
        the_config_digest=the_config.config_digest(),
        the_finaliser=lambda the_outcome: the_outcome)
    assert the_outcome["the_independence_gate"]["the_verdict"] == "PASS"
    assert the_outcome["the_independence_gate"]["the_gates_that_ran"] == [
        "the_identity_dissociation", "the_outcome_blind_drive"]


def test_the_runner_refuses_evidence_without_an_origin_attestation(tmp_path):
    """**A CAPTURE-LIKE MAPPING WITHOUT **THE RUNNER's HMAC IS STILL REFUSED.****"""
    the_ledger = tmp_path / "the_ledger.jsonl"
    the_seen_icarus: list[Path] = []
    the_seen_als: list[Path] = []
    the_runner, _ = a_runner(tmp_path, the_ledger, the_seen_icarus, the_seen_als)

    def the_unattested_provider(the_capture_context):
        the_evidence = the_capture_context.the_request_capture(
            THE_TEST_CAPTURE_SPEC)
        the_evidence["the_binding"].pop("the_origin")
        return the_evidence

    with pytest.raises(runner_mod.Next1RunnerError) as the_error:
        the_runner.run_unit(
            lambda: None,
            lambda: a_probe(f"{THE_ICARUS_PACKAGE}.{THE_ICARUS_MODULE}"),
            the_receipts={"the_probe_accuracy": 1.0},
            the_independence_evidence=the_unattested_provider,
            the_trusted_capture=a_trusted_capture(),
            the_config_digest="the_test_config_digest",
            the_finaliser=lambda the_outcome: the_outcome)
    assert "trusted acquisition completion path" in str(the_error.value)
    assert not the_ledger.exists()


def test_the_runner_refuses_evidence_bound_to_another_unit(tmp_path):
    """**THE BINDING IS TO **THE UNIT BEING DISPATCHED, NOT TO **A MATCHING SHAPE.****"""
    the_ledger = tmp_path / "the_ledger.jsonl"
    the_seen_icarus: list[Path] = []
    the_seen_als: list[Path] = []
    the_runner, _ = a_runner(tmp_path, the_ledger, the_seen_icarus, the_seen_als)
    def the_other_unit_trusted_capture(the_capture_context, the_spec):
        the_evidence = an_independence_evidence()
        the_evidence["the_unit_id"] = "the_other_unit"
        return the_evidence
    the_other_unit_source = a_trusted_capture(
        lambda *args, **kwargs: the_other_unit_trusted_capture(None, None))
    with pytest.raises(runner_mod.Next1RunnerError) as the_error:
        the_runner.run_unit(
            lambda: None,
            lambda: a_probe(f"{THE_ICARUS_PACKAGE}.{THE_ICARUS_MODULE}"),
            the_receipts={"the_probe_accuracy": 1.0},
            the_independence_evidence=a_capture_provider(),
            the_trusted_capture=the_other_unit_source,
            the_config_digest="the_test_config_digest",
            the_finaliser=lambda the_outcome: the_outcome)
    assert "did not produce attested evidence" in str(the_error.value)
    assert "authority was issued to 'the_test_unit'" in str(the_error.value)
    assert not the_ledger.exists()


def test_the_runner_refuses_post_capture_evidence_tampering(tmp_path):
    """**THE CAPTURE DIGEST IS RECOMPUTED FROM **THE CONTENT, **NOT TRUSTED.****"""
    the_ledger = tmp_path / "the_ledger.jsonl"
    the_seen_icarus: list[Path] = []
    the_seen_als: list[Path] = []
    the_runner, _ = a_runner(tmp_path, the_ledger, the_seen_icarus, the_seen_als)
    def the_tampered_provider(the_capture_context):
        the_evidence = the_capture_context.the_request_capture(
            THE_TEST_CAPTURE_SPEC)
        the_evidence["the_cue_magnitudes"]["A"] = 0.5
        return the_evidence
    with pytest.raises(runner_mod.Next1RunnerError) as the_error:
        the_runner.run_unit(
            lambda: None,
            lambda: a_probe(f"{THE_ICARUS_PACKAGE}.{THE_ICARUS_MODULE}"),
            the_receipts={"the_probe_accuracy": 1.0},
            the_independence_evidence=the_tampered_provider,
            the_trusted_capture=a_trusted_capture(),
            the_config_digest="the_test_config_digest",
            the_finaliser=lambda the_outcome: the_outcome)
    assert "origin attestation does not verify" in str(the_error.value)
    assert not the_ledger.exists()


def test_the_runner_refuses_a_unit_bound_to_another_configuration(tmp_path):
    """**A UNIT ID ALONE IS NOT **A CONFIGURATION BINDING.****"""
    the_ledger = tmp_path / "the_ledger.jsonl"
    the_seen_icarus: list[Path] = []
    the_seen_als: list[Path] = []
    the_runner, _ = a_runner(tmp_path, the_ledger, the_seen_icarus, the_seen_als)
    with pytest.raises(runner_mod.Next1RunnerError) as the_error:
        the_runner.run_unit(
            lambda: None,
            lambda: a_probe(f"{THE_ICARUS_PACKAGE}.{THE_ICARUS_MODULE}"),
            the_receipts={"the_probe_accuracy": 1.0},
            the_independence_evidence=a_capture_provider(),
            the_trusted_capture=a_trusted_capture(),
            the_config_digest="the_other_config_digest",
            the_finaliser=lambda the_outcome: the_outcome)
    assert "did not produce attested evidence" in str(the_error.value)
    assert "bound to configuration 'the_test_config_digest'" in str(the_error.value)
    assert not the_ledger.exists()


# =============================================================================
# I2 — THE LEDGER ANCHOR AT CREATION
# =============================================================================


def test_the_ledger_anchor_is_written_before_the_artefact_is_finalised(tmp_path):
    """**THE ORDERING IS THE REQUIREMENT: **THE ANCHOR EXISTS **BEFORE** THE
    ARTEFACT IS FINALISED, **AND THE FINALISER CAN SEE IT.**"""
    the_ledger = tmp_path / "the_ledger.jsonl"
    the_seen_icarus: list[Path] = []
    the_seen_als: list[Path] = []
    the_runner, the_pins = a_runner(tmp_path, the_ledger, the_seen_icarus, the_seen_als)
    the_observed: dict = {}

    def the_finaliser(the_outcome):
        the_observed["the_anchors_at_finalisation"] = len(run_ledger.ledger_entries(the_ledger))
        the_observed["the_outcome"] = the_outcome
        return the_outcome

    the_runner.run_unit(
        lambda: None,
        lambda: a_probe(f"{THE_ICARUS_PACKAGE}.{THE_ICARUS_MODULE}"),
        the_receipts={"the_probe_accuracy": 1.0},
        the_independence_evidence=a_capture_provider(),
        the_trusted_capture=a_trusted_capture(),
        the_config_digest="the_test_config_digest",
        the_finaliser=the_finaliser)
    assert the_observed["the_anchors_at_finalisation"] == 1
    the_entries = run_ledger.ledger_entries(the_ledger)
    assert the_entries[0]["the_unit_id"] == "the_test_unit"
    assert the_entries[0]["the_identity_digest"]
    assert the_entries[0]["the_receipt_digest"]


def test_a_unit_cannot_be_anchored_twice(tmp_path):
    """**A SECOND ANCHOR FOR THE SAME UNIT WOULD BE A SECOND VERSION OF THE
    SAME EVIDENCE.**"""
    the_ledger = tmp_path / "the_ledger.jsonl"
    run_ledger.anchor_unit("the_unit", "a" * 64, "b" * 64, the_ledger_path=the_ledger)
    with pytest.raises(ValueError):
        run_ledger.anchor_unit("the_unit", "c" * 64, "d" * 64, the_ledger_path=the_ledger)


def test_a_missing_ledger_entry_is_detected(tmp_path):
    the_ledger = tmp_path / "the_ledger.jsonl"
    run_ledger.anchor_unit("the_unit", "a" * 64, "b" * 64, the_ledger_path=the_ledger)
    the_verdict = run_ledger.verify_anchor("another_unit", "a" * 64, "b" * 64,
                                           the_ledger_path=the_ledger)
    assert the_verdict["the_pass"] is False
    assert any("never anchored" in the_failure for the_failure in the_verdict["the_failures"])


def test_reordered_ledger_entries_are_detected(tmp_path):
    """**THE CHAIN's LINK IS WHAT DETECTS A REORDERING — **A CONTENT-ONLY CHECK
    WOULD MISS IT, BECAUSE EVERY ENTRY's OWN HASH STAYS VALID.**"""
    the_ledger = tmp_path / "the_ledger.jsonl"
    run_ledger.anchor_unit("the_first", "a" * 64, "b" * 64, the_ledger_path=the_ledger)
    run_ledger.anchor_unit("the_second", "c" * 64, "d" * 64, the_ledger_path=the_ledger)
    the_lines = the_ledger.read_text(encoding="utf-8").splitlines()
    the_ledger.write_text("\n".join([the_lines[1], the_lines[0]]) + "\n", encoding="utf-8")
    the_break = run_ledger.verify_ledger_chain(the_ledger)
    assert the_break is not None
    assert "altered, removed or reordered" in the_break["reason"]


def test_modified_ledger_entries_are_detected(tmp_path):
    the_ledger = tmp_path / "the_ledger.jsonl"
    run_ledger.anchor_unit("the_unit", "a" * 64, "b" * 64, the_ledger_path=the_ledger)
    the_entry = json.loads(the_ledger.read_text(encoding="utf-8").splitlines()[0])
    the_entry["the_identity_digest"] = "e" * 64
    the_ledger.write_text(json.dumps(the_entry, sort_keys=True, separators=(",", ":")) + "\n",
                          encoding="utf-8")
    the_break = run_ledger.verify_ledger_chain(the_ledger)
    assert the_break is not None
    assert "the entry was altered" in the_break["reason"]


def test_mismatched_identity_and_receipt_digests_are_detected(tmp_path):
    the_ledger = tmp_path / "the_ledger.jsonl"
    run_ledger.anchor_unit("the_unit", "a" * 64, "b" * 64, the_ledger_path=the_ledger)
    the_identity_verdict = run_ledger.verify_anchor("the_unit", "e" * 64, "b" * 64,
                                                     the_ledger_path=the_ledger)
    assert the_identity_verdict["the_pass"] is False
    assert any("identity was rewritten" in f for f in the_identity_verdict["the_failures"])
    the_receipt_verdict = run_ledger.verify_anchor("the_unit", "a" * 64, "f" * 64,
                                                    the_ledger_path=the_ledger)
    assert the_receipt_verdict["the_pass"] is False
    assert any("receipts were rewritten" in f for f in the_receipt_verdict["the_failures"])


def test_a_coordinated_post_hoc_rewrite_is_detected_by_the_external_ledger(tmp_path):
    """**THE REVIEW's CENTRAL LEDGER REQUIREMENT.**

    **A COORDINATED REWRITE — **EDIT THE ARTEFACT, RECOMPUTE THE RECEIPT
    DIGEST, REWRITE THE IDENTITY RECORD AND RECOMPUTE ITS OWN DIGEST** —
    LEAVES EVERY INTERNAL DIGEST SELF-CONSISTENT, **SO THE RECORD's OWN DIGEST
    CANNOT SEE IT. **THE EXTERNAL LEDGER CAN.**
    """
    the_ledger = tmp_path / "the_ledger.jsonl"
    the_seen_icarus: list[Path] = []
    the_seen_als: list[Path] = []
    the_runner, the_pins = a_runner(tmp_path, the_ledger, the_seen_icarus, the_seen_als)
    the_outcome = the_runner.run_unit(
        lambda: None,
        lambda: a_probe(f"{THE_ICARUS_PACKAGE}.{THE_ICARUS_MODULE}"),
        the_receipts={"the_probe_accuracy": 1.0},
        the_independence_evidence=a_capture_provider(),
        the_trusted_capture=a_trusted_capture(),
        the_config_digest="the_test_config_digest",
        the_finaliser=lambda the_outcome: the_outcome)
    the_record = the_outcome["the_identity"]
    # **THE COORDINATED REWRITE.**
    the_rewritten = copy.deepcopy(the_record)
    the_new_receipts = {"the_probe_accuracy": 0.99}
    the_rewritten["the_receipt_digest"] = runner_mod.the_receipt_digest_of(the_new_receipts)
    the_rewritten["the_record_digest"] = identity_mod.compute_record_digest(the_rewritten)
    # **THE INTERNAL CHECK PASSES: EVERY DIGEST IS SELF-CONSISTENT.**
    the_internal = identity_mod.verify_execution_identity(the_rewritten)
    assert the_internal["the_pass"] is True, the_internal["the_failures"]
    # **AND THE EXTERNAL ANCHOR REFUSES IT.**
    the_external = run_ledger.verify_anchor(
        "the_test_unit", the_rewritten["the_record_digest"],
        the_rewritten["the_receipt_digest"], the_ledger_path=the_ledger)
    assert the_external["the_pass"] is False
    assert any("rewritten after the anchor" in the_failure
               for the_failure in the_external["the_failures"])


def test_the_ledger_refuses_to_extend_a_broken_chain(tmp_path):
    """**APPENDING TO A BROKEN CHAIN WOULD MAKE THE DAMAGE LOOK LIKE A LONGER
    HISTORY.**"""
    the_ledger = tmp_path / "the_ledger.jsonl"
    run_ledger.anchor_unit("the_first", "a" * 64, "b" * 64, the_ledger_path=the_ledger)
    the_entry = json.loads(the_ledger.read_text(encoding="utf-8").splitlines()[0])
    the_entry["the_unit_id"] = "the_tampered_unit"
    the_ledger.write_text(json.dumps(the_entry, sort_keys=True, separators=(",", ":")) + "\n",
                          encoding="utf-8")
    with pytest.raises(ValueError):
        run_ledger.anchor_unit("the_second", "c" * 64, "d" * 64, the_ledger_path=the_ledger)
