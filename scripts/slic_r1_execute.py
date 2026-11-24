"""SLIC-R1 execution: the authorization-gated production run.

BOUNDARY: this module imports ONLY `slic_r1_harness`, which has no label
access at all. The label-joining scorer is a separate script. An AST check in
`scripts/slic_r1_validate.py` enforces that separation.

Order of operations is fixed by the protocol:
  1. verify the authorization against the frozen package (refuse otherwise);
  2. refuse if the output directory already exists;
  3. rebuild the population and require EXACT equality with the manifest;
  4. run the SLIC arm, the null arm and the recursion probe;
  5. FREEZE the answers and their digests.
No label is read in this process, at any point.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List

SIR = Path("C:/Users/user/SIR program")
sys.path.insert(0, str(SIR))
sys.path.insert(0, str(SIR / "prototypes/reasoning"))

import slic_r1_harness as H

PROTOCOL_DIR = SIR / "results/slic_r1_protocol"
DEFAULT_OUT = SIR / "results/slic_r1_run"
AUTHORIZATION_TEMPLATE = SIR / "authorization/slic_r1_execution_authorization_2026-11-24.json"


def expected_bindings(manifest: Dict[str, Any], protocol: Dict[str, Any]) -> Dict[str, Any]:
    """Every digest an authorization must name."""
    return {
        "protocol_version": H.PROTOCOL_VERSION,
        "prereg_sha256": H.file_sha256(PROTOCOL_DIR / "PREREGISTRATION.json"),
        "manifest_sha256": H.file_sha256(PROTOCOL_DIR / "UNIT_MANIFEST.json"),
        "probe_sha256": H.file_sha256(PROTOCOL_DIR / "RECURSION_PROBE.json"),
        "executor_sha256": H.file_sha256(Path(__file__)),
        "harness_sha256": H.file_sha256(SIR / "prototypes/reasoning/slic_r1_harness.py"),
        "unit_id_set_sha256": manifest["unit_id_set_sha256"],
        "population_sha256": H.digest([u["problem_sha256"] for u in manifest["units"]]),
        "n_units": manifest["n_units"],
        "scope": "slic-r1-capability-evaluation",
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--authorization", default=str(AUTHORIZATION_TEMPLATE))
    parser.add_argument("--outdir", default=str(DEFAULT_OUT))
    args = parser.parse_args()

    authorization_path = Path(args.authorization)
    outdir = Path(args.outdir)

    manifest = json.loads((PROTOCOL_DIR / "UNIT_MANIFEST.json").read_text(encoding="utf-8"))
    protocol = json.loads((PROTOCOL_DIR / "PREREGISTRATION.json").read_text(encoding="utf-8"))
    expected = expected_bindings(manifest, protocol)

    # ---- 1. authorization gate ------------------------------------------------
    if not authorization_path.exists():
        print(f"REFUSED authorization_present: no authorization record at {authorization_path}")
        return 2
    record = json.loads(authorization_path.read_text(encoding="utf-8"))
    try:
        H.verify_authorization(record, expected)
    except H.AuthorizationRefused as exc:
        print(f"REFUSED {exc.check}: {exc.detail}")
        return 2

    # ---- 2. output directory --------------------------------------------------
    if outdir.exists():
        print(f"REFUSED output_dir_absent: {outdir} already exists")
        return 2

    # ---- 3. population must equal the authorized set exactly ------------------
    units = H.build_units_from_manifest(manifest["units"])
    try:
        identity = H.assert_unit_set_matches(units, manifest["units"])
    except H.PopulationRefused as exc:
        print(f"REFUSED {exc.check}: {exc.detail}")
        return 2
    if identity["unit_id_set_sha256"] != expected["unit_id_set_sha256"]:
        print("REFUSED unit_id_set_sha256: rebuilt population differs from the manifest")
        return 2

    in_fragment = [u for u in units if u["in_fragment"]]
    limits = protocol["limits"]
    probe = json.loads((PROTOCOL_DIR / "RECURSION_PROBE.json").read_text(encoding="utf-8"))

    # ---- 4. run the arms ------------------------------------------------------
    slic_records: List[Dict[str, Any]] = []
    for unit in in_fragment:
        record_out = H.run_unit(unit, limits)
        record_out["arm"] = "slic"
        slic_records.append(record_out)

    null_records: List[Dict[str, Any]] = []
    for unit in in_fragment:
        record_out = H.run_null_uncertain(unit)
        record_out["arm"] = "null_uncertain"
        null_records.append(record_out)

    probe_records: List[Dict[str, Any]] = []
    for probe_unit in probe["units"]:
        unit = {"id": probe_unit["id"], "stratum": "PROBE", "suite": "probe",
                "family": "PROBE", "depth": None,
                "premises": probe_unit["premises"], "query": probe_unit["query"]}
        record_out = H.run_unit(unit, limits)
        record_out["arm"] = "probe"
        record_out["expected_judgment"] = probe_unit["expected_judgment"]
        record_out["properties"] = probe_unit["properties"]
        record_out["description"] = probe_unit["description"]
        probe_records.append(record_out)

    # ---- 5. freeze ------------------------------------------------------------
    outdir.mkdir(parents=True)
    digests = {
        "slic": H.freeze_answers(slic_records, outdir / "answers_frozen_slic.json"),
        "null_uncertain": H.freeze_answers(null_records, outdir / "answers_frozen_null.json"),
        "probe": H.freeze_answers(probe_records, outdir / "answers_frozen_probe.json"),
    }
    for arm, value in digests.items():
        (outdir / f"answers_frozen_{arm}.sha256").write_text(
            f"{value}  answers_frozen_{arm}.json\\n", encoding="utf-8")

    log = {
        "schema": "slic-r1-execution-log-v1",
        "protocol_version": H.PROTOCOL_VERSION,
        "arm": "slic", "n_units": len(slic_records), "n_probe_units": len(probe_records),
        "limits": limits,
        "classification_counts": _counts(r["classification"] for r in slic_records),
        "probe_classification_counts": _counts(r["classification"] for r in probe_records),
        "frozen_digests": digests,
        "labels_read_in_this_process": False,
        "substrate": "none (working_memory=None, associative_memory=None)",
        "external_prover_or_llm": False,
        "authorization_sha256": H.file_sha256(authorization_path),
        "bindings": expected,
    }
    (outdir / "execution_log.json").write_text(
        json.dumps(log, indent=1, sort_keys=True, ensure_ascii=False) + "\\n", encoding="utf-8")
    print(json.dumps({"executed_units": len(slic_records), "probe_units": len(probe_records),
                      "classification_counts": log["classification_counts"],
                      "frozen_digests": digests}, indent=1))
    return 0


def _counts(values) -> Dict[str, int]:
    out: Dict[str, int] = {}
    for value in values:
        out[value] = out.get(value, 0) + 1
    return dict(sorted(out.items()))


if __name__ == "__main__":
    raise SystemExit(main())
