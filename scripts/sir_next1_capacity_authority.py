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
        IdentityBinding("the_host_identity_digest", "host",
                        None,
                        str(the_host.get("the_identity_digest", ""))),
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
# the full gate
# --------------------------------------------------------------------------
def the_check_authority(path: Path,
                        the_paths: Mapping[str, Path],
                        worker_levels: Sequence[int],
                        repetitions_per_level: int,
                        now: Optional[datetime] = None,
                        verify_identities: bool = True,
                        ) -> AuthorityCheck:
    """THE COMPLETE GATE.

    An authority is honoured only if its SCHEMA is complete, its EXPIRY has
    not passed, its PLANNED EXECUTIONS are inside its own stated ceiling, and
    every bound IDENTITY still matches this workstation.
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

    if verify_identities:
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
        return AuthorityCheck(True, "", the_authority=dict(the_payload),
                              the_identity_results=the_identity_results,
                              the_plan=the_plan)

    return AuthorityCheck(True, "", the_authority=dict(the_payload),
                          the_identity_results=[], the_plan=the_plan)
