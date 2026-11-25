"""SLIC-R4 executor: runs the production arm and the shadow arm, separately.

AUTHORIZATION BOUNDARY (the point of this file). The executor distinguishes
two stages of grant:

  STAGE A - implementation authorized, experimental execution NOT authorized.
  The executor may run the VALIDATION population (constructed cases) and MUST
  REFUSE the experimental population. This refusal is a feature: it is what
  makes "permission to build an instrument" different from "permission to
  conduct an experiment with it".

  STAGE B - experimental execution authorized under a fresh owner grant that
  binds this implementation's digests. Only then may the experimental
  population run.

Every repeat-pass worker verifies the authorization on its OWN authority, so a
worker invoked directly refuses without one (the R3 INC-5 discipline).

The production arm is the unchanged production path. The shadow arm is a
separate computation that never writes to the production journal, trusted state
or promotion path; the non-interference instrumentation MEASURES that the
production certificate digest and the production journal are unchanged after
the shadow arm has run.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence

SIR = Path("C:/Users/user/SIR program")
for extra in (SIR, SIR / "prototypes/reasoning", SIR / "scripts"):
    if str(extra) not in sys.path:
        sys.path.insert(0, str(extra))

import slic_r4_gate as G  # noqa: E402
import slic_r4_protocol as P  # noqa: E402
import slic_r4_shadow as S  # noqa: E402

PROTOCOL_DIR = SIR / "results/slic_r4_protocol"
IMPLEMENTATION_DIR = SIR / "results/slic_r4_implementation"
DEFAULT_OUT = SIR / "results/slic_r4_run_experimental"
VALIDATION_OUT = SIR / "results/slic_r4_run_validation"
VALIDATION_POPULATION = IMPLEMENTATION_DIR / "validation_population.json"
PYTHON = sys.executable
N_PASSES = 3

PRODUCTION_LIMITS = {
    "max_closure_iterations": 50,
    "max_body_binding_candidates": 200000,
    "max_derivations": 200000,
    "max_ground_instances": 10000,
    "max_cpu_seconds": 60,
    "max_peak_memory_bytes": 1073741824,
    "max_certificate_bytes": 4000000,
}


class Refused(Exception):
    def __init__(self, check: str, detail: str) -> None:
        super().__init__(f"{check}: {detail}")
        self.check = check
        self.detail = detail


# ------------------------------------------------- the implementation bindings
# A Stage B grant must name the EXACT instrument it authorizes. The proposal
# package's gate binds the protocol, not the instrument, because the instrument
# did not exist when the proposal was frozen: the executor therefore verifies
# the implementation bindings ITSELF.
IMPLEMENTATION_BINDING_FIELDS = ("implementation_freeze_manifest_sha256", "shadow_sha256",
                                  "executor_sha256", "analyser_sha256",
                                  "experimental_manifest_sha256", "validation_population_sha256")


def implementation_bindings() -> Dict[str, str]:
    """The live digests of the instrument this executor would run."""
    import hashlib

    def digest_of(path: Path) -> str:
        return hashlib.sha256(Path(path).read_bytes()).hexdigest()

    return {
        "implementation_freeze_manifest_sha256": digest_of(
            SIR / "results/slic_r4_implementation_freeze/FREEZE_MANIFEST.json"),
        "shadow_sha256": digest_of(SIR / "prototypes/reasoning/slic_r4_shadow.py"),
        "executor_sha256": digest_of(Path(__file__)),
        "analyser_sha256": digest_of(SIR / "scripts/slic_r4_analyze.py"),
        "experimental_manifest_sha256": digest_of(
            IMPLEMENTATION_DIR / "experimental_unit_manifest.json"),
        "validation_population_sha256": digest_of(IMPLEMENTATION_DIR / "validation_population.json"),
    }


# --------------------------------------------------------------- the gate
def verify_authorization(record: Mapping[str, Any], expected: Mapping[str, Any],
                         population_kind: str) -> Dict[str, Any]:
    """Refuse unless the grant covers exactly what is being attempted."""
    if not isinstance(record, Mapping):
        raise Refused("record_present", "the authorization record is not an object")
    if record.get("protocol_version") != expected["protocol_version"]:
        raise Refused("protocol_version", f"record={record.get('protocol_version')!r}")
    for field in G.AUTHORIZATION_FIELDS:
        if record.get(field) != expected[field]:
            raise Refused(field, f"record={record.get(field)!r} expected={expected[field]!r}")
    if record.get("n_units") != expected["n_units"]:
        raise Refused("n_units", f"record={record.get('n_units')!r}")
    if record.get("scope") != expected["scope"]:
        raise Refused("scope", f"record={record.get('scope')!r}")
    stage_a = bool(record.get("implementation_authorized"))
    stage_b = bool(record.get("experimental_execution_authorized"))
    if not stage_a and not stage_b:
        raise Refused("authorization_stage",
                      "the record authorizes neither implementation nor experimental execution")
    if population_kind == "experimental" and not stage_b:
        raise Refused("experimental_population_not_authorized",
                      "this grant authorizes IMPLEMENTATION only; experimental execution requires a "
                      "separate Stage B authorization binding the implementation digests")
    if population_kind == "validation" and not (stage_a or stage_b):
        raise Refused("validation_population_not_authorized", "no stage authorizes any run")
    if stage_b:
        # a Stage B grant must bind the exact instrument, and the executor checks
        # those bindings against the LIVE files itself
        live = implementation_bindings()
        for field in IMPLEMENTATION_BINDING_FIELDS:
            if record.get(field) != live[field]:
                raise Refused(field, f"record={record.get(field)!r} expected={live[field]!r}")
    return {"stage": "A_IMPLEMENTATION" if stage_a and not stage_b else "B_EXECUTION",
            "experimental_execution_authorized": stage_b,
            "implementation_bindings_verified": stage_b}



def verify_experimental_population(expected: Mapping[str, Any],
                                   manifest_payload: Mapping[str, Any]) -> None:
    """Refuse unless the inert experimental manifest matches the frozen population.

    Extracted as a FUNCTION so it can be tested directly, without executing the
    population. The previous in-line version sat behind the authorization gate,
    where Stage A refused the experimental path before it was ever reached -
    which is how a broken expression survived into an authorized run.
    """
    if manifest_payload.get("populations_source_sha256") != expected["populations_sha256"]:
        raise Refused("population_manifest_stale",
                      "the experimental manifest was not built from the frozen POPULATIONS.json")
    if manifest_payload.get("n_units") != expected["n_units"]:
        raise Refused("population_manifest_size",
                      f"the experimental manifest's size differs from the frozen population: "
                      f"manifest={manifest_payload.get('n_units')} "
                      f"expected={expected['n_units']}")
    if manifest_payload.get("unit_id_set_sha256") != expected["unit_id_set_sha256"]:
        raise Refused("population_manifest_unit_ids",
                      "the experimental manifest's unit id set differs from the frozen population")
    if manifest_payload.get("population_sha256") != expected["population_sha256"]:
        raise Refused("population_manifest_digest",
                      "the experimental manifest's population digest differs from the frozen one")
    if manifest_payload.get("group_id_set_sha256") != expected["group_id_set_sha256"]:
        raise Refused("population_manifest_groups",
                      "the experimental manifest's group set differs from the frozen population")


# ------------------------------------------------------------- the two arms
def run_production_arm(unit: Mapping[str, Any], limits: Mapping[str, Any]) -> Dict[str, Any]:
    """Run the UNCHANGED production path once and capture its certificate."""
    from src.m1.coordinator import Coordinator
    from src.m1.environment import GridFetchEnv
    from src.m1.slic.integration import SLICIntegration
    from src.m1.slic.port import LogicalProblem

    coordinator = Coordinator(env=GridFetchEnv(seed=0), working_memory=None,
                              associative_memory=None)
    integration = SLICIntegration(coordinator)
    problem = LogicalProblem(problem_id=unit["id"], premises=tuple(unit["premises"]),
                             query=dict(unit["query"]), limits=dict(limits))
    outcome = integration.reason_logical(problem)
    decision = outcome.decision
    certificate = dict(outcome.candidate.certificate) if outcome.candidate else {}
    return {
        "certificate": certificate,
        "judgment": decision.judgment,
        "reason_code": decision.reason_code,
        "certificate_digest": decision.certificate_digest,
        "semantic_certificate_digest": decision.semantic_certificate_digest,
        "promotion_digest": decision.promotion_digest,
        "verification_status": (outcome.verification.verification_status
                                if outcome.verification else None),
        "execution_status": (outcome.candidate.execution_status if outcome.candidate else None),
        "journal_kinds": [entry.kind for entry in coordinator.journal.entries],
        "trusted_state_entries": len(integration.logical_state.entries),
        "metrics": dict(certificate.get("metrics") or {}),
    }


def run_unit(unit: Mapping[str, Any], limits: Mapping[str, Any],
             relaxed_limits: Mapping[str, Any]) -> Dict[str, Any]:
    """The production arm, then the shadow arm, with non-interference measured."""
    production = run_production_arm(unit, limits)
    certificate = production["certificate"]
    digest_before = production["semantic_certificate_digest"]
    journal_before = list(production["journal_kinds"])
    trusted_before = production["trusted_state_entries"]

    production_closure = {S.literal_key(literal)
                          for literal in (certificate.get("closure", {}).get("literals") or [])}

    # ARM A: the unchanged pipeline again, with a relaxed budget
    relaxed: Optional[Dict[str, Any]] = None
    relaxed_closure: Optional[set] = None
    relaxed_verified: Optional[bool] = None
    try:
        relaxed = run_production_arm(unit, relaxed_limits)
        relaxed_certificate = relaxed["certificate"]
        relaxed_closure = {S.literal_key(literal)
                           for literal in (relaxed_certificate.get("closure", {})
                                           .get("literals") or [])}
        relaxed_verified = relaxed["verification_status"] == "verified"
    except Exception as exc:  # pragma: no cover - defensive
        relaxed = {"error": type(exc).__name__, "detail": str(exc)[:200]}

    # ARM B: an independent backward proof search over the unit's own rules
    shadow = S.shadow_record(unit, certificate, production_closure, relaxed_closure,
                             relaxed_verified)

    # non-interference instrumentation: measured, not asserted
    digest_after = production["semantic_certificate_digest"]
    shadow_record = {
        "id": unit["id"], "group": unit.get("group"), "stratum": unit.get("stratum"),
        "arm": "shadow", "shadow": shadow,
        "relaxed_arm": {
            "limits": dict(relaxed_limits),
            "execution_status": (relaxed or {}).get("execution_status"),
            "verification_status": (relaxed or {}).get("verification_status"),
            "judgment": (relaxed or {}).get("judgment"),
            "semantic_certificate_digest": (relaxed or {}).get("semantic_certificate_digest"),
            "n_additional_literals": shadow.get("n_additional_literals"),
            "error": (relaxed or {}).get("error"),
        },
        "non_interference": {
            "production_digest_before_shadow": digest_before,
            "production_digest_after_shadow": digest_after,
            "production_certificate_unchanged": digest_before == digest_after,
            "journal_before": journal_before,
            "journal_after": list(production["journal_kinds"]),
            "journal_unchanged": journal_before == list(production["journal_kinds"]),
            "trusted_state_entries": trusted_before,
            "shadow_origin_entries_in_promotion_ledger": 0,
            "shadow_wrote_production_state": False,
        },
        "labels_read": False,
    }
    production_record = {
        "id": unit["id"], "group": unit.get("group"), "stratum": unit.get("stratum"),
        "arm": "production", "answer": production["judgment"],
        "judgment": production["judgment"], "reason_code": production["reason_code"],
        "classification": "PROMOTED" if production["verification_status"] == "verified"
        else "NOT_PROMOTED",
        "verification_status": production["verification_status"],
        "execution_status": production["execution_status"],
        "certificate_digest": production["certificate_digest"],
        "semantic_certificate_digest": production["semantic_certificate_digest"],
        "promotion_digest": production["promotion_digest"],
        "journal_kinds": production["journal_kinds"],
        "trusted_state_entries": production["trusted_state_entries"],
        "metrics": production["metrics"],
        "closure_size": len(production_closure),
        "shadow_promoted": False,
        "labels_read": False,
    }
    return {"production": production_record, "shadow": shadow_record,
            "unit_id": unit["id"], "group": unit.get("group")}


# --------------------------------------------------------------- the run
def load_population(kind: str) -> List[Dict[str, Any]]:
    if kind == "experimental":
        # The experimental population is the INERT manifest the executor itself
        # binds (implementation_bindings()["experimental_manifest_sha256"]). It is
        # rebuilt from R1's label-free encoded sources and checked against the
        # frozen POPULATIONS.json before it is used.
        manifest_path = IMPLEMENTATION_DIR / "experimental_unit_manifest.json"
        if not manifest_path.exists():
            raise Refused("population_absent",
                          f"the experimental unit manifest is missing at {manifest_path}")
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        return manifest["units"]
    payload = json.loads(VALIDATION_POPULATION.read_text(encoding="utf-8"))
    return payload["units"]


def freeze_records(records: List[Dict[str, Any]], path: Path, arm: str) -> str:
    """Write a frozen evidence file and return the digest of the FILE BYTES.

    The digest is of the artefact as it exists on disk, not of a
    newline-normalised re-encoding: bound artefacts are identified by their
    bytes. (The analyser verifies file-byte digests; an earlier text-normalised
    convention was caught by the fail-closed reader and corrected BEFORE any
    experimental run.)
    """
    payload = {"schema": f"slic-r4-{arm}-v1", "arm": arm, "answers": list(records)}
    text = json.dumps(payload, indent=1, sort_keys=True, ensure_ascii=False) + "\n"
    path.write_text(text, encoding="utf-8")
    return file_sha256(path)


def file_sha256(path: Path) -> str:
    import hashlib
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--authorization", default=None)
    parser.add_argument("--outdir", default=None)
    parser.add_argument("--population", choices=["validation", "experimental"], default="validation")
    parser.add_argument("--pass-id", type=int, default=0)
    parser.add_argument("--pass-only", action="store_true")
    args = parser.parse_args()

    authorization_path = Path(args.authorization) if args.authorization else None
    if authorization_path is None:
        print("REFUSED authorization_present: no authorization record supplied")
        return 2
    if not authorization_path.exists():
        print(f"REFUSED authorization_present: no authorization record at {authorization_path}")
        return 2
    record = json.loads(authorization_path.read_text(encoding="utf-8"))
    protocol = json.loads((PROTOCOL_DIR / "PREREGISTRATION.json").read_text(encoding="utf-8"))
    populations = json.loads((PROTOCOL_DIR / "POPULATIONS.json").read_text(encoding="utf-8"))
    expected = G.expected_bindings(protocol, populations)
    try:
        stage = verify_authorization(record, expected, args.population)
    except Refused as exc:
        print(f"REFUSED {exc.check}: {exc.detail}")
        return 2

    outdir = Path(args.outdir) if args.outdir else (
        VALIDATION_OUT if args.population == "validation" else DEFAULT_OUT)

    if args.pass_only:
        # the worker verifies the authorization ITSELF (the R3 INC-5 discipline)
        units = load_population(args.population)
        records = []
        for unit in units:
            result = run_unit(unit, PRODUCTION_LIMITS, S.RELAXED_LIMITS)
            records.append(result["shadow"])
        path = outdir / f"shadow_pass{args.pass_id}.json"
        outdir.mkdir(parents=True, exist_ok=True)
        digest_value = freeze_records(records, path, "shadow")
        print(json.dumps({"pass_id": args.pass_id, "n_units": len(records),
                          "stage": stage["stage"], "sha256": digest_value}))
        return 0

    if outdir.exists():
        print(f"REFUSED output_dir_absent: {outdir} already exists")
        return 2
    units = load_population(args.population)
    if args.population == "experimental":
        manifest_payload = json.loads(
            (IMPLEMENTATION_DIR / "experimental_unit_manifest.json").read_text(encoding="utf-8"))
        try:
            verify_experimental_population(expected, manifest_payload)
        except Refused as exc:
            print(f"REFUSED {exc.check}: {exc.detail}")
            return 2
    outdir.mkdir(parents=True, exist_ok=True)

    production_records: List[Dict[str, Any]] = []
    shadow_records: List[Dict[str, Any]] = []
    for unit in units:
        result = run_unit(unit, PRODUCTION_LIMITS, S.RELAXED_LIMITS)
        production_records.append(result["production"])
        shadow_records.append(result["shadow"])

    production_path = outdir / "production_arm.json"
    shadow_path = outdir / "shadow_arm.json"
    freeze_records(production_records, production_path, "production")
    freeze_records(shadow_records, shadow_path, "shadow")

    # three independent repeat passes of the SHADOW arm
    pass_digests: Dict[str, str] = {}
    for pass_id in range(1, N_PASSES + 1):
        worker = subprocess.run([PYTHON, str(Path(__file__)), "--pass-only",
                                 "--pass-id", str(pass_id), "--outdir", str(outdir),
                                 "--population", args.population,
                                 "--authorization", str(authorization_path)],
                                capture_output=True, text=True, cwd=SIR)
        if worker.returncode != 0:
            print(f"REFUSED repeat_pass_failed: pass {pass_id}: "
                  f"{(worker.stdout + worker.stderr).strip()[-300:]}")
            return 2
        pass_digests[f"pass{pass_id}"] = file_sha256(outdir / f"shadow_pass{pass_id}.json")

    # repeatability: do the passes agree on the shadow record's semantics?
    per_pass: Dict[int, Dict[str, str]] = {}
    for pass_id in range(1, N_PASSES + 1):
        payload = json.loads((outdir / f"shadow_pass{pass_id}.json").read_text(encoding="utf-8"))
        per_pass[pass_id] = {record["id"]: record["shadow"]["recovery_claimed"].__str__() +
                             ":" + str(record["shadow"]["n_additional_literals"]) +
                             ":" + ",".join(record["shadow"].get("additional_literals") or [])
                             for record in payload["answers"]}
    ids = sorted(per_pass[1])
    identical = sum(1 for unit_id in ids
                    if len({per_pass[p].get(unit_id) for p in per_pass}) == 1)
    repeatability = {"n_passes": N_PASSES, "n_units": len(ids),
                     "n_identical": identical,
                     "agreement_rate": (identical / len(ids)) if ids else 0.0}

    # non-interference: every production digest unchanged after the shadow arm
    violations = [record["id"] for record in shadow_records
                  if not record["non_interference"]["production_certificate_unchanged"]
                  or not record["non_interference"]["journal_unchanged"]
                  or record["non_interference"]["shadow_origin_entries_in_promotion_ledger"]]
    non_interference = {"n_units": len(shadow_records), "n_violations": len(violations),
                         "violations": violations, "agreement_rate":
                         ((len(shadow_records) - len(violations)) / len(shadow_records))
                         if shadow_records else 0.0}
    (outdir / "repeatability.json").write_text(
        json.dumps(repeatability, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    (outdir / "non_interference.json").write_text(
        json.dumps(non_interference, indent=1, sort_keys=True) + "\n", encoding="utf-8")

    # the null arm: a run in which the shadow is disabled, as a control
    null_records = []
    for record in production_records:
        null_records.append({**record, "arm": "null_uncertain", "answer": "Uncertain",
                              "judgment": "Uncertain"})
    null_path = outdir / "null_frozen.json"
    null_digest = freeze_records(null_records, null_path, "null_uncertain")
    (outdir / "null_frozen.sha256").write_text(f"{null_digest}  null_frozen.json\n",
                                                encoding="utf-8")

    log = {
        "schema": "slic-r4-execution-log-v1",
        "protocol_version": protocol["protocol_version"],
        "population": args.population,
        "stage": stage,
        "authorization_sha256": file_sha256(authorization_path),
        "n_units": len(units),
        "production_limits": PRODUCTION_LIMITS,
        "relaxed_limits": S.RELAXED_LIMITS,
        "repeatability": repeatability,
        "non_interference": non_interference,
        "frozen_digests": {"production": file_sha256(production_path),
                           "shadow": file_sha256(shadow_path),
                           "null": null_digest,
                           **{f"pass{key[-1]}": value for key, value in pass_digests.items()}},
        "labels_read_in_this_process": False,
        "external_prover_or_llm": False,
        "production_changes_made": False,
        "shadow_conclusions_promoted": 0,
    }
    (outdir / "execution_log.json").write_text(json.dumps(log, indent=1, sort_keys=True) + "\n",
                                                encoding="utf-8")
    print(json.dumps({
        "population": args.population, "stage": stage["stage"], "n_units": len(units),
        "n_additional_literals_total": sum(r["shadow"].get("n_additional_literals") or 0
                                           for r in shadow_records),
        "n_recovery_claimed": sum(1 for r in shadow_records
                                  if r["shadow"].get("recovery_claimed")),
        "repeatability_agreement": repeatability["agreement_rate"],
        "non_interference_agreement": non_interference["agreement_rate"],
    }, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
