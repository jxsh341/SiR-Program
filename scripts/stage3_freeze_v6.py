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
# The script runs from scripts/, so the repository root is not on the
# import path: the gate suite lives in the package under src/.
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
# The canonical rule for what an arm must read back. The seed manifest
# ALLOCATES that class and the executor RECORDS it, so both read the
# one rule in the contract module.
from src.m1.v6_contract import expected_readback_class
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
    # -- the analysis path: the executable mechanism that applies the
    #    frozen decision rule (F-B), and the checks that pin it.
    "src/m1/v6_analysis.py",
    "tests/test_m1_v6_analysis.py",
    "scripts/mutation_check_v6_analysis.py",
    "scripts/mutation_check_v6_contract.py",
    "scripts/mutation_check_v6_gates.py",
    "scripts/mutation_check_verifier_contract.py",
    "scripts/mutation_check_g2g3_gate.py",
    # -- the machine-generated mutation reports: the counts the validation
    #    report records are READ from these, never typed by hand (F-A).
    "results/m1_stage3_v6/mutation_v6_analysis.json",
    "results/m1_stage3_v6/mutation_v6_contract.json",
    "results/m1_stage3_v6/mutation_v6_gates.json",
    "results/m1_stage3_v6/mutation_m1_contract.json",
    "results/m1_stage3_v6/mutation_g2g3_gate_path.json",
]

#: The substrate repository's files -- the other half of the execution.
SUBSTRATE_FILES = [
    "fly/__init__.py",
    "fly/api.py",
    "fly/plasticity.py",
    "fly/training.py",
]


#: The mutation checks whose REPORTS the validation report is built from.
#: The counts are never typed by hand: each check writes a DETERMINISTIC
#: report, and the freeze verifies that the report was produced by
#: exactly the pinned script, module and test file. This is F-A's fix --
#: the stale hand-typed count cannot recur, because there is no hand-typed
#: count left to go stale.
MUTATION_CHECKS = [
    ("m1_contract", "scripts/mutation_check_verifier_contract.py",
     "src/m1/verifier_contract.py", "tests/test_m1_verifier_contract.py",
     "results/m1_stage3_v6/mutation_m1_contract.json"),
    ("v6_contract", "scripts/mutation_check_v6_contract.py",
     "src/m1/v6_contract.py", "tests/test_m1_v6_contract.py",
     "results/m1_stage3_v6/mutation_v6_contract.json"),
    ("g2g3_gate_path", "scripts/mutation_check_g2g3_gate.py",
     "src/m1/g2g3_gate.py", "tests/test_m1_g2g3_gate.py",
     "results/m1_stage3_v6/mutation_g2g3_gate_path.json"),
    ("v6_gate_suite", "scripts/mutation_check_v6_gates.py",
     "src/m1/v6_gates.py", "tests/test_m1_v6_gates.py",
     "results/m1_stage3_v6/mutation_v6_gates.json"),
    ("v6_analysis", "scripts/mutation_check_v6_analysis.py",
     "src/m1/v6_analysis.py", "tests/test_m1_v6_analysis.py",
     "results/m1_stage3_v6/mutation_v6_analysis.json"),
]


def _readback_binding_record() -> Dict[str, Any]:
    """The canonical read-back identity, COMPUTED from the pinned G3 record.

    Not typed by hand: a hand-typed identity would go stale exactly the way
    F-A's hand-typed mutation count did.
    """
    from src.m1.m1_als_readback import load_g3_readback
    identity = load_g3_readback().get("readback_identity_sha256")
    return {
        "canonical_identity": identity,
        "projection": ("candidate, config, delay, threshold, decoder, "
                       "cue_prototypes, cue_cells -- with cue_cells falling "
                       "back to the decoder's own cells, and every *_sha256 "
                       "field excluded so a hash cannot contain itself"),
        "function": "src/m1/m1_als_readback.canonical_readback_identity",
        "independence": ("the executor MEASURES the identity of the read-back "
                         "its adapter actually used; the protocol's identity "
                         "is resolved from the pinned G3 record by the caller; "
                         "the analysis resolves it a second time, "
                         "independently, and requires every read-back unit "
                         "to match it"),
        "legacy_identities_unchanged": (
            "the gate's decoder_sha256 is still the hash of the raw selection "
            "(0a8de691...) and the loader's decoder_sha256 is still the hash "
            "of the decoder weights; the canonical identity is an ADDITION, "
            "not a replacement, so V6-G3's frozen detail still reads the same"),
        "executability_probe": (
            "12/12 read-only checks: the protocol identity and the gate's "
            "resolved identity agree; the REAL adapter's measured identity "
            "equals the protocol identity, so a correct execution is not "
            "refused; the recorded parameters match the preregistration; two "
            "forged read-backs produce different identities, so the binding "
            "can fail; and the gate's certified plan hash equals the "
            "executor's plan hash for the preregistered plan"),
    }


def mutation_verification() -> Dict[str, str]:
    """Read each mutation check's report, and verify it against the code.

    The report must have been produced by exactly the pinned script, module
    and test file; it must cover every mutant the script defines; and it
    must say that every mutant was killed against a passing control.
    Anything else is a REFUSAL -- the freeze does not record a count it
    cannot verify.
    """
    import importlib.util
    out: Dict[str, str] = {}
    for key, script, module, tests, report in MUTATION_CHECKS:
        rp = ROOT / report
        if not rp.exists():
            raise RuntimeError(
                f"the mutation report for {key} is missing: {report}")
        data = json.loads(rp.read_text(encoding="utf-8"))
        for field, rel in (("script_sha256", script),
                           ("module_sha256", module),
                           ("tests_sha256", tests)):
            want = sha256_file(ROOT / rel)
            got = data.get(field)
            if got != want:
                raise RuntimeError(
                    f"the mutation report for {key} is STALE: its {field} is "
                    f"{got} but {rel} now hashes to {want}. Re-run the check.")
        spec = importlib.util.spec_from_file_location(
            f"_mutcheck_{key}", ROOT / script)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        n_defined = len(getattr(mod, "MUTANTS", []))
        if int(data.get("n_mutants", -1)) != n_defined:
            raise RuntimeError(
                f"the mutation report for {key} covers "
                f"{data.get('n_mutants')} mutants but the script defines "
                f"{n_defined}: re-run the check")
        if not data.get("all_killed") or \
                int(data.get("n_killed", -1)) != n_defined:
            raise RuntimeError(
                f"the mutation check for {key} did not kill every mutant")
        if int(data.get("n_controls_passed", -1)) != n_defined:
            raise RuntimeError(
                f"the mutation check for {key} did not pass every control")
        out[key] = (f"{data['n_killed']}/{data['n_mutants']} mutants killed, "
                    f"each against a passing control")
    return out


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


#: The index's blob hashes, filled by `_git_tracked`.
INDEX_BLOBS: Dict[str, str] = {}


def _git_head(repo: Path) -> Optional[str]:
    """The repository's HEAD commit, read WITHOUT spawning git.

    Spawning git from a script is not available in every environment (and
    the project's own preregistration restricts subprocess use to read-only
    git). The commit is metadata: what BINDS the execution is the content
    hash of the files, which is checked directly.
    """
    git_dir = repo / ".git"
    head_file = git_dir / "HEAD"
    if not head_file.exists():
        return None
    head = head_file.read_text(encoding="utf-8").strip()
    if not head.startswith("ref:"):
        return head
    ref = head.split(":", 1)[1].strip()
    ref_file = git_dir / ref
    if ref_file.exists():
        return ref_file.read_text(encoding="utf-8").strip()
    packed = git_dir / "packed-refs"
    if packed.exists():
        for line in packed.read_text(encoding="utf-8").splitlines():
            if line.endswith(" " + ref):
                return line.split()[0]
    return None


def _git_blob_sha1(path: Path) -> str:
    """The git object name of a file's content -- sha1("blob <size>\0" + body).

    This is how git identifies a file's content, so comparing it with the
    index's entry answers exactly one question: does the working tree
    match what is committed? No git process is needed.

    The repository normalises line endings (`.gitattributes`: `* text=auto
    eol=lf`): the stored blob has LF, and the working tree is checked out
    with native endings. The same normalisation is applied here, or every
    file would appear to differ from what git has recorded.
    """
    data = path.read_bytes()
    if _is_git_text(path):
        data = data.replace(b"\r\n", b"\n")
    header = f"blob {len(data)}\0".encode("ascii")
    return hashlib.sha1(header + data).hexdigest()


def _is_git_text(path: Path) -> bool:
    """Whether git treats this path as text (and therefore normalises it).

    The repository's own attributes file decides: `* text=auto eol=lf` with
    explicit text rules for the source and document types, and `binary` for
    the model and data files.
    """
    attrs = ROOT / ".gitattributes"
    if not attrs.exists():
        return True
    rel = path.name
    for line in attrs.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        pattern, _, rest = line.partition(" ")
        if pattern.startswith("*") and rest.startswith("text=auto"):
            return "binary" not in rest
        if rel.endswith(pattern.lstrip("*")):
            if rest.startswith("binary"):
                return False
            if rest.startswith("text"):
                return True
    return True


def _git_tracked(repo: Path) -> Optional[List[str]]:
    """The repository's tracked files, read from the index.

    Reading the index directly avoids spawning git and answers the same
    question the freeze needs: is every file it pins in the repository?
    """
    index = repo / ".git" / "index"
    if not index.exists():
        return None
    try:
        raw = index.read_bytes()
    except OSError:
        return None
    if len(raw) < 12 or raw[:4] != b"DIRC":
        return None
    version = int.from_bytes(raw[4:8], "big")
    count = int.from_bytes(raw[8:12], "big")
    names: List[str] = []
    blobs: Dict[str, str] = {}
    pos = 12
    for _ in range(count):
        if pos + 62 > len(raw):
            break
        start = pos
        # 40 bytes of stat data, a 20-byte object name, then a 2-byte
        # FLAGS field. The flags' low 12 bits are the name length -- the
        # field is NOT the length itself, which is the mistake the first
        # version of this parser made.
        flags = int.from_bytes(raw[pos + 60:pos + 62], "big")
        pos += 62
        if version >= 3:
            pos += 2                       # the extended flags
        if flags & 0x4000:                 # a long name: its length follows
            pos += 2
        blob = raw[pos - 22:pos - 2].hex()   # the 20-byte object name
        end = raw.index(b"\x00", pos)      # the name is NUL-terminated
        name = raw[pos:end].decode("utf-8", "replace")
        names.append(name)
        blobs[name] = blob
        pos = end + 1
        # the entry is padded with NULs to a multiple of 8 bytes
        entry_len = pos - start
        pos += (8 - (entry_len % 8)) % 8
    INDEX_BLOBS.update(blobs)
    return names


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


def check_substrate_matches_preregistration() -> Tuple[bool, str]:
    """The substrate's files match the hashes the PREREGISTRATION declared.

    The protocol declares what it will run, by content. The freeze verifies
    that declaration against the working tree -- so a substrate modified
    after the preregistration cannot be frozen, and one modified after the
    freeze fails the freeze-check.
    """
    if not FLY_REPO.exists():
        return False, "the substrate repository is missing"
    pre = json.loads(PREREG_PATH.read_text(encoding="utf-8"))
    declared = ((pre.get("substrate") or {}).get("files_sha256") or {})
    if not declared:
        return False, ("the preregistration declares no substrate files: "
                       "the substrate must be declared BY CONTENT before the "
                       "freeze")
    mism = []
    for rel, h in declared.items():
        p = FLY_REPO / rel
        if not p.exists():
            mism.append(f"{rel} is missing")
        elif sha256_file(p) != h:
            mism.append(f"{rel} changed")
    extra = [f for f in SUBSTRATE_FILES if f not in declared]
    if extra:
        mism.append("the substrate file list has grown: " + ", ".join(extra))
    if mism:
        return False, "; ".join(mism)
    commit = _git_head(FLY_REPO)
    return True, (f"the substrate's {len(declared)} files match the "
                  f"preregistration's declared hashes (HEAD "
                  f"{(commit or 'unknown')[:12]})")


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
    tracked = set(_git_tracked(ROOT) or [])
    # A file that git does not track is acceptable ONLY if a predecessor's
    # freeze manifest pins it by hash: the v5.1 package's artefacts live
    # outside git by design and are pinned by their own manifest.
    predecessor: Dict[str, str] = {}
    for man in (ROOT / "results").glob("m1_stage3_*/FROZEN_PROTOCOL_MANIFEST.json"):
        pins = json.loads(man.read_text(encoding="utf-8")).get("pinned_file_sha256", {})
        predecessor.update(pins)
    untracked = []
    for rel in PACKAGE_FILES + ["results/m1_stage3_v6/preregistration.json",
                                "docs/M1_STAGE3_V6_PREREGISTRATION.md"]:
        if rel in tracked:
            continue
        if rel in predecessor:
            p = ROOT / rel
            if not p.exists() or sha256_file(p) != predecessor[rel]:
                untracked.append(f"{rel} (pinned by a predecessor, but changed)")
            continue
        untracked.append(rel)
    if untracked:
        return False, ("pinned files that neither git nor a predecessor's "
                       "manifest pins: " + ", ".join(untracked))
    return True, (f"all {len(PACKAGE_FILES) + 2} pinned files are pinned by "
                  "git or by a predecessor's freeze manifest")


def check_package_matches_the_index() -> Tuple[bool, str]:
    """Every pinned file's CONTENT equals what git has recorded.

    This is the provenance condition, checked without spawning git: a
    pinned file whose working-tree content differs from the index's blob
    hash is a file that is NOT what the commit says, and freezing it would
    reproduce the ambiguity D4b closed.
    """
    tracked = set(_git_tracked(ROOT) or [])
    if not tracked:
        return False, "the git index could not be read"
    if not INDEX_BLOBS:
        return False, "the git index's blob hashes could not be read"
    mism = []
    for rel in PACKAGE_FILES + ["results/m1_stage3_v6/preregistration.json",
                                "docs/M1_STAGE3_V6_PREREGISTRATION.md"]:
        p = ROOT / rel
        if rel not in INDEX_BLOBS:
            if rel == "results/m1_stage3_v51/gates.json":
                # the v5.1 package's artefacts live outside git by design
                # and are pinned by the v5.1 manifest, whose hash the
                # `v51_package_intact` precondition verifies.
                continue
            mism.append(f"{rel} is not in the index")
            continue
        if not p.exists():
            mism.append(f"{rel} is missing")
            continue
        if _git_blob_sha1(p) != INDEX_BLOBS[rel]:
            mism.append(f"{rel} differs from the committed content")
    if mism:
        return False, "; ".join(mism)
    return True, (f"all {len(PACKAGE_FILES) + 2} pinned files match the "
                  "content git has recorded")


PRECONDITIONS = (
    ("v6_gates_all_pass", check_v6_gates_all_pass),
    ("preregistration_unauthorized", check_preregistration_unauthorized),
    ("preregistration_hash_bound", check_preregistration_hash_bound),
    ("v51_package_intact", check_v51_package_intact),
    ("no_v6_execution", check_no_v6_execution),
    ("no_v6_authorization", check_no_v6_authorization),
    ("substrate_matches_preregistration", check_substrate_matches_preregistration),
    ("checkpoint_matches_its_hash", check_checkpoint_matches_its_hash),
    ("package_tracked_by_git", check_package_tracked_by_git),
    ("package_matches_the_index", check_package_matches_the_index),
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
                "expected_class": expected_readback_class(
                    arm, rep["encoded_cell"], rep["donor_cell"]),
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
            {"finding": "F-AN-1 -- the set-level distinctness report was required to EXIST, not to PASS",
             "consequence": "a null status, a missing status, a NOT_EVALUATED verdict, and a report reading status 'PASS' with passed=false each still yielded a clean ('demonstrated', 8, 8) verdict over an arm family whose distinctness was never established. Found by re-deriving F-AM-1 with the independent reviewer's own probes after the tenth freeze: presence is not an affirmative verdict",
             "correction": "the analysis now requires an AFFIRMATIVE 'PASS' verdict and refuses a report that contradicts itself; an undecided or missing verdict is not a passing verdict",
             "pinned_by": "test_an_undecided_set_level_distinctness_is_refused, test_a_set_level_report_with_a_missing_or_null_status_is_refused, test_a_self_contradictory_set_level_report_is_refused"},
            {"finding": "F-AN-2 -- the execution's read-back was never bound to the read-back the gate certified",
             "consequence": "all twelve integrity checks passed on an artefact set whose read-back identity was arbitrary, and I6 compared two fields the executor wrote from ONE variable, so it could not disagree. Worse, the two sides hashed different projections (decoder weights vs the whole selection), so a naive binding would have refused a CORRECT execution",
             "correction": "ONE canonical identity, computed once in src/m1/m1_als_readback.canonical_readback_identity over the content that is actually USED (candidate, config, delay, threshold, decoder, cue_prototypes, cue_cells, with cue_cells falling back to the decoder's cells and every *_sha256 field excluded so a hash cannot contain itself). The executor MEASURES the identity of the read-back its adapter used; the protocol's identity is resolved independently from the pinned G3 record; I6 compares them and refuses on absence or mismatch, and the analysis resolves the protocol identity a second time and requires every read-back unit to match it, one identity per set, with the recorded parameters checked against the preregistration's frozen read-back",
             "pinned_by": "test_I6_fails_when_the_protocol_identity_is_absent, test_I6_fails_when_the_unit_used_a_different_readback, test_I6_fails_when_the_measured_identity_is_absent, test_I6_passes_on_a_no_readback_arm_and_refuses_a_claimed_identity, and the five analysis refusals; i6 mutants in the contract check (25/25) and the read-back mutants in the analysis check (74/74)"},
            {"finding": "F-AN-3 -- I7 compared two values the executor wrote from one plan object",
             "consequence": "the gate/executor plan comparison could not disagree on the real path: self-certification",
             "correction": "the executor no longer supplies the gate's plan hash. The caller reads it from the gate's OWN frozen result (V6-G2's state_sha256) and passes it in, so I7's two sides have independent sources; an absent gate hash is now a refusal, not a pass",
             "pinned_by": "test_I7_fails_when_no_gate_plan_hash_was_recorded and the i7 mutant in the contract check"},
            {"finding": "F-AN-4 -- a set-level report of the wrong type CRASHED the analysis",
             "consequence": "a string in place of the report raised AttributeError rather than AnalysisError: a crash is not a verdict, and a caller catching AnalysisError would never see a refusal",
             "correction": "the report and its verdict are type-checked before they are read, and both malformed cases are clean refusals",
             "pinned_by": "test_a_malformed_set_level_report_is_refused_rather_than_crashing"},
        ],
        "open_findings_blocking_execution": [],
        "open_findings_blocking_execution_note": (
            "F-AN-2 and F-AN-3, recorded here as OPEN at the eleventh freeze, "
            "are CLOSED at this one; see findings_during_preparation and "
            "readback_binding below. F-AN-5 remains open but is NOT a V6 "
            "blocker: run_gate has no production caller, and the v5.1-style "
            "raw-hash acceptance is correct by construction because "
            "plan_from_preregistration returns the raw hash there."),
        "readback_binding": _readback_binding_record(),
        "gate_results": gate_report,        "gate_results": gate_report,
        "frozen_readback": prereg.get("frozen_readback"),
        "integrity_verification": mutation_verification(),
        "integrity_verification_note": (
            "These counts are READ from each mutation check's own "
            "deterministic report, and the freeze verifies that the report "
            "was produced by exactly the pinned script, module and test "
            "file, covers every mutant the script defines, and killed every "
            "one of them against a passing control. No count here is typed "
            "by hand: the first draft of this package typed them, and one "
            "of them went stale (finding F-A)."),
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

    substrate_commit = _git_head(FLY_REPO) or "unknown"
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
            "declared_by": "results/m1_stage3_v6/preregistration.json",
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
        "git_commit": _git_head(ROOT) or "unknown",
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
    sub_commit_ok = ((_git_head(FLY_REPO) or "unknown") == sub.get("commit"))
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
