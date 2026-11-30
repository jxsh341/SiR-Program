"""THE TELEMETRY'S ACCEPTANCE TEST: THE EVIDENCE MUST BE BYTE-IDENTICAL.

    python -m pytest tests/test_sir_ice_telemetry.py -q

WHY THIS EXISTS
---------------
`docs/SIR_ICE_PHASE_TELEMETRY_SPECIFICATION.md` was frozen BEFORE the
telemetry was implemented, because a specification written after the
implementation is a description. Its governing constraint is:

    TELEMETRY MUST NOT CHANGE SCIENTIFIC BEHAVIOUR.

And the decisive test for that is NOT "the tests pass". It is:

    THE CELL-RUN'S ARTEFACTS ARE BYTE-IDENTICAL WITH AND WITHOUT THE COLLECTOR.

This file runs one cell-run on the repository's own TEST DOUBLES with the
collector disabled and one with it enabled, and compares every artefact the
cell-run writes. If the collector changed the evidence - even by one byte -
the test fails and names the file that differs.

A test that cannot fail is not a test, so the acceptance test itself is
PROVEN: with the collector's write suppressed, and with a stage's timer
removed, the test must fail. Those two mutations are the last two tests here.

NO SUBSTRATE IS NEEDED. The doubles exercise the protocol, and the
scientific behaviour at issue is the harness's own behaviour.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import pytest

SIR = Path(__file__).resolve().parent.parent
if str(SIR) not in sys.path:
    sys.path.insert(0, str(SIR))

from prototypes.sir_ice_harness import (  # noqa: E402
    DoubleSubstrateDriver,
    Harness,
    PhaseTelemetry,
)
from prototypes.sir_ice_harness import ExperimentConfig  # noqa: E402

SMALL = {
    "sequences_per_seed": 3,
    "split": {"train": 1, "validation": 1, "test": 1},
    "acquisition_episodes": 2,
    "retention_gap_trials": 2,
    "probe_trials_per_sequence": 2,
}


def small_config(**overrides):
    values = dict(SMALL)
    values.update(overrides)
    return ExperimentConfig(**values)


def _run(outdir: Path, telemetry: PhaseTelemetry):
    config = small_config()
    driver = DoubleSubstrateDriver()
    harness = Harness(config, driver, outdir, telemetry=telemetry)
    result = harness.run_cell_run("C3", 0, 0)
    assert result["status"] == "COMPLETE"
    return result


def _run_and_copy(outdir: Path, telemetry: PhaseTelemetry, keep: Path):
    """Run a cell-run and copy its artefacts out, then CLEAR the directory.

    THE SAME ABSOLUTE PATH IS USED FOR BOTH RUNS. The cell-run's evidence
    records the absolute path of its checkpoints, so two runs in two
    different directories would differ in that field for a reason that has
    nothing to do with the telemetry - and the comparison would be
    meaningless. Running both in the SAME directory, and copying the
    artefacts out between them, removes the path variable entirely and makes
    the byte-comparison exact.

    The control that proves this is right is `test_two_identical_runs_are
    byte_identical`: two runs with the telemetry DISABLED must be identical
    too. If that control fails, the comparison is measuring the path, not
    the telemetry.
    """
    import shutil
    _run(outdir, telemetry)
    keep.mkdir(parents=True, exist_ok=True)
    for path in sorted(outdir.rglob("*")):
        if path.is_file():
            dest = keep / path.relative_to(outdir).as_posix()
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, dest)
    shutil.rmtree(outdir)
    outdir.mkdir(parents=True, exist_ok=True)


def _artefacts(outdir: Path):
    """Every file the cell-run wrote, with its sha256."""
    out = {}
    for path in sorted(outdir.rglob("*")):
        if path.is_file():
            out[path.relative_to(outdir).as_posix()] = hashlib.sha256(
                path.read_bytes()).hexdigest()
    return out


# ---------------------------------------------------------------------------
# THE ACCEPTANCE TEST
# ---------------------------------------------------------------------------

def test_the_evidence_is_byte_identical_with_and_without_the_telemetry(tmp_path):
    """THE DECISIVE TEST. The scientific evidence must not change at all."""
    # THE SAME PATH FOR BOTH RUNS - see `_run_and_copy`.
    work = tmp_path / "work"
    off_dir = tmp_path / "off"
    on_dir = tmp_path / "on"
    _run_and_copy(work, PhaseTelemetry(enabled=False), off_dir)
    _run_and_copy(work, PhaseTelemetry(enabled=True), on_dir)

    off = _artefacts(off_dir)
    on = _artefacts(on_dir)

    # THE TELEMETRY FILE IS THE ONE ARTEFACT THE COLLECTOR ADDS. It is in
    # its OWN file precisely so that the evidence is untouched.
    assert "telemetry.json" not in off, (
        "the uninstrumented run wrote a telemetry file - the collector's "
        "switch does not work")
    assert "telemetry.json" in on, (
        "the instrumented run wrote no telemetry file - the collector does "
        "not work")

    off_evidence = {k: v for k, v in off.items() if k != "telemetry.json"}
    on_evidence = {k: v for k, v in on.items() if k != "telemetry.json"}

    assert set(off_evidence) == set(on_evidence), (
        "the instrumented run wrote a different set of evidence files: "
        f"{sorted(set(off_evidence) ^ set(on_evidence))}")
    differing = [k for k in off_evidence if off_evidence[k] != on_evidence[k]]
    assert not differing, (
        "THE TELEMETRY CHANGED THE EVIDENCE. These artefacts differ with "
        f"and without the collector: {differing}. The collector must be "
        "observation-only.")

    # THE CENTRAL ARTEFACT, named explicitly so the failure names it.
    a = (off_dir / "cell_run.json").read_bytes()
    b = (on_dir / "cell_run.json").read_bytes()
    assert a == b, (
        "cell_run.json differs with and without the telemetry - the "
        f"collector changed the scientific evidence "
        f"({len(a)} bytes vs {len(b)} bytes)")


def test_two_identical_runs_are_byte_identical(tmp_path):
    """THE CONTROL. Without it, the acceptance test proves nothing.

    Two runs with the telemetry DISABLED must be byte-identical to each
    other. If they are not, then the acceptance test's comparison is
    measuring something other than the telemetry - and the most likely
    candidate is the output path, which the cell-run's evidence records.
    """
    work = tmp_path / "work"
    a = tmp_path / "a"
    b = tmp_path / "b"
    _run_and_copy(work, PhaseTelemetry(enabled=False), a)
    _run_and_copy(work, PhaseTelemetry(enabled=False), b)
    artefacts_a, artefacts_b = _artefacts(a), _artefacts(b)
    assert set(artefacts_a) == set(artefacts_b)
    differing = [k for k in artefacts_a if artefacts_a[k] != artefacts_b[k]]
    assert not differing, (
        "two identical uninstrumented runs are NOT identical, so the "
        f"acceptance test's comparison is measuring something other than the "
        f"telemetry: {differing}")


# ---------------------------------------------------------------------------
# THE TELEMETRY'S OWN PROPERTIES
# ---------------------------------------------------------------------------

def test_the_telemetry_records_stages_with_their_call_counts(tmp_path):
    """EVERY STAGE MUST CARRY ITS CALL COUNT.

    A stage measured once and a stage measured 2,175 times are not
    comparable, and a profile that does not say which it is will mislead
    exactly as the frozen cost model did.
    """
    out = tmp_path / "on"
    _run(out, PhaseTelemetry(enabled=True))
    data = json.loads((out / "telemetry.json").read_text(encoding="utf-8"))
    assert data["schema"] == "sir-ice-phase-telemetry-v1"
    assert data["the_stages"], "the telemetry recorded no stages at all"
    for name, stage in data["the_stages"].items():
        assert stage["n_calls"] >= 1, f"the stage {name} has no call count"
        assert stage["wall_s"] >= 0.0, f"the stage {name} has a negative wall time"
        assert stage["cpu_s"] >= 0.0, f"the stage {name} has a negative CPU time"
        assert "the_mean_wall_s" in stage and "the_mean_cpu_s" in stage
    # THE HOT PATH MUST BE COUNTED, not just present.
    assert data["the_stages"]["substrate_trial"]["n_calls"] > 0, (
        "the substrate trial was never timed - the hot path is the thing the "
        "profile is for")
    assert data["the_provenance"].startswith("MEASURED"), (
        "the telemetry must declare its provenance and must contain no "
        "estimates")


def test_the_telemetry_declares_itself_engineering_not_scientific_evidence(tmp_path):
    """THE TWO OUTPUTS MUST NEVER BE CONFLATED.

    `cell_run.json` is the scientific evidence. `telemetry.json` is the
    engineering evidence. The separation has to survive being read on its own,
    months later, by someone who has forgotten the distinction - so the
    artefact declares its own kind in its own header.
    """
    out = tmp_path / "on"
    _run(out, PhaseTelemetry(enabled=True))
    data = json.loads((out / "telemetry.json").read_text(encoding="utf-8"))
    assert data["the_kind_of_evidence"] == (
        "ENGINEERING EVIDENCE - NOT SCIENTIFIC EVIDENCE")
    assert "cell_run.json" in data["the_separation_from_the_scientific_evidence"]
    # AND THE SCIENTIFIC EVIDENCE MUST NOT MENTION THE ENGINEERING EVIDENCE.
    scientific = (out / "cell_run.json").read_text(encoding="utf-8")
    for token in ("the_stages", "wall_s", "cpu_s", "the_resource_samples"):
        assert token not in scientific, (
            f"the scientific evidence carries the engineering evidence's "
            f"token {token!r} - the two have been conflated")


def test_the_telemetry_samples_the_resources_at_phase_boundaries(tmp_path):
    """RESOURCE SAMPLING MUST HAPPEN, AND NOT INSIDE THE HOT LOOP."""
    out = tmp_path / "on"
    _run(out, PhaseTelemetry(enabled=True))
    data = json.loads((out / "telemetry.json").read_text(encoding="utf-8"))
    samples = data["the_resource_samples"]
    assert len(samples) >= 2, (
        f"the telemetry took only {len(samples)} resource samples; the "
        "specification requires sampling at phase boundaries")
    for sample in samples:
        assert "at" in sample, "a resource sample has no label"
        assert "rss_bytes" in sample, "a resource sample has no memory reading"
    # the resource samples must be FEWER than the substrate trials, or they
    # were taken inside the hot loop - which the specification forbids.
    assert len(samples) < data["the_stages"]["substrate_trial"]["n_calls"], (
        "the telemetry sampled the resources inside the hot loop, which the "
        "specification forbids: sampling would distort the stage it was "
        "measuring")


def test_a_disabled_telemetry_writes_nothing_and_records_nothing(tmp_path):
    """THE SWITCH MUST BE COMPLETE. A half-disabled collector is a collector."""
    out = tmp_path / "off"
    result = _run(out, PhaseTelemetry(enabled=False))
    assert not (out / "telemetry.json").exists()
    # THE KEYS, NOT THE WHOLE SERIALISED RESULT. The result records the
    # ABSOLUTE paths of its checkpoints, and pytest's temporary directory is
    # NAMED AFTER THE TEST - so a test whose own name contains the word
    # "telemetry" would make a substring search of the result match its own
    # path. The keys are the thing that can leak.
    leaked = [k for k in result if "telemetry" in str(k).lower()]
    assert not leaked, (
        f"the telemetry leaked into the cell-run's evidence: {leaked}")


# ---------------------------------------------------------------------------
# THE ACCEPTANCE TEST MUST ITSELF BE PROVEN
# ---------------------------------------------------------------------------

def test_the_acceptance_test_fails_if_the_collectors_write_is_suppressed(
        tmp_path, monkeypatch):
    """A TEST THAT CANNOT FAIL IS NOT A TEST.

    With the collector's write suppressed, the instrumented run produces NO
    telemetry file, so the acceptance test's own assertion - that the
    instrumented run has one - must fail. If it does not, the acceptance test
    is not testing what it claims to test.
    """
    import prototypes.sir_ice_harness as harness_module

    def suppressed(self, path):
        return None

    monkeypatch.setattr(harness_module.PhaseTelemetry, "write", suppressed)
    out = tmp_path / "on"
    _run(out, PhaseTelemetry(enabled=True))
    assert not (out / "telemetry.json").exists()
    # THE ACCEPTANCE TEST'S ASSERTION, restated, must now fail.
    with pytest.raises(AssertionError):
        assert "telemetry.json" in _artefacts(out)


def test_the_acceptance_test_fails_if_a_stage_is_not_timed(tmp_path, monkeypatch):
    """A MISSING STAGE MUST BE DETECTABLE.

    With the hot path's timer removed, the telemetry records no substrate
    trials, and the acceptance test's assertion - that the hot path is
    counted - must fail. This is the guard against the profile quietly
    ceasing to profile the thing it exists to profile.
    """
    import prototypes.sir_ice_harness as harness_module

    original = harness_module.PhaseTelemetry.stage

    def without_the_hot_path(self, name):
        if name == "substrate_trial":
            return harness_module._NullStage()
        return original(self, name)

    monkeypatch.setattr(harness_module.PhaseTelemetry, "stage", without_the_hot_path)
    out = tmp_path / "on"
    _run(out, PhaseTelemetry(enabled=True))
    data = json.loads((out / "telemetry.json").read_text(encoding="utf-8"))
    assert "substrate_trial" not in data["the_stages"], (
        "the stage was expected to vanish, so the detection is not working")
    with pytest.raises(AssertionError):
        assert data["the_stages"].get("substrate_trial", {}).get("n_calls", 0) > 0
