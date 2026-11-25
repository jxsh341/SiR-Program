"""SLIC-R3 harness: polarity-aware diagnostic runner and population selection.

The PRODUCTION path is R2's runner, imported unchanged: SLIC kernel -> independent
checker -> TrustGate -> certificate. R3 adds analysis only. The R3 executor
asserts that the semantic certificate digests it obtains are IDENTICAL to R2's
frozen digests for the same units -- a direct non-interference proof that the
diagnostic investigation did not modify the reasoning mechanism.

INC-5 discharge: the repeat-pass WORKER verifies the authorization itself, not
only the parent process. A worker invoked without a valid authorization refuses
and writes nothing.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence

SIR = Path("C:/Users/user/SIR program")
if str(SIR) not in sys.path:
    sys.path.insert(0, str(SIR))
if str(SIR / "prototypes/reasoning") not in sys.path:
    sys.path.insert(0, str(SIR / "prototypes/reasoning"))

import slic_r1_harness as R1
import slic_r2_diagnostics as D2
import slic_r2_harness as R2
import slic_r3_polarity as P

R2_PROTOCOL_DIR = SIR / "results/slic_r2_protocol"
R2_RUN_DIR = SIR / "results/slic_r2_run"
R3_PROTOCOL_DIR = SIR / "results/slic_r3_protocol"

SCHEMA_DIAGNOSTICS = "slic-r3-diagnostics-v1"
SCHEMA_PROTOCOL = "slic-r3-preregistration-v1"
SCHEMA_MANIFEST = "slic-r3-unit-manifest-v1"

# The certificate metric names, verbatim from the kernel (INC-2 corrected).
METRIC_NAMES = R2.METRIC_NAMES


def digest(value: Any) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"),
                                     ensure_ascii=False).encode("utf-8")).hexdigest()


def file_sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


# --------------------------------------------------------------- the runner
def run_polarity_diagnostic(unit: Mapping[str, Any], limits: Mapping[str, Any],
                             certificates: Mapping[str, Any]) -> Dict[str, Any]:
    """Run the UNCHANGED production path, then analyse both polarities.

    `certificates` supplies the archived certificate for the unit; the runner
    still re-executes the production path so the non-interference check has
    something to compare against.
    """
    record = R2.run_diagnostic(unit, limits)
    record["arm"] = "polarity"
    certificate = certificates.get(unit["id"])
    analysis = None
    if certificate is not None:
        analysis = P.analyse_certificate(certificate)
        record["polarity_mechanism"] = analysis["mechanism"]
        record["polarity_analysis"] = {
            "query_status": analysis["query"]["status"],
            "query_n_candidate_rules": analysis["query"]["n_candidate_rules"],
            "complement_status": analysis["complement"]["status"],
            "complement_n_candidate_rules": analysis["complement"]["n_candidate_rules"],
            "complement_blocking_kinds": analysis["complement"]["blocking_kinds"],
            "counterfactual_judgment": analysis["counterfactual_judgment"],
            "counterfactual_changes_answer": analysis["counterfactual_changes_answer"],
        }
        record["r2_cause"] = record.get("cause")
    else:
        record["polarity_mechanism"] = "NO_CERTIFICATE"
    record["r2_cause_retained"] = record.get("cause")
    return record


# --------------------------------------------------------- the population
def r2_negated_failures() -> List[str]:
    """R2 failures whose query literal is NEGATED (the INC-4 population).

    Selection reads the R2 frozen evidence and the archived certificates. It
    lives in the protocol GENERATOR, so the diagnostic runner has no label path.
    """
    frozen = json.loads((R2_RUN_DIR / "diagnostics_pass1.json").read_text(encoding="utf-8"))
    negated = []
    for record in frozen["answers"]:
        if record.get("role") != "R1_FAILURE":
            continue
        certificate = archived_certificate(record["id"])
        if certificate is None:
            continue
        query = certificate.get("problem", {}).get("query", {})
        if bool(query.get("neg")):
            negated.append(record["id"])
    return sorted(negated)


def archived_certificate(unit_id: str) -> Optional[Dict[str, Any]]:
    path = R2_RUN_DIR / "certificates" / f"{unit_id.replace('/', '__')}.json"
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def complement_has_candidates(unit_id: str) -> bool:
    certificate = archived_certificate(unit_id)
    if certificate is None:
        return False
    analysis = P.analyse_certificate(certificate)
    return bool(analysis["complement_has_candidates"])


def r2_negated_controls() -> List[str]:
    """R2's negated-query CONTROLS: the complement WAS derivable (positive control)."""
    frozen = json.loads((R2_RUN_DIR / "diagnostics_pass1.json").read_text(encoding="utf-8"))
    out = []
    for record in frozen["answers"]:
        if record.get("role") != "MATCHED_CONTROL":
            continue
        certificate = archived_certificate(record["id"])
        if certificate is None:
            continue
        query = certificate.get("problem", {}).get("query", {})
        if bool(query.get("neg")):
            out.append(record["id"])
    return sorted(out)


def group_units() -> Dict[str, List[str]]:
    """The three preregistered groups.

    A  core: negated-query failures WHOSE COMPLEMENT HAS candidate rules --
       the 25 cases INC-4 identified. The investigation target.
    B  contrast: negated-query failures whose complement has NO candidate rules
       -- the remaining 10. Tests whether the obstacle is candidate discovery.
    C  control: R2's negated-query controls, whose complement WAS derivable.
       A polarity-aware analysis must classify these exactly as R2 did.
    """
    negated = r2_negated_failures()
    core = [u for u in negated if complement_has_candidates(u)]
    contrast = [u for u in negated if not complement_has_candidates(u)]
    control = r2_negated_controls()
    return {"A_CORE": core, "B_CONTRAST": contrast, "C_CONTROL": control}


# ---------------------------------------------------------------- freezing
def freeze_records(records: Sequence[Mapping[str, Any]], path: Path, arm: str) -> str:
    payload = {
        "schema": SCHEMA_DIAGNOSTICS,
        "protocol_version": "slic-r3-v1",
        "arm": arm,
        "answers": sorted([dict(r) for r in records], key=lambda r: r["id"]),
    }
    payload["answers_sha256"] = digest(payload["answers"])
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=1, sort_keys=True, ensure_ascii=False) + "\n",
                    encoding="utf-8")
    return file_sha256(path)


R3_AUTHORIZATION_FIELDS = ("prereg_sha256", "manifest_sha256", "executor_sha256",
                            "harness_sha256", "polarity_sha256", "r2_diagnostics_sha256",
                            "unit_id_set_sha256", "group_id_set_sha256", "population_sha256")


def verify_r3_authorization(record: Mapping[str, Any], expected: Mapping[str, Any]) -> None:
    """Refuse unless EVERY R3-bound digest and count matches.

    This is R3's OWN verifier over R3's OWN field list. It deliberately does not
    delegate to R2's verifier: that one checks R2's fields, and reusing it here
    would silently skip R3's bindings (executor, harness, polarity module, R2
    diagnostics module, unit set, group set, population digest) and crash
    instead of refusing. (The same trap was found and fixed in R2; the R3
    validation suite exists to catch it.)
    """
    if not isinstance(record, Mapping):
        raise R1.AuthorizationRefused("record_present", "authorization record is not an object")
    if record.get("protocol_version") != expected["protocol_version"]:
        raise R1.AuthorizationRefused("protocol_version",
                                       f"record={record.get('protocol_version')} "
                                       f"expected={expected['protocol_version']}")
    if record.get("experiment_execution_authorized") is not True:
        raise R1.AuthorizationRefused("execution_authorized",
                                       f"experiment_execution_authorized="
                                       f"{record.get('experiment_execution_authorized')!r}")
    for field in R3_AUTHORIZATION_FIELDS:
        if record.get(field) != expected[field]:
            raise R1.AuthorizationRefused(field, f"record={record.get(field)!r} "
                                                  f"expected={expected[field]!r}")
    if record.get("n_units") != expected["n_units"]:
        raise R1.AuthorizationRefused("n_units", f"record={record.get('n_units')} "
                                                  f"expected={expected['n_units']}")
    if record.get("scope") != expected["scope"]:
        raise R1.AuthorizationRefused("scope", f"record={record.get('scope')!r} "
                                                f"expected={expected['scope']!r}")


def verify_worker_authorization(record: Mapping[str, Any], expected: Mapping[str, Any]) -> None:
    """The repeat-pass WORKER verifies the authorization itself (INC-5 discharge).

    The parent process also verifies it, but a worker invoked directly must
    refuse on its own authority rather than relying on the parent.
    """
    verify_r3_authorization(record, expected)
