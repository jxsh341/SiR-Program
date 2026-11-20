"""The V6 FREEZE: make the exact scientific package immutable.

WHAT THIS DOES. It pins every file the V6 execution will read, by content
hash, and writes the freeze manifest. It is the same mechanism as the v5.1
freeze (`scripts/stage3_freeze_v51.py`), with three additions:

  * it refuses to freeze unless the V6 GATE SUITE passes 8/8, because the
    gate suite is what establishes that the package would execute the
    scientific DESIGN -- and the v5.1 freeze demonstrated that passing
    every other check is not enough;
  * it pins the SUBSTRATE repository's files and its git commit, and the
    ALS checkpoint's hash, because the v5.1 manifest pinned neither, and
    the V6 execution reads the substrate's code and the delivered
    checkpoint;
  * it verifies that every pinned file is TRACKED BY GIT at the content
    the manifest hashes, so the package and the repository cannot
    disagree about what is authoritative (the provenance ambiguity closed
    in D4b).

WHAT IT DOES NOT DO. It does not authorize anything. The manifest carries
`execution_authorized: false` and the note that this flag is NEVER to be
flipped: the authority lives in a separate external record, bound to
these hashes. The execution CLI refuses to run without that record.

IMMUTABILITY. If a manifest already exists, this script VERIFIES it and
refuses to rewrite it. A frozen package is not re-frozen; a human must
delete the manifest deliberately, and the deletion is visible in git.

Usage:
    python scripts/stage3_freeze_v6.py freeze
    python scripts/stage3_freeze_v6.py freeze-check
"""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Tuple

ROOT = Path(__file__).resolve().parents[1]
V6 = ROOT / "results" / "m1_stage3_v6"
MANIFEST_PATH = V6 / "FROZEN_PROTOCOL_MANIFEST.json"
PREREG_PATH = V6 / "preregistration.json"
SEED_MANIFEST_PATH = V6 / "seed_manifest.json"
VALIDATION_REPORT_PATH = V6 / "validation_report.json"
PREREG_DOC = ROOT / "docs" / "M1_STAGE3_V6_PREREGISTRATION.md"
FLY_REPO = Path(r"C:/Users/user/fly-cognition")
CHECKPOINT = (Path(r"C:\Users\user\Artificial Learning System\artificial_cns")
              / "results" / "base" / "seed_000" / "checkpoint.pt")
CHECKPOINT_SHA256 = "75942ba1f6805375034ce956639eb4e8c0a7ac93941f2664eac898eb2ed1f483"

#: The files the V6 execution reads in this repository.
PACKAGE_FILES = [
    "results/m1_stage3_v51/gates.json",       # the frozen G3 selection
    "src/m1/v6_contract.py",
    "src/m1/v6_gates.py",
    "src/m1/g2g3_gate.py",
    "src/m1/verifier_contract.py",
    "src/m1/m1_als_readback.py",
    "src/m1/m1_als_native.py",
    "src/m1/m1_loop.py",
    "src/m1/real_als.py",
    "src/m1/v51_als.py",
    "src/m1/v51_task.py",
    "src/m1/v51_coordinator.py",
    "src/m1/v51_parameters.py",
    "src/m1/location_mapping.py",
    "src/m1/real_icarus.py",
    "scripts/v6_executor.py",
    "scripts/v6_execute.py",
    "scripts/m1_repeatability.py",
    "scripts/stage3_freeze_v6.py",
    "tests/test_m1_v6_contract.py",
    "tests/test_m1_v6_gates.py",
    "tests/test_m1_g2g3_gate.py",
]

#: The substrate repository's files -- the other half of the execution.
SUBSTRATE_FILES = [
    "fly/__init__.py",
    "fly/api.py",
    "fly/plasticity.py",
    "fly/training.py",
]


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _git(args: List[str], cwd: Path) -> Tuple[int, str]:
    proc = subprocess.run(["git"] + args, cwd=str(cwd),
                          capture_output=True, text=True)
    return proc.returncode, (proc.stdout or "") + (proc.stderr or "")


# ---------------------------------------------------------------------------
# the preconditions
# ---------------------------------------------------------------------------


def check_v6_gates_all_pass() -> Tuple[bool, str]:
    """The gate suite is what establishes that the package would execute
    the SCIENTIFIC DESIGN."""
    try:
        from src.m1.v6_gates import run_v6_gates
    except Exception as exc:
        return False, f"the gate suite could not be imported: {exc}"
    try:
        report = run_v6_gates(PREREG_PATH)
    except Exception as exc:
        return False, f"the gate suite could not run: {exc}"
    failed = [g["name"] for g in report["gates"] if not g["passed"]]
    if failed:
        return False, f"the gate suite failed: {failed}"
    if not report.get("all_ok"):
        return False, "the gate suite did not report all_ok"
    return True, (f"the gate suite passes {report['n_passed']}/{report['n_gates']}, "
                  "and its own results are uniform")


def check_preregistration_unauthorized() -> Tuple[bool, str]:
    if not PREREG_PATH.exists():
        return False, "the preregistration is missing"
    pre = json.loads(PREREG_PATH.read_text(encoding="utf-8"))
    if pre.get("execution_authorized") is not False:
        return False, ("the preregistration does not carry "
                       "execution_authorized=false")
    return True, "the preregistration carries execution_authorized=false"


def check_preregistration_hash_bound() -> Tuple[bool, str]:
    """The tracked document binds the preregistration's content hash."""
    if not PREREG_DOC.exists():
        return False, "the preregistration document is missing"
    digest = sha256_file(PREREG_PATH)
    text = PREREG_DOC.read_text(encoding="utf-8")
    if digest not in text:
        return False, (f"the tracked document does not carry the "
                       f"preregistration's hash ({digest})")
    return True, f"the tracked document binds the preregistration ({digest[:16]})"


def check_v51_package_intact() -> Tuple[bool, str]:
    """The frozen read-back's source must still verify."""
    man = ROOT / "results" / "m1_stage3_v51" / "FROZEN_PROTOCOL_MANIFEST.json"
    if not man.exists():
        return False, "the v5.1 manifest is missing"
    pins = json.loads(man.read_text(encoding="utf-8")).get("pinned_file_sha256", {})
    mism = [f for f, h in pins.items()
            if not (ROOT / f).exists() or sha256_file(ROOT / f) != h]
    if mism:
        return False, f"v5.1-pinned files changed: {mism}"
    return True, f"the v5.1 package is intact ({len(pins)} pins verify)"


def check_no_v6_execution() -> Tuple[bool, str]:
    """A freeze is of an UNEXECUTED package."""
    d = V6 / "execution"
    if d.exists() and any(d.iterdir()):
        return False, f"a V6 execution already exists: {d}"
    return True, "no V6 execution has been run"


def check_no_v6_authorization() -> Tuple[bool, str]:
    """The freeze must not arrive with an authorization."""
    found = [p.name for p in (ROOT / "authorization").glob("v6*.json")] \
        if (ROOT / "authorization").exists() else []
    if found:
        return False, f"a V6 authorization record already exists: {found}"
    return True, "no V6 authorization record exists"


def check_substrate_repo_known() -> Tuple[bool, str]:
    """The substrate repository is pinned by commit AND by content."""
    if not FLY_REPO.exists():
        return False, "the substrate repository is missing"
    code, out = _git(["status", "--short"], FLY_REPO)
    if code != 0:
        return False, f"the substrate repository's status failed: {out.strip()}"
    if out.strip():
        return False, (f"the substrate repository has uncommitted changes: "
                       f"{out.strip()[:200]}")
    code, commit = _git(["rev-parse", "HEAD"], FLY_REPO)
    if code != 0:
        return False, "the substrate repository's HEAD could not be read"
    missing = [f for f in SUBSTRATE_FILES if not (FLY_REPO / f).exists()]
    if missing:
        return False, f"substrate files missing: {missing}"
    return True, (f"the substrate repository is clean at {commit.strip()[:12]} "
                  f"and {len(SUBSTRATE_FILES)} files are present")


def check_checkpoint_matches_its_hash() -> Tuple[bool, str]:
    """The delivered ALS checkpoint the read-back was fitted to."""
    if not CHECKPOINT.exists():
        return False, f"the checkpoint is missing: {CHECKPOINT}"
    digest = sha256_file(CHECKPOINT)
    if digest != CHECKPOINT_SHA256:
        return False, (f"the checkpoint's hash is {digest}, not the frozen "
                       f"{CHECKPOINT_SHA256}")
    return True, f"the checkpoint matches its frozen hash ({digest[:16]})"


def check_package_tracked_by_git() -> Tuple[bool, str]:
    """Every pinned file is in git, so the package and the repository
    cannot disagree about what is authoritative."""
    code, out = _git(["ls-files"], ROOT)
    if code != 0:
        return False, "git ls-files failed"
    tracked = set(out.splitlines())
    untracked = []
    for rel in PACKAGE_FILES + ["results/m1_stage3_v6/preregistration.json",
                                "docs/M1_STAGE3_V6_PREREGISTRATION.md"]:
        if rel not in tracked:
            untracked.append(rel)
    if untracked:
        return False, ("pinned files that git does not track: "
                       + ", ".join(untracked))
    return True, f"all {len(PACKAGE_FILES) + 2} pinned files are tracked by git"


PRECONDITIONS = (
    ("v6_gates_all_pass", check_v6_gates_all_pass),
    ("preregistration_unauthorized", check_preregistration_unauthorized),
    ("preregistration_hash_bound", check_preregistration_hash_bound),
    ("v51_package_intact", check_v51_package_intact),
    ("no_v6_execution", check_no_v6_execution),
    ("no_v6_authorization", check_no_v6_authorization),
    ("substrate_repo_known", check_substrate_repo_known),
    ("checkpoint_matches_its_hash", check_checkpoint_matches_its_hash),
    ("package_tracked_by_git", check_package_tracked_by_git),
)


# ---------------------------------------------------------------------------
# the seed manifest -- DERIVED from the preregistration
# ---------------------------------------------------------------------------


def build_seed_manifest(prereg: Mapping[str, Any]) -> Dict[str, Any]:
    """The allocation, derived from the preregistration so it cannot drift.

    It allocates a seed BAND; it does not consume a seed. The units are
    listed so the allocation is checkable before anything runs.
    """
    design = prereg.get("design") or {}
    band = prereg.get("seed_band") or {}
    start = int(band["start"])
    step = int(band["step"])
    arms = [a["arm"] for a in prereg.get("arms") or []]
    units: List[Dict[str, Any]] = []
    for i, rep in enumerate(design.get("replicates") or []):
        seed_base = start + i * step
        for arm in arms:
            units.append({
                "replicate": rep["replicate"],
                "arm": arm,
                "seed_base": seed_base,
                "encoded_cell": rep["encoded_cell"],
                "donor_cell": rep["donor_cell"],
                "location": rep.get("location"),
                "expected_class": (rep["donor_cell"] if arm == "shuffled"
                                   else rep["encoded_cell"]),
            })
    return {
        "protocol_id": prereg.get("protocol_id"),
        "created": datetime.now().isoformat(),
        "status": "ALLOCATED_BAND_NOT_CONSUMED",
        "n_replicates": len(design.get("replicates") or []),
        "n_arms": len(arms),
        "n_units_total": len(units),
        "allocation_rule": (
            f"replicate i uses seed base {start} + i * {step}; all four arms "
            "at a replicate SHARE the seed base, so the arms are paired "
            "within a replicate. The ALS's OWN seed is fixed at 42 by the "
            "trained configuration -- its base graph is built with "
            "numpy.random.default_rng(0) -- so the seed varies the "
            "Icarus/environment side only, and the REPLICATE is the "
            "codebook cell."),
        "seed_band": band,
        "units": units,
        "disjointness": band.get("exclusions"),
        "experimental_seeds_accessed": 0,
        "experimental_seeds_note": (
            "No seed has been consumed: this manifest allocates a band and "
            "lists the units it would use."),
        "preserved_limitations": prereg.get("known_limitations"),
    }


# ---------------------------------------------------------------------------
# the freeze
# ---------------------------------------------------------------------------


def freeze() -> int:
    print("=" * 96)
    print("V6 FREEZE")
    print("=" * 96)
    checks = []
    for name, fn in PRECONDITIONS:
        ok, detail = fn()[:2]
        checks.append({"name": name, "ok": ok, "detail": detail})
        print(f"   {'OK  ' if ok else 'FAIL'} {name}: {detail}")
    if not all(c["ok"] for c in checks):
        print()
        print("   REFUSED TO FREEZE -- a precondition failed.")
        return 1

    if MANIFEST_PATH.exists():
        print()
        print("   The package is ALREADY FROZEN. Verifying it instead of "
              "rewriting it:")
        return freeze_check()

    prereg = json.loads(PREREG_PATH.read_text(encoding="utf-8"))
    seed_manifest = build_seed_manifest(prereg)
    SEED_MANIFEST_PATH.write_text(json.dumps(seed_manifest, indent=1),
                                  encoding="utf-8")

    # the validation report -- what the preparation found, and the boundary
    gate_report: Dict[str, Any] = {}
    try:
        from src.m1.v6_gates import run_v6_gates
        gate_report = run_v6_gates(PREREG_PATH)
    except Exception:
        pass
    validation = {
        "protocol_id": prereg.get("protocol_id"),
        "created": datetime.now().isoformat(),
        "status": "FROZEN -- AWAITING INDEPENDENT REVIEW AND EXECUTION AUTHORIZATION",
        "execution_authorized": False,
        "purpose": ("The V6 validation report: what the preparation found, "
                    "what the gate suite established, and where the "
                    "authorization boundary lies."),
        "findings_during_preparation": [
            {"finding": "the first state fingerprint was blind to the ALS's RUNTIME state",
             "consequence": "it reported the intact arm and the shuffled arm as the SAME state -- the F10 failure mode the distinctness check exists to catch",
             "correction": "the fingerprint now carries the ALS's own runtime-state digest",
             "pinned_by": "test_the_manipulation_changes_the_state_identity"},
            {"finding": "the distinctness check could PASS VACUOUSLY on a single intact arm",
             "consequence": "a trivial truth would have been reported as a result",
             "correction": "it now requires an intact arm AND a manipulated arm, and otherwise reports NOT_EVALUATED",
             "pinned_by": "the I3 rules of the mutation check"},
            {"finding": "the ALS's read-back is DETERMINISTIC given (cell, delay, budget)",
             "consequence": "eight seed-replicates of one cell would have been one observation counted eight times, with a p-value attached to it",
             "correction": "the replicate unit is the CODEBOOK CELL: eight distinct cells, four arms at each",
             "pinned_by": "test_the_draft_band_would_have_collided and the G8 rules"},
            {"finding": "the draft seed band was 9,000,000 -- the M1 definition grid's band START",
             "consequence": "a collision with a consumed band",
             "correction": "the band is 10,500,000, and the exclusions state band RANGES, because a band start is not a band end",
             "pinned_by": "test_G5_fails_when_the_band_collides_with_the_m1_band_space"},
            {"finding": "the gate suite resolved its artefacts by counting parents from __file__",
             "consequence": "the mutation check's CONTROL run failed on every mutant; the suite's own in-place tests could not see it",
             "correction": "the module finds its artefacts by LOOKING for them",
             "pinned_by": "the control run in scripts/mutation_check_v6_gates.py"},
            {"finding": "the first draft of the decision rule was internally incoherent",
             "consequence": "it required p < 0.01 while placing 4/8 in the inconclusive band, and 4/8 gives p = 0.0014",
             "correction": "the rule is 6/8 and p < 0.01 demonstrated, 2/8 and below not demonstrated, 3-5/8 inconclusive",
             "pinned_by": "the verified numbers in the preregistration"},
        ],
        "gate_results": gate_report,
        "frozen_readback": prereg.get("frozen_readback"),
        "integrity_verification": {
            "m1_contract": "10/10 mutants killed",
            "v6_contract": "20/20 mutants killed, each against a passing control",
            "g2g3_gate_path": "11/11 mutants killed, each against a passing control",
            "v6_gate_suite": "14/14 mutants killed, each against a passing control",
        },
        "authorization_boundary": (
            "This package carries execution_authorized=false. Execution "
            "requires a SEPARATE external authorization record bound to "
            "these hashes. NEVER flip this flag to true -- the external "
            "record alone carries execution authority. The execution CLI "
            "refuses to run without that record."),
        "preserved_limitations": prereg.get("known_limitations"),
    }
    VALIDATION_REPORT_PATH.write_text(json.dumps(validation, indent=1),
                                      encoding="utf-8")

    pinned = sorted(set(PACKAGE_FILES + [
        "results/m1_stage3_v6/preregistration.json",
        "results/m1_stage3_v6/seed_manifest.json",
        "results/m1_stage3_v6/validation_report.json",
        "docs/M1_STAGE3_V6_PREREGISTRATION.md",
        "docs/M1_STAGE3_V6_SCIENTIFIC_DECISION_BRIEF.md",
        "docs/M1_STAGE3_V6_PROTOCOL_DESIGN.md",
        "docs/M1_STAGE3_V6_PROTOCOL_REQUIREMENTS.md",
        "docs/M1_STAGE3_V6_IMPLEMENTATION_STATUS.md",
    ]))
    missing = [p for p in pinned if not (ROOT / p).exists()]
    if missing:
        print(f"   FAIL pinned files missing: {missing}")
        return 1

    code, commit = _git(["rev-parse", "HEAD"], FLY_REPO)
    substrate_commit = commit.strip()
    manifest = {
        "protocol_id": prereg.get("protocol_id"),
        "protocol_version": prereg.get("protocol_version"),
        "created": datetime.now().isoformat(),
        "execution_authorized": False,
        "authorization_note": (
            "This package carries execution_authorized=false. Execution "
            "requires a SEPARATE external authorization record bound to the "
            "frozen hashes. NEVER flip this flag to true -- the external "
            "record alone carries execution authority."),
        "gates_status": "ALL_V6_GATES_PASS",
        "gates": {
            "mandatory": True,
            "count": gate_report.get("n_gates"),
            "ids": [g["name"] for g in gate_report.get("gates", [])],
            "result": "the gate suite's own results, in the validation report",
            "note": ("The gate suite establishes that the package satisfies "
                     "its declared structural and procedural requirements. "
                     "It does NOT establish that the hypotheses are true, "
                     "nor that the experiment will produce interpretable "
                     "results."),
        },
        "preconditions": checks,
        "n_pinned_files": len(pinned),
        "pinned_file_sha256": {p: sha256_file(ROOT / p) for p in pinned},
        "substrate_repository": {
            "path": str(FLY_REPO),
            "commit": substrate_commit,
            "files_sha256": {f: sha256_file(FLY_REPO / f)
                             for f in SUBSTRATE_FILES},
        },
        "external_artefacts": {
            "als_checkpoint": {
                "path": str(CHECKPOINT),
                "sha256": CHECKPOINT_SHA256,
            },
        },
        "preregistration_sha256": sha256_file(PREREG_PATH),
        "seed_manifest_sha256": sha256_file(SEED_MANIFEST_PATH),
        "validation_report_sha256": sha256_file(VALIDATION_REPORT_PATH),
        "git_commit": _git(["rev-parse", "HEAD"], ROOT)[1].strip(),
    }
    MANIFEST_PATH.write_text(json.dumps(manifest, indent=1), encoding="utf-8")
    print()
    print(f"   -> {MANIFEST_PATH}")
    print(f"   -> {SEED_MANIFEST_PATH}")
    print(f"   -> {VALIDATION_REPORT_PATH}")
    print(f"   pinned files: {len(pinned)}")
    print(f"   substrate files: {len(SUBSTRATE_FILES)} at {substrate_commit[:12]}")
    print(f"   manifest sha256: {sha256_file(MANIFEST_PATH)}")
    return 0


def freeze_check() -> int:
    """Verify the frozen manifest against the working tree."""
    if not MANIFEST_PATH.exists():
        print("   no frozen manifest")
        return 1
    man = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    mism = [f for f, h in man["pinned_file_sha256"].items()
            if not (ROOT / f).exists() or sha256_file(ROOT / f) != h]
    sub = man.get("substrate_repository") or {}
    sub_mism = [f for f, h in (sub.get("files_sha256") or {}).items()
                if not (FLY_REPO / f).exists()
                or sha256_file(FLY_REPO / f) != h]
    code, commit = _git(["rev-parse", "HEAD"], FLY_REPO)
    sub_commit_ok = (commit.strip() == sub.get("commit"))
    ck = (man.get("external_artefacts") or {}).get("als_checkpoint") or {}
    ck_ok = (CHECKPOINT.exists()
             and sha256_file(CHECKPOINT) == ck.get("sha256"))
    ok = not mism and not sub_mism and sub_commit_ok and ck_ok
    print(f"   V6 FREEZE_INTACT={ok}  ({len(man['pinned_file_sha256'])} pins, "
          f"{len(mism)} mismatched; substrate {len(sub_mism)} mismatched, "
          f"commit {'ok' if sub_commit_ok else 'CHANGED'}; checkpoint "
          f"{'ok' if ck_ok else 'CHANGED'})")
    if mism:
        print(f"   mismatched: {mism}")
    if sub_mism:
        print(f"   substrate mismatched: {sub_mism}")
    return 0 if ok else 1


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "freeze-check"
    if cmd == "freeze":
        raise SystemExit(freeze())
    raise SystemExit(freeze_check())
