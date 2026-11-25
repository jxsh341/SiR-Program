"""SLIC-R3 execution: the authorization-gated polarity-aware diagnostic run.

INC-5 DISCHARGE: the repeat-pass WORKER verifies the authorization on its own
authority. A worker invoked without a valid authorization refuses and writes
nothing; it does not rely on the parent process.

INC-3 CARRY-FORWARD: the reader accepts the frozen digest from the sidecar OR
from the executor's authoritative record (execution_log.json -> frozen_digests),
and always refuses on a mismatch.

Order of operations:
  1. verify the authorization (parent AND, for workers, independently);
  2. refuse if the output directory already exists;
  3. rebuild the population and require EXACT equality with the manifest;
  4. run THREE INDEPENDENT PROCESS executions of the diagnostic arm;
  5. run the null arm;
  6. FREEZE every arm's answers and digests;
  7. compare the semantic certificate digests with R2's frozen digests
     (the non-interference check).
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List

SIR = Path("C:/Users/user/SIR program")
sys.path.insert(0, str(SIR))
sys.path.insert(0, str(SIR / "prototypes/reasoning"))

import slic_r1_harness as R1
import slic_r2_harness as R2
import slic_r3_harness as R3

PROTOCOL_DIR = SIR / "results/slic_r3_protocol"
DEFAULT_OUT = SIR / "results/slic_r3_run"
AUTHORIZATION_TEMPLATE = SIR / "authorization/slic_r3_execution_authorization_TEMPLATE_2026-11-25.json"
PYTHON = sys.executable
N_PASSES = 3


def expected_bindings(manifest: Dict[str, Any], protocol: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "protocol_version": protocol["protocol_version"],
        "prereg_sha256": R1.file_sha256(PROTOCOL_DIR / "PREREGISTRATION.json"),
        "manifest_sha256": R1.file_sha256(PROTOCOL_DIR / "UNIT_MANIFEST.json"),
        "executor_sha256": R1.file_sha256(Path(__file__)),
        "harness_sha256": R1.file_sha256(SIR / "prototypes/reasoning/slic_r3_harness.py"),
        "polarity_sha256": R1.file_sha256(SIR / "prototypes/reasoning/slic_r3_polarity.py"),
        "r2_diagnostics_sha256": R1.file_sha256(SIR / "prototypes/reasoning/slic_r2_diagnostics.py"),
        "unit_id_set_sha256": manifest["unit_id_set_sha256"],
        "group_id_set_sha256": manifest["group_id_set_sha256"],
        "population_sha256": R1.digest([u["problem_sha256"] for u in manifest["units"]]),
        "n_units": manifest["n_units"],
        "scope": "slic-r3-polarity-aware-derivation-analysis",
    }


def rebuild_units(manifest_units: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Rebuild the R3 units from R2's frozen encodings + the manifest."""
    # R1's manifest is the canonical unit metadata (it carries suite/family/
    # depth); R3's manifest is checked against it by the problem digest.
    r1_manifest = json.loads((R3.R2_PROTOCOL_DIR.parent / "slic_r1_protocol" /
                              "UNIT_MANIFEST.json").read_text(encoding="utf-8"))
    r2_units = R1.build_units_from_manifest(r1_manifest["units"])
    by_id = {u["id"]: u for u in r2_units}
    out = []
    for entry in manifest_units:
        unit = by_id.get(entry["id"])
        if unit is None:
            raise R1.PopulationRefused("unit_missing", entry["id"])
        actual = R1.digest({"premises": unit["premises"], "query": unit["query"]})
        if actual != entry["problem_sha256"]:
            raise R1.PopulationRefused("problem_digest_mismatch",
                                       f"{entry['id']} source={actual} "
                                       f"manifest={entry['problem_sha256']}")
        out.append({"id": entry["id"], "group": entry["group"], "stratum": entry["stratum"],
                    "family": entry["family"], "depth": entry["depth"],
                    "premises": unit["premises"], "query": unit["query"]})
    return out


def archived_certificates() -> Dict[str, Any]:
    certificates = {}
    for path in sorted((R3.R2_RUN_DIR / "certificates").glob("*.json")):
        payload = json.loads(path.read_text(encoding="utf-8"))
        certificates[payload.get("problem", {}).get("query", {}).get("pred", path.stem)] = payload
    return certificates


def load_certificates_by_unit(manifest_units: List[Dict[str, Any]]) -> Dict[str, Any]:
    certificates: Dict[str, Any] = {}
    for entry in manifest_units:
        certificate = R3.archived_certificate(entry["id"])
        if certificate is not None:
            certificates[entry["id"]] = certificate
    return certificates


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--authorization", default=str(AUTHORIZATION_TEMPLATE))
    parser.add_argument("--outdir", default=str(DEFAULT_OUT))
    parser.add_argument("--pass-id", type=int, default=0)
    parser.add_argument("--pass-only", action="store_true",
                        help="internal: repeat-pass worker; verifies the authorization ITSELF")
    args = parser.parse_args()
    outdir = Path(args.outdir)
    protocol = json.loads((PROTOCOL_DIR / "PREREGISTRATION.json").read_text(encoding="utf-8"))
    manifest = json.loads((PROTOCOL_DIR / "UNIT_MANIFEST.json").read_text(encoding="utf-8"))
    expected = expected_bindings(manifest, protocol)

    # ---- the WORKER verifies the authorization independently (INC-5) -----
    if args.pass_only:
        authorization_path = Path(args.authorization)
        if not authorization_path.exists():
            print(f"REFUSED authorization_present: worker has no authorization at "
                  f"{authorization_path}")
            return 2
        record = json.loads(authorization_path.read_text(encoding="utf-8"))
        try:
            R3.verify_worker_authorization(record, expected)
        except R1.AuthorizationRefused as exc:
            print(f"REFUSED {exc.check}: {exc.detail}")
            return 2
        units = rebuild_units(manifest["units"])
        certificates = load_certificates_by_unit(manifest["units"])
        # The limits are R1's frozen limits: R2's preregistration carries none,
        # and R2's executor resolved them from R1 exactly as here.
        limits = protocol.get("limits") or json.loads(
            (SIR / "results/slic_r1_protocol/PREREGISTRATION.json")
            .read_text(encoding="utf-8"))["limits"]
        records = []
        for unit in units:
            record_out = R3.run_polarity_diagnostic(unit, limits, certificates)
            records.append(record_out)
        path = outdir / f"diagnostics_pass{args.pass_id}.json"
        R3.freeze_records(records, path, "polarity")
        print(json.dumps({"pass_id": args.pass_id, "n_units": len(records),
                          "sha256": R1.file_sha256(path)}))
        return 0

    # ---- parent: the authorization gate ------------------------------------
    authorization_path = Path(args.authorization)
    if not authorization_path.exists():
        print(f"REFUSED authorization_present: no authorization record at {authorization_path}")
        return 2
    record = json.loads(authorization_path.read_text(encoding="utf-8"))
    try:
        R3.verify_worker_authorization(record, expected)
    except R1.AuthorizationRefused as exc:
        print(f"REFUSED {exc.check}: {exc.detail}")
        return 2

    if outdir.exists():
        print(f"REFUSED output_dir_absent: {outdir} already exists")
        return 2

    try:
        units = rebuild_units(manifest["units"])
    except R1.PopulationRefused as exc:
        print(f"REFUSED {exc.check}: {exc.detail}")
        return 2
    if R1.digest(sorted(u["id"] for u in units)) != expected["unit_id_set_sha256"]:
        print("REFUSED unit_id_set_sha256: rebuilt population differs from the manifest")
        return 2

    outdir.mkdir(parents=True)

    # ---- three INDEPENDENT PROCESS executions -------------------------------
    pass_digests: Dict[str, str] = {}
    for pass_id in range(1, N_PASSES + 1):
        worker = subprocess.run([PYTHON, str(Path(__file__)), "--pass-only",
                                 "--pass-id", str(pass_id), "--outdir", str(outdir),
                                 "--authorization", str(authorization_path)],
                                capture_output=True, text=True, cwd=SIR)
        if worker.returncode != 0:
            print(f"REFUSED repeat_pass_failed: pass {pass_id}: "
                  f"{(worker.stdout + worker.stderr).strip()[-300:]}")
            return 2
        pass_digests[f"pass{pass_id}"] = R1.file_sha256(outdir / f"diagnostics_pass{pass_id}.json")

    # ---- null arm -----------------------------------------------------------
    null_records = []
    for unit in units:
        record_out = {"id": unit["id"], "group": unit["group"], "stratum": unit["stratum"],
                      "family": unit["family"], "depth": unit["depth"], "answer": "Uncertain",
                      "judgment": "Uncertain", "classification": "NULL_ARM", "cause": None,
                      "polarity_mechanism": None, "analysis": None, "soundness": None,
                      "metrics": {}, "saturation_checked": None, "limit_counter": None,
                      "semantic_certificate_digest": None, "certificate_digest": None,
                      "verification_status": None, "promotion_digest": None,
                      "execution_status": None, "reason_code": None, "journal_kinds": None,
                      "trusted_state_entries": None, "expected_judgment": None}
        record_out["arm"] = "null_uncertain"
        null_records.append(record_out)
    null_path = outdir / "null_frozen.json"
    null_sha = R3.freeze_records(null_records, null_path, "null_uncertain")
    (outdir / "null_frozen.sha256").write_text(f"{null_sha}  null_frozen.json\n", encoding="utf-8")

    # ---- repeatability and non-interference ---------------------------------
    r2_frozen = json.loads((R3.R2_RUN_DIR / "diagnostics_pass1.json").read_text(encoding="utf-8"))
    r2_digests = {r["id"]: r.get("semantic_certificate_digest") for r in r2_frozen["answers"]}
    per_pass: Dict[int, Dict[str, str]] = {}
    for pass_id in range(1, N_PASSES + 1):
        payload = json.loads((outdir / f"diagnostics_pass{pass_id}.json").read_text(encoding="utf-8"))
        per_pass[pass_id] = {r["id"]: r.get("semantic_certificate_digest")
                             for r in payload["answers"]}
    ids = sorted(per_pass[1])
    identical = sum(1 for unit_id in ids if len({per_pass[p].get(unit_id) for p in per_pass}) == 1)
    non_interference = sum(1 for unit_id in ids
                           if per_pass[1].get(unit_id) == r2_digests.get(unit_id))
    repeatability = {
        "n_passes": N_PASSES, "n_units": len(ids),
        "n_identical_semantic_digests": identical,
        "agreement_rate": (identical / len(ids)) if ids else 0.0,
        "pass_file_sha256": pass_digests,
        "note": ("the semantic certificate digest excludes CPU and memory telemetry, so identity "
                 "here means the same logical derivation, not the same byte sequence"),
    }
    interference = {
        "n_units": len(ids),
        "n_identical_to_r2": non_interference,
        "agreement_rate": (non_interference / len(ids)) if ids else 0.0,
        "r2_diagnostics_sha256": R1.file_sha256(R3.R2_RUN_DIR / "diagnostics_pass1.json"),
        "note": ("R3 imports R2's production runner unchanged; this compares R3's re-execution "
                 "with R2's frozen digests to prove the reasoning mechanism was not modified"),
    }
    (outdir / "repeatability.json").write_text(
        json.dumps(repeatability, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    (outdir / "non_interference.json").write_text(
        json.dumps(interference, indent=1, sort_keys=True) + "\n", encoding="utf-8")

    payload1 = json.loads((outdir / "diagnostics_pass1.json").read_text(encoding="utf-8"))
    log = {
        "schema": "slic-r3-execution-log-v1",
        "protocol_version": protocol["protocol_version"],
        "n_diagnostic_units": len(units),
        "n_independent_executions": N_PASSES,
        "classification_counts": _counts(r["classification"] for r in payload1["answers"]),
        "mechanism_counts": _counts(r.get("polarity_mechanism") for r in payload1["answers"]),
        "r2_cause_counts_retained": _counts(r.get("r2_cause") for r in payload1["answers"]),
        "repeatability": repeatability,
        "non_interference": interference,
        "frozen_digests": {"pass1": pass_digests["pass1"], "pass2": pass_digests["pass2"],
                           "pass3": pass_digests["pass3"], "null": null_sha},
        "labels_read_in_this_process": False,
        "substrate": "none (working_memory=None, associative_memory=None)",
        "external_prover_or_llm": False,
        "inc5_discharged": True,
        "authorization_sha256": R1.file_sha256(authorization_path),
        "bindings": expected,
    }
    (outdir / "execution_log.json").write_text(
        json.dumps(log, indent=1, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({"diagnostic_units": len(units),
                      "classification_counts": log["classification_counts"],
                      "mechanism_counts": log["mechanism_counts"],
                      "repeatability_agreement": repeatability["agreement_rate"],
                      "non_interference_agreement": interference["agreement_rate"]}, indent=1))
    return 0


def _counts(values) -> Dict[str, int]:
    out: Dict[str, int] = {}
    for value in values:
        out[str(value)] = out.get(str(value), 0) + 1
    return dict(sorted(out.items()))


if __name__ == "__main__":
    raise SystemExit(main())
