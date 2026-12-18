"""NEXT-1 capacity-characterisation identity verification and execution bounds.

THIS MODULE ENFORCES THE APPROVED EXECUTION BOUNDARY. It exists because a
bounded authority must be enforced **IN CODE**, not merely described in
documentation.

WHAT THIS MODULE DOES
1. Recomputes every identity the authority binds and compares it against the
   authority's recorded value. A mismatch **INVALIDATES** the authority; it
   never silently updates the expected value.
2. Verifies the authority's expiry, its maximum execution count, its
   permitted worker levels and its output root.
3. Computes the execution plan and refuses any plan that exceeds the
   authority's ceiling **BEFORE** any worker process is created or any task
   is submitted.
4. Verifies the REVISION IDENTITIES themselves, not merely the file digests:
   each bound revision must be a real commit in this repository, part of its
   current history, and the bound file AT that revision must hash to the
   digest the authority recorded. **A MATCHING DIGEST MUST NOT SILENTLY
   SUBSTITUTE FOR A MISMATCHED COMMIT IDENTITY.**
5. Refuses a requested output root that is not EXACTLY the root the authority
   binds, and issues an **EXECUTION PERMIT** that is the only way to reach the
   real workload.

THERE IS NO WAY TO REACH THE REAL WORKLOAD WITHOUT A PERMIT. There is no
`verify_identities` switch, no `--skip-identity-verification` flag and no
other bypass on an execution-capable path. Identity verification, the
output-root binding and the revision bindings are not optional.

IDENTITY DIGEST METHODS (resolved from the recorded preflight values)
- **run-007 dataset**: `sha256sum * | sha256sum` over the ROOT-LEVEL files
  of the snapshot directory. Each line is `<sha256> *<bare-name>` — one
  space then an asterisk — and the names are in C byte order.
- **ALS source**: `find . -type f -print0 | sort -z | xargs -0 sha256sum |
  sha256sum` over the source tree. Each line is `<sha256> *./<path>`.
- **single files** (connectivity matrix, connectivity nodes, ALS base
  checkpoints): the plain SHA-256 of the file content.
- **host identity**: the SHA-256 of the Windows machine product UUID.
- **harness**: the SHA-256 of the harness file content.
- **protocol document**: the SHA-256 of the approved protocol document.

Both tree methods are reimplemented here in pure Python and are verified
against the recorded digests by the non-workload test suite.
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import re
import subprocess
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

SIR = Path(__file__).resolve().parent.parent

#: The approved protocol's fixed bounds. THESE ARE NOT NEGOTIABLE AT
#: RUNTIME: an authority that permits more than this is REFUSED, because
#: the protocol revision it claims to be issued under does not permit it.
THE_APPROVED_MAXIMUM_EXECUTIONS = 21
THE_APPROVED_WORKER_LEVELS: Tuple[int, ...] = (1, 2, 4)
THE_APPROVED_REPETITIONS_PER_LEVEL = 3
THE_AUTHORITY_KIND = "sir-next1-performance-characterisation-authority-v1"
THE_AUTHORITY_SCOPE = "performance-characterisation"

#: THE REPOSITORY-RELATIVE PATHS OF THE TWO BOUND DOCUMENTS. THE REVISION
#: BINDINGS READ THE FILE **AT THE BOUND COMMIT**, NOT FROM THE WORKING
#: TREE, SO A DIGEST THAT MATCHES MUST ALSO BE THE CONTENT OF THAT COMMIT.
THE_PROTOCOL_DOCUMENT_RELATIVE_PATH = (
    "docs/SIR_NEXT1_CAPACITY_CHARACTERISATION_PROTOCOL.md")
THE_HARNESS_RELATIVE_PATH = (
    "scripts/sir_next1_real_capacity_characterisation.py")

#: THE ENFORCEMENT CODE ITSELF. AN AUTHORITY THAT BINDS THE HARNESS BUT NOT
#: THE MODULE THAT ENFORCES THE BOUNDARY WOULD LEAVE THE GATE ITSELF
#: UNBOUND, SO A TAMPERED GATE WOULD GO UNDETECTED.
THE_AUTHORITY_MODULE_RELATIVE_PATH = (
    "scripts/sir_next1_capacity_authority.py")

#: THE RUNTIME ENFORCEMENT MODULE. IT CONTAINS THE AUTOMATIC HARD-STOP
#: MONITOR, THE STAGE PROGRESSION GATE AND THE PERSISTENT SINGLE-USE
#: EXECUTION LEDGER. **IT IS BOUND FOR THE SAME REASON THE AUTHORITY MODULE
#: IS:** A TAMPERED ENFORCEMENT MODULE WOULD MEAN THE LIMITS ARE NOT
#: ACTUALLY ENFORCED, AND THE GATE WOULD NOT DETECT IT.
THE_ENFORCEMENT_MODULE_RELATIVE_PATH = (
    "scripts/sir_next1_capacity_enforcement.py")

#: THE APPROVED-BINDING RECORD. IT NAMES THE EXACT APPROVED PROTOCOL
#: REVISION. IT IS **NOT** ONE OF THE BOUND FILES, SO THE IMPLEMENTATION
#: REVISION IT RESOLVES TO IS NOT SELF-REFERENTIAL: A BINDING RECORD MAY
#: NAME A COMMIT THAT PRECEDES IT. THE AUTHORITY BINDS THIS RECORD'S DIGEST,
#: SO IT CANNOT BE SWAPPED FOR ANOTHER.
THE_APPROVED_BINDING_RELATIVE_PATH = (
    "docs/SIR_NEXT1_CAPACITY_APPROVED_BINDING.json")

#: THE TRUSTED APPROVER PUBLIC KEY. IT IS **PROVISIONED OUTSIDE THE
#: REPOSITORY**, BECAUSE A KEY INSIDE THE REPOSITORY COULD BE REPLACED
#: ALONGSIDE THE RECORD IT IS SUPPOSED TO ANCHOR -- WHICH IS EXACTLY THE
#: DEFECT THE SIGNATURE IS HERE TO CLOSE.
#:
#: THE KEY IS FOUND, IN ORDER, AT:
#:   1. the path in the environment variable
#:      `SIR_NEXT1_APPROVED_BINDING_PUBLIC_KEY`;
#:   2. the path in the identity paths as `approved_binding_public_key`.
#:
#: IF NEITHER IS PRESENT, **THE GATE REFUSES**. THERE IS NO "NO KEY MEANS
#: TRUST EVERYTHING" PATH: AN UNANCHORED APPROVAL IS NOT AN APPROVAL.
THE_APPROVED_BINDING_PUBLIC_KEY_ENVIRONMENT = (
    "SIR_NEXT1_APPROVED_BINDING_PUBLIC_KEY")

#: THE ROOTS THE TRUST ANCHOR MUST NOT LIVE INSIDE. THE ENFORCEMENT MODULE
#: KNOWS WHERE ITS OWN REPOSITORY IS (`SIR`), AND THE GATE IS ALSO TOLD THE
#: REPOSITORY IT IS ENFORCING (`the_paths["repository"]`). BOTH ARE CHECKED,
#: BECAUSE A KEY INSIDE **EITHER** IS ATTACKER-WRITABLE.
THE_APPROVED_BINDING_FORBIDDEN_ROOTS = ("repository",)

#: THE CANONICAL BYTES THAT ARE SIGNED. IT IS THE RECORD **WITHOUT** ITS
#: SIGNATURE FIELD, SERIALISED WITH SORTED KEYS AND NO INSECURE WHITESPACE,
#: SO THE SIGNATURE COVERS THE RECORD'S MEANING AND NOT ITS FORMATTING.
#: THE FIELD IN THE RECORD THAT NAMES THE FINGERPRINT OF THE KEY THAT
#: SIGNED IT. IT IS **SIGNED** (IT IS PART OF THE SIGNED FIELDS) AND IT IS
#: **CHECKED** AGAINST THE PROVISIONED KEY. AN UNCHECKED FINGERPRINT IS
#: DOCUMENTATION THAT LOOKS LIKE EVIDENCE, WHICH IS WORSE THAN NO FINGERPRINT.
THE_APPROVED_BINDING_FINGERPRINT_FIELD = "the_approval_key_fingerprint"

THE_APPROVED_BINDING_SIGNED_FIELDS = (
    "the_approved_protocol_revision",
    "the_approved_protocol_digest",
    "the_approved_implementation_revision",
    THE_APPROVED_BINDING_FINGERPRINT_FIELD,
)

#: The host identity digest method: SHA-256 of the Windows machine product
#: UUID. It is a machine-identity digest, not a personal machine identifier.
THE_UUID_COMMANDS: Tuple[Tuple[str, ...], ...] = (
    ("wmic", "csproduct", "get", "uuid"),
    ("powershell", "-NoProfile", "-Command",
     "(Get-CimInstance Win32_ComputerSystemProduct).UUID"),
)


class AuthorityBoundError(Exception):
    """Raised when an authority does not establish the approved boundary."""


class IdentityMismatchError(Exception):
    """Raised when a bound identity does not match the authority."""


# --------------------------------------------------------------------------
# digests
# --------------------------------------------------------------------------
def the_sha256_file(path: Path) -> str:
    the_digest = hashlib.sha256()
    with open(path, "rb") as the_handle:
        for the_chunk in iter(lambda: the_handle.read(1024 * 1024), b""):
            the_digest.update(the_chunk)
    return the_digest.hexdigest()


def the_sha256_glob_digest(root: Path) -> str:
    """`sha256sum * | sha256sum` over the ROOT-LEVEL files of `root`.

    Each contributing line is `<sha256> *<bare-name>` — one space then an
    asterisk — and the names are ordered in C byte order, which is what the
    shell glob produces.
    """
    the_root = Path(root)
    the_names = sorted(the_path.name for the_path in the_root.iterdir()
                       if the_path.is_file())
    the_text = "".join(
        f"{the_sha256_file(the_root / the_name)} *{the_name}\n"
        for the_name in the_names)
    return hashlib.sha256(the_text.encode("utf-8")).hexdigest()


def the_sha256_find_digest(root: Path) -> str:
    """`find . -type f -print0 | sort -z | xargs -0 sha256sum | sha256sum`.

    Recursive over `root`. Each contributing line is `<sha256> *./<path>`
    where the path is relative to `root` with forward slashes, ordered in C
    byte order.
    """
    the_root = Path(root)
    the_paths = ["./" + the_path.relative_to(the_root).as_posix()
                 for the_path in the_root.rglob("*") if the_path.is_file()]
    the_paths.sort()
    the_text = "".join(
        f"{the_sha256_file(the_root / the_path[2:])} *{the_path}\n"
        for the_path in the_paths)
    return hashlib.sha256(the_text.encode("utf-8")).hexdigest()


def the_machine_uuid() -> str:
    """The Windows machine product UUID, or an empty string if unavailable."""
    for the_command in THE_UUID_COMMANDS:
        try:
            the_result = subprocess.run(
                list(the_command), capture_output=True, text=True, timeout=60)
        except Exception:
            continue
        if the_result.returncode != 0:
            continue
        the_match = re.search(
            r"[0-9A-Fa-f]{8}-(?:[0-9A-Fa-f]{4}-){3}[0-9A-Fa-f]{12}",
            the_result.stdout or "")
        if the_match:
            return the_match.group(0).strip()
    return ""


def the_host_identity_digest() -> str:
    """SHA-256 of the machine product UUID — a machine-identity digest."""
    the_uuid = the_machine_uuid()
    if not the_uuid:
        return ""
    return hashlib.sha256(the_uuid.encode("utf-8")).hexdigest()


#: THE GIT EXECUTABLE CANDIDATES. THE `git` ON `PATH` IS TRIED FIRST, THEN
#: THE KNOWN SYSTEM LOCATIONS. SOME HOSTS SHIP A BUNDLED `git.EXE` THAT
#: SHADOWS THE SYSTEM GIT AND CANNOT BE EXECUTED BY A CHILD PROCESS; THE
#: GATE MUST NOT CONCLUDE "UNAVAILABLE" FOR THAT REASON ALONE.
THE_GIT_CANDIDATES: Tuple[str, ...] = (
    "git",
    r"C:\Program Files\Git\cmd\git.exe",
    r"C:\Program Files\Git\bin\git.exe",
)


def the_git_executable() -> str:
    """The first git executable that actually RUNS on this host."""
    import shutil

    for the_candidate in THE_GIT_CANDIDATES:
        if the_candidate == "git":
            the_found = shutil.which("git")
            if not the_found:
                continue
            the_candidate = the_found
        elif not Path(the_candidate).exists():
            continue
        try:
            the_result = subprocess.run(
                [the_candidate, "--version"],
                capture_output=True, text=True, timeout=60)
        except Exception:
            continue
        if the_result.returncode == 0:
            return the_candidate
    return ""


def the_git_revision(directory: Path) -> str:
    """The HEAD revision of `directory`, or an empty string if unavailable."""
    the_executable = the_git_executable()
    if not the_executable:
        return ""
    try:
        the_result = subprocess.run(
            [the_executable, "-C", str(directory), "rev-parse", "HEAD"],
            capture_output=True, text=True, timeout=120)
        if the_result.returncode == 0:
            return the_result.stdout.strip()
    except Exception:
        pass
    return ""


def the_git_commit_exists(directory: Path, revision: str) -> bool:
    """Does `revision` name a commit that EXISTS in this repository?

    A 40-character hex string that is not a commit is NOT a revision. This is
    what distinguishes a real commit identity from a string that merely looks
    like one.
    """
    the_executable = the_git_executable()
    if not the_executable or not revision:
        return False
    try:
        the_result = subprocess.run(
            [the_executable, "-C", str(directory), "cat-file", "-e",
             f"{revision}^{{commit}}"],
            capture_output=True, text=True, timeout=120)
        return the_result.returncode == 0
    except Exception:
        return False


def the_git_is_ancestor(directory: Path, revision: str,
                         descendant: str = "HEAD") -> bool:
    """Is `revision` an ancestor of `descendant`?

    A revision that is not in the CURRENT history of the repository does not
    describe the code that is running, so it cannot be the bound revision.
    """
    the_executable = the_git_executable()
    if not the_executable:
        return False
    try:
        the_result = subprocess.run(
            [the_executable, "-C", str(directory), "merge-base", "--is-ancestor",
             revision, descendant],
            capture_output=True, text=True, timeout=120)
        return the_result.returncode == 0
    except Exception:
        return False


def the_git_resolve_revision(directory: Path, revision: str) -> Tuple[str, str]:
    """Resolve a short or long revision to the EXACT 40-character commit.

    An ambiguous or unknown revision resolves to an error, never to a guess.
    """
    the_executable = the_git_executable()
    if not the_executable:
        return "", "no working git executable is available"
    if not re.fullmatch(r"[0-9a-f]{7,40}", revision or ""):
        return "", f"{revision!r} is not a hexadecimal commit reference"
    try:
        the_result = subprocess.run(
            [the_executable, "-C", str(directory), "rev-parse",
             "--verify", f"{revision}^{{commit}}"],
            capture_output=True, text=True, timeout=120)
    except Exception as the_error:
        return "", repr(the_error)
    if the_result.returncode != 0:
        the_message = (the_result.stderr or "").strip()
        return "", the_message or f"{revision} does not resolve to a commit"
    the_resolved = the_result.stdout.strip()
    if not re.fullmatch(r"[0-9a-f]{40}", the_resolved):
        return "", f"{revision} did not resolve to an exact commit hash"
    return the_resolved, ""


def the_protocol_pinned_implementation(the_protocol_bytes: bytes,
                                       ) -> Tuple[str, str]:
    """THE APPROVED IMPLEMENTATION REVISION, READ FROM THE PROTOCOL.

    THE PROTOCOL DOCUMENT NAMES THE PINNED IMPLEMENTATION COMMIT. THE GATE
    READS THAT NAME **FROM THE APPROVED PROTOCOL DOCUMENT AT THE APPROVED
    PROTOCOL REVISION** AND REQUIRES THE AUTHORITY TO NAME EXACTLY THAT
    COMMIT. A MATCHING DIGEST AT SOME OTHER ANCESTOR IS NOT ENOUGH.

    EXACTLY ONE PIN MUST BE PRESENT. ZERO OR SEVERAL IS AN ERROR, NEVER A
    GUESS. **REPEATED OCCURRENCES OF THE SAME PIN ARE ALSO AN ERROR**: THE
    RULE IS ONE OCCURRENCE, NOT ONE DISTINCT VALUE.
    """
    the_text = the_protocol_bytes.decode("utf-8", "replace")
    the_matches = re.findall(
        r"pinned to the implementation present at commit\s+`([0-9a-f]{7,40})`",
        the_text, flags=re.IGNORECASE)
    if not the_matches:
        return "", ("the approved protocol document does not name the pinned "
                    "implementation commit")
    if len(the_matches) != 1:
        return "", ("the approved protocol document names "
                    f"{len(the_matches)} pinned implementation commits "
                    f"({sorted(set(the_matches))}); it must name EXACTLY ONE")
    return the_matches[0], ""


def the_git_blob_at_revision(directory: Path, revision: str,
                             relative_path: str) -> Tuple[bytes, str]:
    """The CONTENT of `relative_path` AT `revision`.

    Returns `(the_bytes, the_error)`. This reads the file as it existed in
    that commit, so the digest of this content IS the revision's identity.
    """
    the_executable = the_git_executable()
    if not the_executable:
        return b"", "no working git executable is available"
    try:
        the_result = subprocess.run(
            [the_executable, "-C", str(directory), "show",
             f"{revision}:{relative_path}"],
            capture_output=True, timeout=120)
    except Exception as the_error:
        return b"", repr(the_error)
    if the_result.returncode != 0:
        the_message = the_result.stderr.decode("utf-8", "replace").strip()
        return b"", the_message or (
            f"{relative_path} does not exist at revision {revision}")
    return the_result.stdout, ""


# --------------------------------------------------------------------------
# the execution plan
# --------------------------------------------------------------------------
@dataclass(frozen=True)
class ExecutionPlan:
    """The exact set of workload executions a run WILL perform.

    The plan is computed BEFORE any worker process is created. A plan that
    exceeds the authority's ceiling is REFUSED, never truncated silently.
    """
    the_worker_levels: Tuple[int, ...]
    the_repetitions_per_level: int
    the_executions_per_level: Dict[int, int]
    the_total_executions: int
    the_total_batches: int

    def as_dict(self) -> Dict[str, Any]:
        return {
            "the_worker_levels": list(self.the_worker_levels),
            "the_repetitions_per_level": self.the_repetitions_per_level,
            "the_executions_per_level": dict(self.the_executions_per_level),
            "the_total_executions": self.the_total_executions,
            "the_total_batches": self.the_total_batches,
        }


def the_execution_plan(worker_levels: Sequence[int],
                        repetitions_per_level: int) -> ExecutionPlan:
    """Compute the execution plan for the requested worker levels.

    ONE REPETITION IS ONE CONCURRENT BATCH. The individual workload
    executions inside that batch are counted separately. This distinction is
    the one R5 requires.
    """
    the_levels = tuple(sorted({int(the_level) for the_level in worker_levels}))
    the_repetitions = int(repetitions_per_level)
    if not the_levels:
        raise AuthorityBoundError("no worker level was requested")
    if the_repetitions < 1:
        raise AuthorityBoundError(
            f"the repetitions per level must be at least 1, not {the_repetitions}")
    the_per_level = {the_level: the_level * the_repetitions for the_level in the_levels}
    return ExecutionPlan(
        the_worker_levels=the_levels,
        the_repetitions_per_level=the_repetitions,
        the_executions_per_level=the_per_level,
        the_total_executions=sum(the_per_level.values()),
        the_total_batches=len(the_levels) * the_repetitions)


def the_plan_is_within_bounds(plan: ExecutionPlan,
                              permitted_worker_levels: Sequence[int],
                              maximum_executions: int) -> Tuple[bool, str]:
    """Is this plan inside the authority's stated boundary?"""
    the_permitted = tuple(sorted({int(the_level)
                                  for the_level in permitted_worker_levels}))
    for the_level in plan.the_worker_levels:
        if the_level not in the_permitted:
            return False, (
                f"the worker level {the_level} is not permitted by the "
                f"authority, which permits {list(the_permitted)}")
    if plan.the_total_executions > int(maximum_executions):
        return False, (
            f"the plan would run {plan.the_total_executions} workload "
            f"executions, which exceeds the authority's maximum of "
            f"{int(maximum_executions)}")
    if plan.the_total_executions > THE_APPROVED_MAXIMUM_EXECUTIONS:
        return False, (
            f"the plan would run {plan.the_total_executions} workload "
            f"executions, which exceeds the protocol's approved maximum of "
            f"{THE_APPROVED_MAXIMUM_EXECUTIONS}")
    return True, ""


# --------------------------------------------------------------------------
# the authority
# --------------------------------------------------------------------------
THE_REQUIRED_AUTHORITY_FIELDS: Tuple[str, ...] = (
    "the_kind",
    "the_scope",
    "the_real_substrate_workload",
    "the_next1_units_consumed",
    "the_protocol_revision",
    "the_protocol_digest",
    "the_harness_revision",
    "the_harness_digest",
    "the_authority_module_digest",
    "the_enforcement_module_digest",
    "the_approved_binding_digest",
    "the_ledger_trust_store_identity",
    "the_host",
    "the_substrate_identity",
    "the_permitted_worker_counts",
    "the_maximum_workload_executions",
    "the_output_root",
    "the_expiry",
    "the_automatic_retry_prohibited",
    "the_additional_repetition_requires_renewed_authority",
    "the_preregistered_outcomes_tested",
    "the_next1_execution_authority_granted",
)


@dataclass
class AuthorityCheck:
    """The outcome of validating an authority and its bound identities."""
    the_valid: bool
    the_reason: str
    the_authority: Dict[str, Any] = field(default_factory=dict)
    the_identity_results: List[Dict[str, Any]] = field(default_factory=list)
    the_plan: Optional[ExecutionPlan] = None
    the_revision_results: List[Dict[str, Any]] = field(default_factory=list)
    #: THE EXECUTION PERMIT. IT IS ISSUED ONLY WHEN EVERY BOUNDARY CHECK
    #: PASSED, AND IT IS THE ONLY WAY TO REACH THE REAL WORKLOAD.
    the_execution_permit: Optional["ExecutionPermit"] = None


#: THE PRIVATE TOKEN. AN EXECUTION PERMIT CANNOT BE FORGED WITHOUT IT.
_THE_PERMIT_TOKEN = object()


@dataclass(frozen=True)
class ExecutionPermit:
    """THE CAPABILITY THAT REACHES THE REAL WORKLOAD.

    THE REAL WORKLOAD REFUSES TO RUN WITHOUT ONE. A PERMIT IS ISSUED ONLY BY
    `the_check_authority`, AND ONLY WHEN THE SCHEMA, THE EXPIRY, THE PLAN,
    THE OUTPUT ROOT, EVERY BOUND IDENTITY AND BOTH REVISION BINDINGS HAVE ALL
    PASSED.

    THE PERMIT ALSO CARRIES THE BOUNDARY IT WAS ISSUED UNDER, SO THE HARNESS
    CANNOT SUBSTITUTE A DIFFERENT PLAN, A DIFFERENT OUTPUT ROOT OR A
    DIFFERENT SET OF IDENTITIES AFTER THE GATE HAS SPOKEN.
    """
    the_plan: ExecutionPlan
    the_output_root: Path
    the_authority_path: Path
    the_authority_digest: str
    the_identity_results: Tuple[Dict[str, Any], ...]
    the_revision_results: Tuple[Dict[str, Any], ...]
    the_token: Any = None

    def the_is_authentic(self) -> bool:
        """Only the gate can mint a genuine permit."""
        return self.the_token is _THE_PERMIT_TOKEN


def _the_parse_expiry(the_raw: Any) -> Optional[datetime]:
    """Parse an ISO-8601 expiry. A naive timestamp is treated as UTC."""
    if not isinstance(the_raw, str) or not the_raw.strip():
        return None
    the_text = the_raw.strip().replace("Z", "+00:00")
    try:
        the_parsed = datetime.fromisoformat(the_text)
    except ValueError:
        return None
    if the_parsed.tzinfo is None:
        the_parsed = the_parsed.replace(tzinfo=timezone.utc)
    return the_parsed


def the_authority_schema_errors(payload: Mapping[str, Any]) -> List[str]:
    """Every structural defect in the authority, reported together.

    A missing field is a defect, not an omission: the authority MUST record
    the whole boundary or it does not establish one.
    """
    the_errors: List[str] = []
    for the_field in THE_REQUIRED_AUTHORITY_FIELDS:
        if the_field not in payload:
            the_errors.append(f"the authority does not record {the_field!r}")

    if payload.get("the_kind") != THE_AUTHORITY_KIND:
        the_errors.append(
            f"the authority's kind is {payload.get('the_kind')!r}, not "
            f"{THE_AUTHORITY_KIND!r}")
    if payload.get("the_scope") != THE_AUTHORITY_SCOPE:
        the_errors.append(
            f"the authority's scope is {payload.get('the_scope')!r}, not "
            f"{THE_AUTHORITY_SCOPE!r}")
    if payload.get("the_real_substrate_workload") is not True:
        the_errors.append(
            "the authority does not explicitly authorise the real substrate workload")
    try:
        the_units = payload.get("the_next1_units_consumed", -1)
        if int(the_units) != 0:  # type: ignore[arg-type]
            the_errors.append("the authority must consume zero NEXT-1 units")
    except (TypeError, ValueError):
        the_errors.append("the authority's NEXT-1 unit count is not an integer")

    the_revision = payload.get("the_protocol_revision")
    if not (isinstance(the_revision, str) and re.fullmatch(
            r"[0-9a-f]{40}", the_revision)):
        the_errors.append(
            "the authority must record the EXACT 40-character protocol commit hash")
    the_protocol_digest = payload.get("the_protocol_digest")
    if not (isinstance(the_protocol_digest, str) and re.fullmatch(
            r"[0-9a-f]{64}", the_protocol_digest)):
        the_errors.append(
            "the authority must record the EXACT 64-character protocol document digest")

    the_harness_revision = payload.get("the_harness_revision")
    if not (isinstance(the_harness_revision, str) and the_harness_revision.strip()):
        the_errors.append("the authority must record the harness revision")
    the_trust_identity = payload.get("the_ledger_trust_store_identity")
    if not (isinstance(the_trust_identity, str) and re.fullmatch(
            r"[0-9a-f]{64}", the_trust_identity)):
        the_errors.append(
            "the authority must record the EXACT 64-character identity of the "
            "protected trust store it was approved against")
    the_authority_module_digest = payload.get("the_authority_module_digest")
    if not (isinstance(the_authority_module_digest, str) and re.fullmatch(
            r"[0-9a-f]{64}", the_authority_module_digest)):
        the_errors.append(
            "the authority must record the EXACT 64-character enforcement-module "
            "digest")
    the_enforcement_module_digest = payload.get("the_enforcement_module_digest")
    if not (isinstance(the_enforcement_module_digest, str) and re.fullmatch(
            r"[0-9a-f]{64}", the_enforcement_module_digest)):
        the_errors.append(
            "the authority must record the EXACT 64-character runtime "
            "enforcement-module digest")
    the_binding_digest = payload.get("the_approved_binding_digest")
    if not (isinstance(the_binding_digest, str) and re.fullmatch(
            r"[0-9a-f]{64}", the_binding_digest)):
        the_errors.append(
            "the authority must record the EXACT 64-character approved-binding "
            "record digest")

    the_host = payload.get("the_host")
    if not isinstance(the_host, Mapping):
        the_errors.append("the authority's host record is missing or not an object")
    else:
        the_host_digest = the_host.get("the_identity_digest")
        if not (isinstance(the_host_digest, str) and re.fullmatch(
                r"[0-9a-f]{64}", the_host_digest)):
            the_errors.append(
                "the authority must record the host identity digest")

    the_substrate = payload.get("the_substrate_identity")
    if not isinstance(the_substrate, Mapping):
        the_errors.append("the authority's substrate identity record is missing "
                          "or not an object")
    else:
        for the_key in ("the_icarus_source_commit",
                        "the_icarus_dataset_digest",
                        "the_icarus_connectivity_matrix_digest",
                        "the_icarus_connectivity_nodes_digest",
                        "the_als_source_digest"):
            the_value = the_substrate.get(the_key)
            if not (isinstance(the_value, str) and the_value.strip()):
                the_errors.append(
                    f"the authority's substrate identity does not record {the_key!r}")
        the_checkpoints = the_substrate.get("the_als_base_checkpoint_digests")
        if not isinstance(the_checkpoints, Mapping):
            the_errors.append(
                "the authority must record the ALS base checkpoint digests")
        else:
            for the_seed in range(4):
                the_key = f"seed_{the_seed:03d}"
                the_value = the_checkpoints.get(the_key)
                if not (isinstance(the_value, str) and re.fullmatch(
                        r"[0-9a-f]{64}", the_value)):
                    the_errors.append(
                        f"the authority does not record the ALS base checkpoint "
                        f"digest for {the_key}")

    the_permitted = payload.get("the_permitted_worker_counts")
    if not isinstance(the_permitted, (list, tuple)) or not the_permitted:
        the_errors.append("the authority must record the permitted worker counts")
    else:
        try:
            the_levels = sorted({int(the_level) for the_level in the_permitted})
        except (TypeError, ValueError):
            the_errors.append("the authority's permitted worker counts are not integers")
        else:
            for the_level in the_levels:
                if the_level not in THE_APPROVED_WORKER_LEVELS:
                    the_errors.append(
                        f"the authority permits the worker count {the_level}, "
                        f"which the approved protocol does not permit")

    the_maximum = payload.get("the_maximum_workload_executions")
    try:
        the_maximum_int = int(the_maximum)  # type: ignore[arg-type]
        if the_maximum_int > THE_APPROVED_MAXIMUM_EXECUTIONS:
            the_errors.append(
                f"the authority permits {the_maximum_int} workload executions, "
                f"which exceeds the approved maximum of "
                f"{THE_APPROVED_MAXIMUM_EXECUTIONS}")
        if the_maximum_int < 1:
            the_errors.append("the authority must permit at least one execution")
    except (TypeError, ValueError):
        the_errors.append(
            "the authority's maximum workload execution count is not an integer")

    the_output_root = payload.get("the_output_root")
    if not (isinstance(the_output_root, str) and the_output_root.strip()):
        the_errors.append("the authority must record the absolute output root")
    elif not Path(the_output_root).is_absolute():
        the_errors.append("the authority's output root must be an absolute path")

    if _the_parse_expiry(payload.get("the_expiry")) is None:
        the_errors.append(
            "the authority must record an explicit ISO-8601 expiry")

    if payload.get("the_automatic_retry_prohibited") is not True:
        the_errors.append("the authority must prohibit automatic retries")
    if payload.get("the_additional_repetition_requires_renewed_authority") is not True:
        the_errors.append(
            "the authority must require a renewed authority for any additional "
            "repetition")
    if payload.get("the_preregistered_outcomes_tested") is not False:
        the_errors.append(
            "the authority must record that no preregistered outcome is tested")
    if payload.get("the_next1_execution_authority_granted") is not False:
        the_errors.append(
            "the authority must record that no NEXT-1 execution authority is granted")
    return the_errors


def the_authority_expiry_is_valid(payload: Mapping[str, Any],
                                  now: Optional[datetime] = None) -> Tuple[bool, str]:
    """An expired authority is NOT permission."""
    the_expiry = _the_parse_expiry(payload.get("the_expiry"))
    if the_expiry is None:
        return False, "the authority does not record a parseable expiry"
    the_now = now or datetime.now(timezone.utc)
    if the_now.tzinfo is None:
        the_now = the_now.replace(tzinfo=timezone.utc)
    if the_expiry <= the_now:
        return False, (
            f"the authority expired at {the_expiry.isoformat()}, which is not "
            f"in the future (now {the_now.isoformat()})")
    return True, ""


# --------------------------------------------------------------------------
# identity verification
# --------------------------------------------------------------------------
@dataclass(frozen=True)
class IdentityBinding:
    """ONE bound identity, and how to recompute it."""
    the_name: str
    the_kind: str
    the_path: Optional[Path] = None
    the_expected: str = ""


def the_identity_bindings(payload: Mapping[str, Any],
                           the_paths: Mapping[str, Path]) -> List[IdentityBinding]:
    """Every identity the authority binds, with its recomputation route."""
    the_host = payload.get("the_host", {}) or {}
    the_substrate = payload.get("the_substrate_identity", {}) or {}
    the_checkpoints = the_substrate.get("the_als_base_checkpoint_digests", {}) or {}
    the_bindings: List[IdentityBinding] = [
        IdentityBinding("the_protocol_digest", "file",
                        the_paths.get("protocol"),
                        str(payload.get("the_protocol_digest", ""))),
        IdentityBinding("the_harness_digest", "file",
                        the_paths.get("harness"),
                        str(payload.get("the_harness_digest", ""))),
        IdentityBinding("the_authority_module_digest", "file",
                        the_paths.get("authority_module"),
                        str(payload.get("the_authority_module_digest", ""))),
        IdentityBinding("the_enforcement_module_digest", "file",
                        the_paths.get("enforcement_module"),
                        str(payload.get("the_enforcement_module_digest", ""))),
        IdentityBinding("the_host_identity_digest", "host",
                        None,
                        str(the_host.get("the_identity_digest", ""))),
        IdentityBinding("the_approved_binding_digest", "file",
                        the_paths.get("approved_binding"),
                        str(payload.get("the_approved_binding_digest", ""))),
        # **THE PROTECTED TRUST STORE's IDENTITY.** THE ANCHOR LIVES IN A
        # SEPARATELY PROVISIONED, PERMISSION-PROTECTED STORE OUTSIDE THE
        # LEDGER DIRECTORY, SO **DELETING THE LEDGER DIRECTORY CANNOT ERASE
        # THE ACCOUNTING EVIDENCE.** THE STORE's IDENTITY IS ITS ROOT
        # RECORD's DIGEST, AND **THE AUTHORITY NAMES THE IDENTITY IT WAS
        # APPROVED AGAINST**, SO A STORE THAT IS DELETED AND RE-PROVISIONED
        # GETS A DIFFERENT IDENTITY AND **INVALIDATES THE AUTHORITY** RATHER
        # THAN SILENTLY RESTORING A FRESH ALLOWANCE.
        IdentityBinding("the_ledger_trust_store_identity", "trust_store",
                        the_paths.get("ledger_trust_store"),
                        str(payload.get("the_ledger_trust_store_identity",
                                        ""))),
        IdentityBinding("the_icarus_source_commit", "git",
                        the_paths.get("icarus_repo"),
                        str(the_substrate.get("the_icarus_source_commit", ""))),
        IdentityBinding("the_icarus_dataset_digest", "glob",
                        the_paths.get("icarus_dataset"),
                        str(the_substrate.get("the_icarus_dataset_digest", ""))),
        IdentityBinding("the_icarus_connectivity_matrix_digest", "file",
                        the_paths.get("icarus_matrix"),
                        str(the_substrate.get(
                            "the_icarus_connectivity_matrix_digest", ""))),
        IdentityBinding("the_icarus_connectivity_nodes_digest", "file",
                        the_paths.get("icarus_nodes"),
                        str(the_substrate.get(
                            "the_icarus_connectivity_nodes_digest", ""))),
        IdentityBinding("the_als_source_digest", "find",
                        the_paths.get("als_source"),
                        str(the_substrate.get("the_als_source_digest", ""))),
    ]
    for the_seed in range(4):
        the_bindings.append(IdentityBinding(
            f"the_als_base_checkpoint_digest_seed_{the_seed:03d}", "file",
            the_paths.get(f"als_checkpoint_{the_seed}"),
            str(the_checkpoints.get(f"seed_{the_seed:03d}", ""))))
    return the_bindings


def the_recompute_identity(binding: IdentityBinding) -> Tuple[str, str]:
    """Recompute ONE identity. Returns `(the_observed, the_error)`."""
    try:
        if binding.the_kind == "file":
            if binding.the_path is None:
                return "", "no path was bound for this identity"
            the_path = Path(binding.the_path)
            if not the_path.exists():
                return "", f"{the_path} does not exist"
            return the_sha256_file(the_path), ""
        if binding.the_kind == "glob":
            if binding.the_path is None:
                return "", "no path was bound for this identity"
            the_path = Path(binding.the_path)
            if not the_path.is_dir():
                return "", f"{the_path} is not a directory"
            return the_sha256_glob_digest(the_path), ""
        if binding.the_kind == "find":
            if binding.the_path is None:
                return "", "no path was bound for this identity"
            the_path = Path(binding.the_path)
            if not the_path.is_dir():
                return "", f"{the_path} is not a directory"
            return the_sha256_find_digest(the_path), ""
        if binding.the_kind == "git":
            if binding.the_path is None:
                return "", "no path was bound for this identity"
            the_revision = the_git_revision(Path(binding.the_path))
            if not the_revision:
                return "", "the git revision could not be retrieved"
            return the_revision, ""
        if binding.the_kind == "trust_store":
            # **THE PROTECTED TRUST STORE's IDENTITY IS COMPUTED BY THE
            # ENFORCEMENT MODULE**, WHICH IS ITSELF A BOUND IDENTITY, SO A
            # TAMPERED ENFORCEMENT MODULE — WHICH COULD FAKE THE IDENTITY —
            # IS DETECTED BY ITS OWN DIGEST.
            from sir_next1_capacity_enforcement import the_trust_root_identity
            the_root = binding.the_path
            if the_root is None:
                return "", ("no protected trust store was bound for this "
                            "identity")
            the_digest, the_store_error = the_trust_root_identity(the_root)
            if the_store_error:
                return "", the_store_error
            return the_digest, ""
        if binding.the_kind == "host":
            the_digest = the_host_identity_digest()
            if not the_digest:
                return "", "the machine product UUID could not be retrieved"
            return the_digest, ""
    except Exception as the_error:
        return "", repr(the_error)
    return "", f"unknown identity kind {binding.the_kind!r}"


def the_verify_identities(payload: Mapping[str, Any],
                          the_paths: Mapping[str, Path]
                          ) -> Tuple[bool, List[Dict[str, Any]]]:
    """Verify EVERY bound identity. A mismatch INVALIDATES the authority.

    The expected value is NEVER updated to match the observed value.
    """
    the_results: List[Dict[str, Any]] = []
    the_all_match = True
    for the_binding in the_identity_bindings(payload, the_paths):
        the_observed, the_error = the_recompute_identity(the_binding)
        the_matches = (not the_error) and (the_observed == the_binding.the_expected)
        if not the_matches:
            the_all_match = False
        the_results.append({
            "the_name": the_binding.the_name,
            "the_kind": the_binding.the_kind,
            "the_expected": the_binding.the_expected,
            "the_observed": the_observed,
            "the_matches": the_matches,
            "the_error": the_error,
        })
    return the_all_match, the_results


# --------------------------------------------------------------------------
# the revision bindings
# --------------------------------------------------------------------------
def the_verify_revision_bindings(payload: Mapping[str, Any],
                                 the_repository: Path,
                                 the_approved: ApprovedBinding,
                                 the_specs: Optional[Sequence[Tuple[str, str, str]]] = None,
                                 ) -> Tuple[bool, List[Dict[str, Any]]]:
    """Verify the EXACT APPROVED REVISION IDENTITIES.

    **SELF-CONSISTENCY IS NOT ENOUGH.** C3 accepted ANY qualifying ancestor
    whose bound file happened to carry the recorded digest. THAT IS NOT THE
    SAME THING AS BEING THE APPROVED REVISION.

    THE APPROVED REVISIONS ARE:
    - the protocol revision: **EXACTLY** the revision named by the
      approved-binding record;
    - the implementation revision: **EXACTLY** the commit the APPROVED
      PROTOCOL DOCUMENT names as its pinned implementation, read from that
      document AT the approved protocol revision.

    The authority must name those revisions EXACTLY. A different historical
    commit whose protocol document or harness file carries the right digest
    is REFUSED, because it is not the approved revision.

    Each bound revision must additionally:
    1. name a commit that EXISTS in this repository;
    2. be an ancestor of the repository's HEAD;
    3. contain the bound file with EXACTLY the recorded digest.
    """
    the_results: List[Dict[str, Any]] = []
    the_all_match = True

    the_specs = the_specs or (
        ("the_protocol_revision", "the_protocol_digest",
         THE_PROTOCOL_DOCUMENT_RELATIVE_PATH),
        ("the_harness_revision", "the_harness_digest",
         THE_HARNESS_RELATIVE_PATH),
        ("the_harness_revision", "the_authority_module_digest",
         THE_AUTHORITY_MODULE_RELATIVE_PATH),
        ("the_harness_revision", "the_enforcement_module_digest",
         THE_ENFORCEMENT_MODULE_RELATIVE_PATH),
    )

    # THE APPROVED IMPLEMENTATION REVISION IS CROSS-CHECKED AGAINST THE
    # APPROVED PROTOCOL DOCUMENT. THE PROTOCOL IS THE SINGLE SOURCE OF TRUTH
    # FOR WHICH IMPLEMENTATION IS APPROVED; THE RECORD NAMES THE SAME
    # REVISION. IF THEY DISAGREE, THE GATE REFUSES.
    the_approved_implementation = the_approved.the_implementation_revision
    the_implementation_error = ""
    the_protocol_relative_path = THE_PROTOCOL_DOCUMENT_RELATIVE_PATH
    for the_spec in the_specs:
        if the_spec[0] == "the_protocol_revision":
            the_protocol_relative_path = the_spec[2]
            break
    the_protocol_bytes, the_blob_error = the_git_blob_at_revision(
        the_repository, the_approved.the_protocol_revision,
        the_protocol_relative_path)
    if the_blob_error:
        the_implementation_error = (
            f"the approved protocol document could not be read at the approved "
            f"protocol revision: {the_blob_error}")
    else:
        the_pinned, the_pin_error = the_protocol_pinned_implementation(
            the_protocol_bytes)
        if the_pin_error:
            the_implementation_error = the_pin_error
        else:
            the_resolved, the_resolve_error = the_git_resolve_revision(
                the_repository, the_pinned)
            if the_resolve_error:
                the_implementation_error = (
                    f"the approved protocol's pinned implementation "
                    f"{the_pinned} does not resolve to a commit in this "
                    f"repository: {the_resolve_error}")
            elif the_resolved != the_approved_implementation:
                the_implementation_error = (
                    f"the approved protocol document at the approved protocol "
                    f"revision names the pinned implementation {the_resolved}, "
                    f"but the approved binding record names "
                    f"{the_approved_implementation}; the record and the approved "
                    f"protocol disagree")

    # THE EXACT REVISION EACH AUTHORITY FIELD MUST NAME.
    the_required = {
        "the_protocol_revision": the_approved.the_protocol_revision,
        "the_harness_revision": the_approved_implementation,
    }

    for the_revision_key, the_digest_key, the_relative_path in the_specs:
        the_revision = payload.get(the_revision_key)
        the_digest = payload.get(the_digest_key)
        the_observed = ""
        the_error = ""

        the_required_revision = the_required.get(the_revision_key, "")
        if the_implementation_error and the_revision_key == "the_harness_revision":
            the_error = the_implementation_error

        the_checked_revision = the_revision if isinstance(the_revision, str) else ""

        # **EVERY CHECK RUNS. NONE MAY SHORT-CIRCUIT THE NEXT.**
        #
        # C3 ORDERED THESE AS AN `elif` CHAIN, WHICH WAS CORRECT BECAUSE THE
        # DIGEST CHECK WAS THE FINAL `else`. C4 INSERTED THE "IS THIS THE
        # APPROVED REVISION?" TEST INTO THAT CHAIN, AND **WHEN THE RECORDED
        # REVISION EQUALS THE APPROVED REVISION THE CHAIN STOPPED THERE** --
        # SO THE DIGEST-AT-REVISION CHECK NEVER RAN IN EXACTLY THE CASE THAT
        # IS SUPPOSED TO PASS. AN AUTHORITY COULD THEREFORE NAME THE APPROVED
        # REVISION AND RECORD **ANY** DIGEST FOR THE BOUND FILES, INCLUDING
        # THE DIGEST OF TAMPERED BYTES.
        #
        # EACH CHECK NOW RECORDS ITS OWN OUTCOME, AND THE BINDING MATCHES
        # ONLY IF EVERY CHECK PASSED.
        the_checks: List[Dict[str, Any]] = []

        # 1. THE REVISION IS AN EXACT COMMIT HASH.
        the_shape_ok = bool(re.fullmatch(r"[0-9a-f]{40}", the_checked_revision))
        the_checks.append({
            "the_name": "the_revision_is_an_exact_commit_hash",
            "the_passed": the_shape_ok,
            "the_detail": ("" if the_shape_ok else
                           "the recorded revision is not an exact 40-character "
                           "commit hash"),
        })

        # 2. THE REVISION IS **EXACTLY** THE APPROVED REVISION.
        the_approved_ok = (not the_required_revision
                           or the_checked_revision == the_required_revision)
        the_checks.append({
            "the_name": "the_revision_is_the_approved_revision",
            "the_passed": the_approved_ok,
            "the_detail": ("" if the_approved_ok else
                           f"the recorded revision {the_checked_revision} is not "
                           f"the APPROVED revision {the_required_revision}; a "
                           f"matching digest at some other commit does not "
                           f"substitute for the approved revision"),
        })

        # 3. THE REVISION IS A COMMIT IN THIS REPOSITORY.
        the_exists_ok = the_shape_ok and the_git_commit_exists(
            the_repository, the_checked_revision)
        the_checks.append({
            "the_name": "the_revision_is_a_commit_in_this_repository",
            "the_passed": the_exists_ok,
            "the_detail": ("" if the_exists_ok else
                           "the recorded revision does not name a commit in "
                           "this repository"),
        })

        # 4. THE REVISION IS IN THE CURRENT HISTORY.
        the_history_ok = the_exists_ok and the_git_is_ancestor(
            the_repository, the_checked_revision)
        the_checks.append({
            "the_name": "the_revision_is_in_the_current_history",
            "the_passed": the_history_ok,
            "the_detail": ("" if the_history_ok else
                           "the recorded revision is not in the current history "
                           "of this repository"),
        })

        # 5. **THE BOUND FILE AT THAT REVISION HASHES TO THE RECORDED
        #    DIGEST.** THIS CHECK RUNS EVEN WHEN THE REVISION IS THE APPROVED
        #    ONE. IT IS THE CHECK THAT PROVES THE APPROVED REVISION'S CONTENT
        #    IS THE CONTENT THE AUTHORITY RECORDS.
        the_digest_ok = False
        the_digest_detail = "the revision could not be read"
        if the_shape_ok and the_exists_ok:
            the_bytes, the_blob_error = the_git_blob_at_revision(
                the_repository, the_checked_revision, the_relative_path)
            if the_blob_error:
                the_digest_detail = the_blob_error
            else:
                the_observed = hashlib.sha256(the_bytes).hexdigest()
                the_digest_ok = the_observed == the_digest
                if not the_digest_ok:
                    the_digest_detail = (
                        f"the file at that revision hashes to {the_observed}, "
                        f"not to the recorded {the_digest}")
        the_checks.append({
            "the_name": "the_bound_file_at_that_revision_carries_the_recorded_digest",
            "the_passed": the_digest_ok,
            "the_detail": the_digest_detail,
        })

        the_failed = [the_check for the_check in the_checks
                      if not the_check["the_passed"]]
        if the_failed:
            the_error = "; ".join(the_check["the_detail"]
                                  for the_check in the_failed
                                  if the_check["the_detail"])
        the_matches = not the_error
        if not the_matches:
            the_all_match = False
        the_results.append({
            "the_name": f"{the_revision_key}_binding",
            "the_revision": the_revision,
            "the_required_revision": the_required_revision,
            "the_expected_digest": the_digest,
            "the_observed_digest_at_revision": the_observed,
            "the_relative_path": the_relative_path,
            "the_matches": the_matches,
            "the_error": the_error,
        })
    return the_all_match, the_results


# --------------------------------------------------------------------------
# the approved binding record
# --------------------------------------------------------------------------
@dataclass(frozen=True)
class ApprovedBinding:
    """THE EXACT APPROVED REVISIONS, AS APPROVED.

    THE RECORD NAMES:
    - the exact approved PROTOCOL revision;
    - the exact approved IMPLEMENTATION revision that protocol permits.

    THE GATE REQUIRES THE AUTHORITY TO NAME **EXACTLY** THOSE REVISIONS — NOT
    MERELY A COMMIT THAT CONTAINS A PROTOCOL DOCUMENT OR A HARNESS FILE WITH
    MATCHING BYTES. **A MATCHING DIGEST AT SOME OTHER COMMIT IS NOT THE
    APPROVED REVISION.**

    THE TWO VALUES ARE CROSS-CHECKED AGAINST EACH OTHER: THE APPROVED
    PROTOCOL DOCUMENT, READ AT THE APPROVED PROTOCOL REVISION, MUST ITSELF
    NAME THE APPROVED IMPLEMENTATION REVISION. IF THE RECORD AND THE
    APPROVED PROTOCOL DISAGREE, THE GATE REFUSES. THAT MAKES THE RECORD AND
    THE PROTOCOL ONE BOUNDARY RATHER THAN TWO SOURCES OF TRUTH.

    THE RECORD IS NOT ONE OF THE BOUND FILES, SO NAMING A COMMIT THAT
    PRECEDES IT IS NOT SELF-REFERENTIAL.
    """
    the_protocol_revision: str
    the_protocol_digest: str
    the_implementation_revision: str
    the_source_path: str


def the_resolved_location(the_path: Path) -> Tuple[Optional[Path], str]:
    """THE RESOLVED LOCATION OF A PATH, **OR AN EXPLICIT REFUSAL**.

    **RESOLUTION FAILURE IS A REFUSAL, NEVER A FALLBACK.** AN ABSOLUTE PATH
    IS NOT A RESOLVED PATH: IT DOES NOT FOLLOW A DIRECTORY JUNCTION OR A
    SYMLINK, SO A CONTAINMENT COMPARISON AGAINST IT **CANNOT ESTABLISH**
    WHETHER THE PATH RESOLVES INSIDE THE REPOSITORY. SUBSTITUTING IT AND
    CONTINUING IS FAILING OPEN, AND A SECURITY GATE MUST NOT DO THAT.

    THE RETURNED PATH IS `None` **ONLY** WHEN THE LOCATION COULD NOT BE
    ESTABLISHED, AND THE ERROR SAYS WHY.
    """
    try:
        return Path(the_path).resolve(), ""
    except Exception as the_error:
        return None, (f"the path {the_path} could not be resolved, so its "
                      f"location cannot be established: {the_error!r}")


def the_path_is_inside_repository(the_path: Path,
                                  the_paths: Mapping[str, Path],
                                  ) -> Tuple[bool, str]:
    """IS THIS PATH INSIDE THE REPOSITORY?

    **THE PATH IS RESOLVED FIRST.** ON WINDOWS A DIRECTORY JUNCTION OR A
    SYMLINK CAN POINT INTO THE REPOSITORY WHILE THE PATH ITSELF SITS
    OUTSIDE IT, SO ONLY THE **RESOLVED** LOCATION IS AUTHORITATIVE.

    EVERY ROOT IN `THE_APPROVED_BINDING_FORBIDDEN_ROOTS` IS CHECKED, PLUS THE
    REPOSITORY THAT CONTAINS THIS ENFORCEMENT MODULE (`SIR`). A TRUST ANCHOR
    INSIDE **ANY** OF THEM IS ATTACKER-WRITABLE AND THEREFORE REFUSED.

    **IF THE LOCATION OF THE CANDIDATE OR OF ANY ROOT CANNOT BE ESTABLISHED,
    THE ANSWER IS "INSIDE" — A REFUSAL.** THE BOUNDARY CANNOT BE PROVEN
    ABSENT WHEN IT CANNOT BE ESTABLISHED AT ALL, AND THE REASON SAYS SO
    DISTINCTLY FROM A GENUINE CONTAINMENT.
    """
    the_candidates: List[Path] = []
    the_repository = the_paths.get("repository")
    if the_repository is not None:
        the_candidates.append(Path(the_repository))
    the_candidates.append(SIR)

    the_resolved, the_resolve_error = the_resolved_location(the_path)
    if the_resolved is None:
        return True, the_resolve_error


    for the_root in the_candidates:
        the_resolved_root, the_root_error = the_resolved_location(the_root)
        if the_resolved_root is None:
            return True, the_root_error
        if the_resolved == the_resolved_root:
            return True, (f"the resolved path {the_resolved} IS the "
                          f"repository root {the_resolved_root}")
        if the_resolved_root in the_resolved.parents:
            return True, (f"the resolved path {the_resolved} is INSIDE the "
                          f"repository {the_resolved_root}")
    return False, ""


def the_trusted_approver_public_key(
        the_paths: Mapping[str, Path]) -> Tuple[Optional[bytes], str]:
    """THE TRUSTED APPROVER PUBLIC KEY, **PROVISIONED OUTSIDE THE REPOSITORY**.

    THE KEY IS READ FROM, IN ORDER:
      1. the environment variable `SIR_NEXT1_APPROVED_BINDING_PUBLIC_KEY`;
      2. the identity path `approved_binding_public_key`.

    **EVERY CANDIDATE'S RESOLVED LOCATION IS CHECKED BEFORE IT IS READ.**
    A CANDIDATE THAT RESOLVES INSIDE THE REPOSITORY IS **REFUSED**, AND THE
    LOCATOR DOES NOT FALL THROUGH TO THE NEXT CANDIDATE FOR THAT REASON: A
    KEY INSIDE THE REPOSITORY COULD BE REPLACED ALONGSIDE THE RECORD IT
    ANCHORS, WHICH IS EXACTLY THE SELF-APPROVAL DEFECT THE SIGNATURE EXISTS
    TO CLOSE. **A KEY INSIDE THE REPOSITORY IS NEVER ACCEPTED, WHICHEVER
    SOURCE NAMED IT.**

    IF NO CANDIDATE IS USABLE, THE RETURNED KEY IS `None` AND THE ERROR
    EXPLAINS WHY, **NAMES THE RESOLVED PATH, AND GIVES THE REASON FOR THE
    REFUSAL**. **THE CALLER MUST REFUSE.** AN UNANCHORED APPROVAL IS NOT AN
    APPROVAL.
    """
    the_candidates: List[Path] = []
    the_from_environment = os.environ.get(
        THE_APPROVED_BINDING_PUBLIC_KEY_ENVIRONMENT, "").strip()
    if the_from_environment:
        the_candidates.append(Path(the_from_environment))
    the_from_paths = the_paths.get("approved_binding_public_key")
    if the_from_paths is not None:
        the_candidates.append(Path(the_from_paths))

    if not the_candidates:
        return None, (
            "no trusted approver public key is provisioned, so the approved "
            "binding record cannot be independently authenticated and the "
            f"authority is REFUSED. Provision the key at the environment "
            f"variable {THE_APPROVED_BINDING_PUBLIC_KEY_ENVIRONMENT} or at the "
            f"identity path 'approved_binding_public_key'. THE KEY MUST LIVE "
            f"OUTSIDE THE REPOSITORY, OR THE RECORD COULD BE REPLACED "
            f"ALONGSIDE THE KEY THAT ANCHORS IT.")

    the_attempts: List[str] = []
    for the_candidate in the_candidates:
        # **RESOLUTION FAILURE IS A REFUSAL.** NO ABSOLUTE-PATH FALLBACK: AN
        # UNRESOLVED PATH CANNOT ESTABLISH THE BOUNDARY, AND A SECURITY GATE
        # MUST NOT ACCEPT A KEY WHILE THE BOUNDARY IS UNKNOWN.
        the_resolved, the_resolve_error = the_resolved_location(the_candidate)
        if the_resolved is None:
            return None, (
                f"the trusted approver public key {the_candidate} COULD NOT BE "
                f"RESOLVED, so its location cannot be established and the "
                f"authority is REFUSED: {the_resolve_error}. THERE IS NO "
                f"ABSOLUTE-PATH FALLBACK: AN UNRESOLVED PATH CANNOT PROVE "
                f"THE KEY IS OUTSIDE THE REPOSITORY.")

        # **THE LOCATION CHECK COMES BEFORE THE READ.** A KEY INSIDE THE
        # REPOSITORY IS NEVER READ, NEVER ACCEPTED, AND NEVER FALLS THROUGH.
        the_inside, the_inside_reason = the_path_is_inside_repository(
            the_candidate, the_paths)
        if the_inside:
            return None, (
                f"the trusted approver public key {the_candidate} RESOLVES TO "
                f"{the_resolved}, which is {the_inside_reason}. A TRUSTED KEY "
                f"INSIDE THE REPOSITORY IS REFUSED, WHICHEVER SOURCE NAMED "
                f"IT: IT COULD BE REPLACED ALONGSIDE THE RECORD IT IS SUPPOSED "
                f"TO ANCHOR, WHICH WOULD RESTORE THE SELF-APPROVAL DEFECT. "
                f"PROVISION THE KEY OUTSIDE THE REPOSITORY -- "
                f"${THE_APPROVED_BINDING_PUBLIC_KEY_ENVIRONMENT}, OR THE "
                f"IDENTITY PATH 'approved_binding_public_key' POINTING OUTSIDE "
                f"IT. (IF THE REASON ABOVE IS THAT THE LOCATION COULD NOT BE "
                f"ESTABLISHED, THE BOUNDARY IS UNKNOWN AND THE ANSWER IS THE "
                f"SAME: REFUSE.)")

        if not the_candidate.exists():
            the_attempts.append(f"{the_candidate} (resolved: {the_resolved}) "
                                f"does not exist")
            continue
        try:
            the_bytes = the_candidate.read_bytes()
        except Exception as the_error:
            the_attempts.append(f"{the_candidate} (resolved: {the_resolved}) "
                                f"could not be read: {the_error!r}")
            continue
        if not the_bytes.strip():
            the_attempts.append(f"{the_candidate} (resolved: {the_resolved}) "
                                f"is empty")
            continue
        return the_bytes, ""
    return None, ("no trusted approver public key could be read: "
                  + "; ".join(the_attempts))


def the_public_key_fingerprint(the_public_key_pem: bytes) -> Tuple[str, str]:
    """THE CANONICAL FINGERPRINT OF AN APPROVER PUBLIC KEY.

    **THE SHA-256 OF THE KEY's DER `SubjectPublicKeyInfo` ENCODING**, NOT OF
    THE PEM TEXT. THE DER FORM IS THE KEY's CANONICAL BYTES, SO THE
    FINGERPRINT IS THE SAME FOR ANY PEM WRAPPING OF THE SAME KEY, AND TWO
    DIFFERENT KEYS CANNOT SHARE IT.
    """
    try:
        from cryptography.hazmat.primitives.serialization import (
            load_pem_public_key, Encoding, PublicFormat)
    except Exception as the_error:
        return "", (f"the Ed25519 verification library is unavailable, so the "
                    f"public key's fingerprint cannot be computed: "
                    f"{the_error!r}")
    try:
        the_key = load_pem_public_key(the_public_key_pem)
    except Exception as the_error:
        return "", (f"the trusted approver public key could not be loaded: "
                    f"{the_error!r}")
    try:
        the_der = the_key.public_bytes(
            Encoding.DER, PublicFormat.SubjectPublicKeyInfo)
    except Exception as the_error:
        return "", (f"the trusted approver public key could not be "
                    f"re-encoded: {the_error!r}")
    return hashlib.sha256(the_der).hexdigest(), ""


def the_approved_binding_signed_bytes(payload: Mapping[str, Any]) -> bytes:
    """THE CANONICAL BYTES THE APPROVER SIGNS.

    THE RECORD'S APPROVAL FIELDS, SERIALISED WITH SORTED KEYS AND COMPACT
    SEPARATORS. THE SIGNATURE FIELD ITSELF IS **NOT** PART OF IT, SO THE
    SIGNATURE COVERS THE RECORD'S MEANING AND NOT ITS FORMATTING.
    """
    the_body = {the_field: payload.get(the_field)
                for the_field in THE_APPROVED_BINDING_SIGNED_FIELDS}
    return json.dumps(the_body, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False).encode("utf-8")


def the_verify_approved_binding_signature(payload: Mapping[str, Any],
                                           the_public_key_pem: bytes,
                                           ) -> Tuple[bool, str]:
    """VERIFY THE APPROVER'S SIGNATURE OVER THE APPROVED-BINDING RECORD.

    **THE RECORD MUST NOT APPROVE ITSELF.** THE SIGNATURE IS MADE BY A KEY
    WHOSE PRIVATE HALF IS NOT IN THE REPOSITORY AND IS NOT REACHABLE BY
    EDITING THE RECORD AND THE AUTHORITY TOGETHER.

    THE VERIFICATION USES `cryptography`'s Ed25519, WHICH IS A **FAIL-CLOSED**
    DEPENDENCY: IF THE LIBRARY OR THE KEY IS UNAVAILABLE, THE SIGNATURE CANNOT
    BE VERIFIED AND THE BINDING IS **REFUSED**. THERE IS NO PATH THAT ACCEPTS
    AN UNVERIFIED RECORD.
    """
    try:
        from cryptography.hazmat.primitives.asymmetric.ed25519 import (
            Ed25519PublicKey)
        from cryptography.exceptions import InvalidSignature
        from cryptography.hazmat.primitives.serialization import (
            load_pem_public_key)
    except Exception as the_error:
        return False, (f"the Ed25519 verification library is unavailable, so "
                       f"the approved binding record cannot be authenticated "
                       f"and is REFUSED: {the_error!r}")

    the_signature = payload.get("the_approval_signature")
    if not (isinstance(the_signature, str) and the_signature.strip()):
        return False, ("the approved binding record carries no approval "
                       "signature, so it is not independently approved")
    try:
        the_signature_bytes = base64.b64decode(the_signature, validate=True)
    except Exception as the_error:
        return False, (f"the approved binding record's signature is not valid "
                       f"base64: {the_error!r}")
    try:
        the_key = load_pem_public_key(the_public_key_pem)
    except Exception as the_error:
        return False, (f"the trusted approver public key could not be loaded: "
                       f"{the_error!r}")
    if not isinstance(the_key, Ed25519PublicKey):
        return False, ("the trusted approver public key is not an Ed25519 "
                       "public key")
    # **THE FINGERPRINT IS CHECKED, NOT MERELY PUBLISHED.** THE RECORD NAMES
    # THE FINGERPRINT OF THE KEY THAT SIGNED IT, AND THAT FIELD IS ITSELF
    # SIGNED. THE PROVISIONED KEY's FINGERPRINT MUST MATCH IT, SO AN
    # OPERATOR CAN TRUST THE PUBLISHED FINGERPRINT AS THE PROVENANCE OF THE
    # APPROVAL RATHER THAN AS AN UNCHECKED ANNOTATION.
    the_named_fingerprint = payload.get(THE_APPROVED_BINDING_FINGERPRINT_FIELD)
    if not (isinstance(the_named_fingerprint, str) and
            re.fullmatch(r"[0-9a-f]{64}", the_named_fingerprint)):
        return False, (f"the approved binding record does not carry a valid "
                       f"64-character {THE_APPROVED_BINDING_FINGERPRINT_FIELD}, "
                       f"so the approver's key cannot be identified and the "
                       f"record is REFUSED")
    the_observed_fingerprint, the_fingerprint_error = \
        the_public_key_fingerprint(the_public_key_pem)
    if not the_observed_fingerprint:
        return False, the_fingerprint_error
    if the_observed_fingerprint != the_named_fingerprint:
        return False, (
            f"the provisioned trusted approver public key has fingerprint "
            f"{the_observed_fingerprint}, but the approved binding record was "
            f"signed by the key with fingerprint {the_named_fingerprint}. "
            f"THE PROVISIONED KEY IS NOT THE KEY THE APPROVER NAMED, so the "
            f"record is REFUSED.")

    try:
        the_key.verify(the_signature_bytes,
                       the_approved_binding_signed_bytes(payload))
    except InvalidSignature:
        return False, ("the approved binding record's signature does not "
                       "verify against the trusted approver public key; the "
                       "record has been altered since it was approved")
    except Exception as the_error:
        return False, (f"the approved binding record's signature could not be "
                       f"verified: {the_error!r}")
    return True, ""


def the_load_approved_binding(path: Path,
                              the_public_key_pem: Optional[bytes] = None,
                              ) -> Tuple[Optional[ApprovedBinding], str]:
    """Read and validate the approved-binding record.

    WHEN A TRUSTED PUBLIC KEY IS SUPPLIED, THE RECORD'S APPROVER SIGNATURE IS
    VERIFIED AS WELL. THE SIGNATURE CHECK IS WHAT MAKES THE RECORD
    INDEPENDENTLY APPROVED RATHER THAN SELF-APPROVED.
    """
    the_path = Path(path)
    if not the_path.exists():
        return None, f"the approved binding record {the_path} does not exist"
    try:
        the_payload = json.loads(the_path.read_text(encoding="utf-8"))
    except Exception as the_error:
        return None, f"the approved binding record is not readable JSON: {the_error}"
    if not isinstance(the_payload, Mapping):
        return None, "the approved binding record is not a JSON object"

    the_revision = the_payload.get("the_approved_protocol_revision")
    if not (isinstance(the_revision, str) and
            re.fullmatch(r"[0-9a-f]{40}", the_revision)):
        return None, ("the approved binding record must name the EXACT "
                      "40-character approved protocol revision")
    the_digest = the_payload.get("the_approved_protocol_digest")
    if not (isinstance(the_digest, str) and re.fullmatch(r"[0-9a-f]{64}", the_digest)):
        return None, ("the approved binding record must record the EXACT "
                      "64-character approved protocol document digest")
    the_implementation = the_payload.get("the_approved_implementation_revision")
    if not (isinstance(the_implementation, str) and
            re.fullmatch(r"[0-9a-f]{40}", the_implementation)):
        return None, ("the approved binding record must name the EXACT "
                      "40-character approved implementation revision")
    if the_public_key_pem is not None:
        the_signature_ok, the_signature_error = (
            the_verify_approved_binding_signature(the_payload,
                                                  the_public_key_pem))
        if not the_signature_ok:
            return None, the_signature_error
    return ApprovedBinding(
        the_protocol_revision=the_revision,
        the_protocol_digest=the_digest,
        the_implementation_revision=the_implementation,
        the_source_path=str(the_path.resolve())), ""


# --------------------------------------------------------------------------
# the output-root binding
# --------------------------------------------------------------------------
def the_output_root_is_bound(payload: Mapping[str, Any],
                             requested_root: Path) -> Tuple[bool, str]:
    """Is the requested output root EXACTLY the root the authority binds?

    BOTH PATHS ARE RESOLVED BEFORE COMPARISON. A relative path, a path with a
    trailing separator, a path with a redundant `..` segment and a path with
    a different case on a case-insensitive filesystem all resolve to the same
    location; anything that resolves DIFFERENTLY is REFUSED.
    """
    the_bound = payload.get("the_output_root")
    if not (isinstance(the_bound, str) and the_bound.strip()):
        return False, "the authority does not record an output root"
    try:
        the_bound_resolved = Path(the_bound).resolve()
    except Exception as the_error:
        return False, f"the authority's output root could not be resolved: {the_error}"
    try:
        the_requested_resolved = Path(requested_root).resolve()
    except Exception as the_error:
        return False, f"the requested output root could not be resolved: {the_error}"
    if the_bound_resolved != the_requested_resolved:
        return False, (
            f"the requested output root {the_requested_resolved} is not the root "
            f"the authority binds ({the_bound_resolved}); the authority binds the "
            f"exact location the workload may write to")
    return True, ""


# --------------------------------------------------------------------------
# the full gate
# --------------------------------------------------------------------------
def the_check_authority(path: Path,
                        the_paths: Mapping[str, Path],
                        worker_levels: Sequence[int],
                        repetitions_per_level: int,
                        the_output_root: Path,
                        now: Optional[datetime] = None,
                        ) -> AuthorityCheck:
    """THE COMPLETE GATE.

    An authority is honoured only if its SCHEMA is complete, its EXPIRY has
    not passed, its PLANNED EXECUTIONS are inside its own stated ceiling, its
    OUTPUT ROOT is the exact root the authority binds, every bound IDENTITY
    still matches this workstation, and BOTH REVISION IDENTITIES are real
    commits whose bound files carry the recorded digests.

    **THERE IS NO `verify_identities` SWITCH AND NO WAY TO SKIP ANY OF THIS.**
    The ONLY concession to testing is `the_check_authority_schema_only`,
    which is a SEPARATE function, returns a result that CANNOT carry an
    execution permit, and therefore CANNOT reach the real workload.
    """
    the_authority_path = Path(path)
    if not the_authority_path.exists():
        return AuthorityCheck(False, f"the performance-characterisation "
                                     f"authority {the_authority_path} does not exist")
    try:
        the_payload = json.loads(the_authority_path.read_text(encoding="utf-8"))
    except Exception as the_error:
        return AuthorityCheck(False, f"the authority is not readable JSON: {the_error}")
    if not isinstance(the_payload, Mapping):
        return AuthorityCheck(False, "the authority is not a JSON object")

    the_errors = the_authority_schema_errors(the_payload)
    if the_errors:
        return AuthorityCheck(
            False, "the authority does not establish the complete boundary:\n  - "
                   + "\n  - ".join(the_errors),
            the_authority=dict(the_payload))

    the_expiry_ok, the_expiry_reason = the_authority_expiry_is_valid(
        the_payload, now=now)
    if not the_expiry_ok:
        return AuthorityCheck(False, the_expiry_reason, the_authority=dict(the_payload))

    try:
        the_plan = the_execution_plan(worker_levels, repetitions_per_level)
    except AuthorityBoundError as the_error:
        return AuthorityCheck(False, str(the_error), the_authority=dict(the_payload))

    the_within, the_within_reason = the_plan_is_within_bounds(
        the_plan,
        the_payload["the_permitted_worker_counts"],
        the_payload["the_maximum_workload_executions"])
    if not the_within:
        return AuthorityCheck(False, the_within_reason, the_authority=dict(the_payload),
                              the_plan=the_plan)

    # THE OUTPUT ROOT. THE AUTHORITY BINDS ONE EXACT LOCATION; THE REQUESTED
    # LOCATION MUST RESOLVE TO EXACTLY THAT.
    the_root_ok, the_root_reason = the_output_root_is_bound(
        the_payload, the_output_root)
    if not the_root_ok:
        return AuthorityCheck(False, the_root_reason, the_authority=dict(the_payload),
                              the_plan=the_plan)

    # EVERY BOUND IDENTITY. THERE IS NO WAY TO SKIP THIS.
    the_identities_ok, the_identity_results = the_verify_identities(
        the_payload, the_paths)
    if not the_identities_ok:
        the_mismatches = [
            f"{the_result['the_name']}: expected "
            f"{the_result['the_expected'] or '(none recorded)'}, observed "
            f"{the_result['the_observed'] or '(unavailable)'} "
            f"{the_result['the_error']}".rstrip()
            for the_result in the_identity_results
            if not the_result["the_matches"]]
        return AuthorityCheck(
            False,
            "a bound identity does not match this workstation, so the "
            "authority is INVALID:\n  - " + "\n  - ".join(the_mismatches),
            the_authority=dict(the_payload),
            the_identity_results=the_identity_results,
            the_plan=the_plan)

    # THE EXACT APPROVED REVISIONS. NOT SELF-CONSISTENCY.
    the_repository = Path(the_paths.get("repository", SIR))
    the_binding_path = Path(the_paths.get(
        "approved_binding", SIR / THE_APPROVED_BINDING_RELATIVE_PATH))
    # THE TRUSTED APPROVER PUBLIC KEY. IT IS PROVISIONED **OUTSIDE THE
    # REPOSITORY**. IF IT IS ABSENT, THE BINDING IS **REFUSED**: AN
    # UNANCHORED APPROVAL IS NOT AN APPROVAL, AND THERE IS NO "NO KEY MEANS
    # TRUST EVERYTHING" PATH.
    the_public_key_pem, the_key_error = the_trusted_approver_public_key(
        the_paths)
    if the_public_key_pem is None:
        return AuthorityCheck(False, the_key_error,
                              the_authority=dict(the_payload),
                              the_identity_results=the_identity_results,
                              the_plan=the_plan)
    the_approved, the_binding_error = the_load_approved_binding(
        the_binding_path, the_public_key_pem)
    if the_approved is None:
        return AuthorityCheck(False, the_binding_error,
                              the_authority=dict(the_payload),
                              the_identity_results=the_identity_results,
                              the_plan=the_plan)
    if the_approved.the_protocol_digest != the_payload.get("the_protocol_digest"):
        return AuthorityCheck(
            False,
            "the authority's protocol digest does not match the APPROVED "
            "protocol document digest recorded in the approved binding record",
            the_authority=dict(the_payload),
            the_identity_results=the_identity_results,
            the_plan=the_plan)
    if the_approved.the_protocol_revision != the_payload.get(
            "the_protocol_revision"):
        return AuthorityCheck(
            False,
            f"the authority names protocol revision "
            f"{the_payload.get('the_protocol_revision')}, but the APPROVED "
            f"protocol revision is {the_approved.the_protocol_revision}",
            the_authority=dict(the_payload),
            the_identity_results=the_identity_results,
            the_plan=the_plan)
    the_revisions_ok, the_revision_results = the_verify_revision_bindings(
        the_payload, the_repository, the_approved)
    if not the_revisions_ok:
        the_mismatches = [
            f"{the_result['the_name']}: revision "
            f"{the_result['the_revision'] or '(none recorded)'}, expected "
            f"digest {the_result['the_expected_digest'] or '(none recorded)'}, "
            f"observed at that revision "
            f"{the_result['the_observed_digest_at_revision'] or '(unavailable)'} "
            f"{the_result['the_error']}".rstrip()
            for the_result in the_revision_results
            if not the_result["the_matches"]]
        return AuthorityCheck(
            False,
            "a bound revision identity does not match this repository, so the "
            "authority is INVALID:\n  - " + "\n  - ".join(the_mismatches),
            the_authority=dict(the_payload),
            the_identity_results=the_identity_results,
            the_plan=the_plan,
            the_revision_results=the_revision_results)

    # EVERY BOUNDARY PASSED. MINT THE PERMIT.
    the_permit = ExecutionPermit(
        the_plan=the_plan,
        the_output_root=Path(the_output_root).resolve(),
        the_authority_path=the_authority_path.resolve(),
        the_authority_digest=the_sha256_file(the_authority_path),
        the_identity_results=tuple(the_identity_results),
        the_revision_results=tuple(the_revision_results),
        the_token=_THE_PERMIT_TOKEN)
    return AuthorityCheck(True, "", the_authority=dict(the_payload),
                          the_identity_results=the_identity_results,
                          the_plan=the_plan,
                          the_revision_results=the_revision_results,
                          the_execution_permit=the_permit)


def the_check_authority_schema_only(path: Path,
                                    worker_levels: Sequence[int],
                                    repetitions_per_level: int,
                                    now: Optional[datetime] = None,
                                    ) -> AuthorityCheck:
    """A TEST-ONLY INSPECTION OF THE SCHEMA, EXPIRY AND PLAN.

    **THIS FUNCTION CANNOT REACH THE REAL WORKLOAD.** IT NEVER VERIFIES
    IDENTITIES AND IT NEVER ISSUES AN EXECUTION PERMIT: ITS RESULT ALWAYS
    CARRIES `the_execution_permit = None`, AND `_the_real_capacity` REFUSES A
    PERMIT THAT IS NOT AUTHENTIC.

    IT EXISTS SO THE SCHEMA, EXPIRY AND PLAN RULES CAN BE EXERCISED WITHOUT
    A MATCHING WORKSTATION. IT IS NOT AN AUTHORISATION PATH.
    """
    the_authority_path = Path(path)
    if not the_authority_path.exists():
        return AuthorityCheck(False, f"the performance-characterisation "
                                     f"authority {the_authority_path} does not exist")
    try:
        the_payload = json.loads(the_authority_path.read_text(encoding="utf-8"))
    except Exception as the_error:
        return AuthorityCheck(False, f"the authority is not readable JSON: {the_error}")
    if not isinstance(the_payload, Mapping):
        return AuthorityCheck(False, "the authority is not a JSON object")

    the_errors = the_authority_schema_errors(the_payload)
    if the_errors:
        return AuthorityCheck(
            False, "the authority does not establish the complete boundary:\n  - "
                   + "\n  - ".join(the_errors),
            the_authority=dict(the_payload))

    the_expiry_ok, the_expiry_reason = the_authority_expiry_is_valid(
        the_payload, now=now)
    if not the_expiry_ok:
        return AuthorityCheck(False, the_expiry_reason, the_authority=dict(the_payload))

    try:
        the_plan = the_execution_plan(worker_levels, repetitions_per_level)
    except AuthorityBoundError as the_error:
        return AuthorityCheck(False, str(the_error), the_authority=dict(the_payload))

    the_within, the_within_reason = the_plan_is_within_bounds(
        the_plan,
        the_payload["the_permitted_worker_counts"],
        the_payload["the_maximum_workload_executions"])
    if not the_within:
        return AuthorityCheck(False, the_within_reason, the_authority=dict(the_payload),
                              the_plan=the_plan)

    # NO PERMIT. BY CONSTRUCTION THIS RESULT CANNOT REACH THE WORKLOAD.
    return AuthorityCheck(True, "", the_authority=dict(the_payload),
                          the_identity_results=[], the_plan=the_plan,
                          the_execution_permit=None)
