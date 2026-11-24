"""SLIC-R2 execution: the authorization-gated diagnostic run.

BOUNDARY: this module imports only the R1/R2 harness and the diagnostics
module; neither reads a benchmark label. The analysis script is separate.

Order of operations is fixed by the protocol:
  1. verify the authorization against the frozen R2 package (refuse otherwise);
  2. refuse if the output directory already exists;
  3. rebuild the population and require EXACT equality with the manifest;
  4. run THREE INDEPENDENT PROCESS executions of the diagnostic arm;
  5. run the constructed suite and the null arm;
  6. FREEZE every arm's answers and digests.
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

PROTOCOL_DIR = SIR / "results/slic_r2_protocol"
DEFAULT_OUT = SIR / "results/slic_r2_run"
AUTHORIZATION_TEMPLATE = SIR / "authorization/slic_r2_execution_authorization_TEMPLATE_2026-11-25.json"
PYTHON = sys.executable
N_PASSES = 3


def expected_bindings(manifest: Dict[str, Any], protocol: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "protocol_version": protocol["protocol_version"],
        "prereg_sha256": R1.file_sha256(PROTOCOL_DIR / "PREREGISTRATION.json"),
        "manifest_sha256": R1.file_sha256(PROTOCOL_DIR / "UNIT_MANIFEST.json"),
        "suite_sha256": R1.file_sha256(PROTOCOL_DIR / "SUITE.json"),
        "executor_sha256": R1.file_sha256(Path(__file__)),
        "harness_sha256": R1.file_sha256(SIR / "prototypes/reasoning/slic_r2_harness.py"),
        "diagnostics_sha256": R1.file_sha256(SIR / "prototypes/reasoning/slic_r2_diagnostics.py"),
        "unit_id_set_sha256": manifest["unit_id_set_sha256"],
        "population_sha256": R1.digest([u["problem_sha256"] for u in manifest["units"]]),
        "n_units": manifest["n_units"],
        "scope": "slic-r2-completeness-failure-analysis",
    }


def rebuild_units(manifest_units: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Rebuild the diagnostic units from the frozen R1 encodings + the manifest."""
    r1_manifest = json.loads((R2.R1_PROTOCOL_DIR / "UNIT_MANIFEST.json").read_text(encoding="utf-8"))
    r1_units = R1.build_units_from_manifest(r1_manifest["units"])
    by_id = {u["id"]: u for u in r1_units}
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
        out.append({"id": entry["id"], "stratum": entry["stratum"], "family": entry["family"],
                    "depth": entry["depth"], "role": entry["role"],
                    "premises": unit["premises"], "query": unit["query"]})
    return out


def suite_units() -> List[Dict[str, Any]]:
    suite = json.loads((PROTOCOL_DIR / "SUITE.json").read_text(encoding="utf-8"))
    return [{"id": case["id"], "stratum": "SUITE", "family": case["family"], "depth": None,
             "role": "CONSTRUCTED", "expected_judgment": case["expected_judgment"],
             "premises": case["premises"], "query": case["query"]} for case in suite["cases"]]


def run_pass(units: List[Dict[str, Any]], limits: Dict[str, Any], arm: str) -> List[Dict[str, Any]]:
    records = []
    for unit in units:
        record = R2.run_diagnostic(unit, limits)
        record["arm"] = arm
        records.append(record)
    return records


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--authorization", default=str(AUTHORIZATION_TEMPLATE))
    parser.add_argument("--outdir", default=str(DEFAULT_OUT))
    parser.add_argument("--pass-id", type=int, default=0,
                        help="internal: run one repeat pass and write its file")
    parser.add_argument("--pass-only", action="store_true",
                        help="internal: repeat-pass worker mode")
    args = parser.parse_args()
    outdir = Path(args.outdir)
    protocol = json.loads((PROTOCOL_DIR / "PREREGISTRATION.json").read_text(encoding="utf-8"))
    manifest = json.loads((PROTOCOL_DIR / "UNIT_MANIFEST.json").read_text(encoding="utf-8"))
    limits = protocol.get("limits", {})
    limits = limits or json.loads((R2.R1_PROTOCOL_DIR / "PREREGISTRATION.json")
                                  .read_text(encoding="utf-8"))["limits"]

    # ---- internal repeat-pass worker -------------------------------------
    if args.pass_only:
        units = rebuild_units(manifest["units"])
        records = run_pass(units, limits, "diagnostic")
        path = outdir / f"diagnostics_pass{args.pass_id}.json"
        R2.freeze_records(records, path, "diagnostic")
        print(json.dumps({"pass_id": args.pass_id, "n_units": len(records),
                          "sha256": R1.file_sha256(path)}))
        return 0

    # ---- 1. authorization gate ---------------------------------------------
    authorization_path = Path(args.authorization)
    if not authorization_path.exists():
        print(f"REFUSED authorization_present: no authorization record at {authorization_path}")
        return 2
    record = json.loads(authorization_path.read_text(encoding="utf-8"))
    expected = expected_bindings(manifest, protocol)
    try:
        R2.verify_r2_authorization(record, expected)
    except R1.AuthorizationRefused as exc:
        print(f"REFUSED {exc.check}: {exc.detail}")
        return 2

    # ---- 2. output directory ------------------------------------------------
    if outdir.exists():
        print(f"REFUSED output_dir_absent: {outdir} already exists")
        return 2

    # ---- 3. population must equal the authorized set exactly ----------------
    try:
        units = rebuild_units(manifest["units"])
    except R1.PopulationRefused as exc:
        print(f"REFUSED {exc.check}: {exc.detail}")
        return 2
    if R1.digest(sorted(u["id"] for u in units)) != expected["unit_id_set_sha256"]:
        print("REFUSED unit_id_set_sha256: rebuilt population differs from the manifest")
        return 2

    outdir.mkdir(parents=True)

    # ---- 4. three INDEPENDENT PROCESS executions ----------------------------
    pass_digests: Dict[str, str] = {}
    for pass_id in range(1, N_PASSES + 1):
        worker = subprocess.run([PYTHON, str(Path(__file__)), "--pass-only",
                                 "--pass-id", str(pass_id), "--outdir", str(outdir)],
                                capture_output=True, text=True, cwd=SIR)
        if worker.returncode != 0:
            print(f"REFUSED repeat_pass_failed: pass {pass_id}: "
                  f"{(worker.stdout + worker.stderr).strip()[-300:]}")
            return 2
        pass_digests[f"pass{pass_id}"] = R1.file_sha256(outdir / f"diagnostics_pass{pass_id}.json")

    # ---- 5. suite and null arms --------------------------------------------
    suite_records = run_pass(suite_units(), limits, "suite")
    suite_path = outdir / "suite_frozen.json"
    suite_sha = R2.freeze_records(suite_records, suite_path, "suite")
    (outdir / "suite_frozen.sha256").write_text(f"{suite_sha}  suite_frozen.json\n", encoding="utf-8")

    null_records = []
    for unit in units:
        record = {"id": unit["id"], "stratum": unit["stratum"], "family": unit["family"],
                  "depth": unit["depth"], "role": unit["role"], "answer": "Uncertain",
                  "judgment": "Uncertain", "classification": "NULL_ARM", "cause": None,
                  "analysis": None, "soundness": None, "metrics": {},
                  "semantic_certificate_digest": None, "certificate_digest": None,
                  "verification_status": None, "promotion_digest": None,
                  "execution_status": None, "reason_code": None,
                  "journal_kinds": None, "trusted_state_entries": None,
                  "expected_judgment": None}
        record["arm"] = "null_uncertain"
        null_records.append(record)
    null_path = outdir / "null_frozen.json"
    null_sha = R2.freeze_records(null_records, null_path, "null_uncertain")
    (outdir / "null_frozen.sha256").write_text(f"{null_sha}  null_frozen.json\n", encoding="utf-8")

    # ---- 6. repeatability comparison ---------------------------------------
    per_pass: Dict[int, Dict[str, str]] = {}
    for pass_id in range(1, N_PASSES + 1):
        payload = json.loads((outdir / f"diagnostics_pass{pass_id}.json").read_text(encoding="utf-8"))
        per_pass[pass_id] = {r["id"]: r.get("semantic_certificate_digest") for r in payload["answers"]}
    ids = sorted(per_pass[1])
    identical = sum(1 for unit_id in ids
                    if len({per_pass[p].get(unit_id) for p in per_pass}) == 1)
    repeatability = {
        "n_passes": N_PASSES, "n_units": len(ids),
        "n_identical_semantic_digests": identical,
        "agreement_rate": (identical / len(ids)) if ids else 0.0,
        "pass_file_sha256": pass_digests,
        "note": ("the semantic certificate digest excludes CPU and memory telemetry, so identity "
                 "here means the same logical derivation, not the same byte sequence"),
    }
    (outdir / "repeatability.json").write_text(
        json.dumps(repeatability, indent=1, sort_keys=True) + "\n", encoding="utf-8")

    log = {
        "schema": "slic-r2-execution-log-v1",
        "protocol_version": protocol["protocol_version"],
        "n_diagnostic_units": len(units), "n_suite_cases": len(suite_records),
        "n_independent_executions": N_PASSES,
        "limits": limits,
        "classification_counts": _counts(r["classification"] for r in
                                         json.loads((outdir / "diagnostics_pass1.json")
                                                    .read_text(encoding="utf-8"))["answers"]),
        "cause_counts": _counts(r.get("cause") for r in
                                json.loads((outdir / "diagnostics_pass1.json")
                                           .read_text(encoding="utf-8"))["answers"]),
        "repeatability": repeatability,
        "frozen_digests": {"pass1": pass_digests["pass1"], "pass2": pass_digests["pass2"],
                           "pass3": pass_digests["pass3"], "suite": suite_sha, "null": null_sha},
        "labels_read_in_this_process": False,
        "substrate": "none (working_memory=None, associative_memory=None)",
        "external_prover_or_llm": False,
        "authorization_sha256": R1.file_sha256(authorization_path),
        "bindings": expected,
    }
    (outdir / "execution_log.json").write_text(
        json.dumps(log, indent=1, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({"diagnostic_units": len(units), "suite_cases": len(suite_records),
                      "classification_counts": log["classification_counts"],
                      "cause_counts": log["cause_counts"],
                      "repeatability_agreement": repeatability["agreement_rate"]}, indent=1))
    return 0


def _counts(values) -> Dict[str, int]:
    out: Dict[str, int] = {}
    for value in values:
        out[str(value)] = out.get(str(value), 0) + 1
    return dict(sorted(out.items()))


if __name__ == "__main__":
    raise SystemExit(main())
