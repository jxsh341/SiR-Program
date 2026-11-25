"""Generate the frozen SLIC-R5 protocol package.

    python scripts/slic_r5_generate_protocol.py

SPECIFICATION ONLY. This script performs NO inference, reads NO benchmark label,
and materializes NO facts or candidate instances. It binds the R4 frozen
population and the R4 closure baseline, and writes the preregistration, the
population specification and the provenance record.

The existence of this package authorizes nothing.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path
from typing import Any, Dict

SIR = Path("C:/Users/user/SIR program")
sys.path.insert(0, str(SIR / "prototypes/reasoning"))
sys.path.insert(0, str(SIR / "scripts"))

import slic_r5_protocol as P  # noqa: E402

OUT = SIR / "results/slic_r5_protocol"
R4_POPULATIONS = SIR / "results/slic_r4_protocol/POPULATIONS.json"
R4_PREREG = SIR / "results/slic_r4_protocol/PREREGISTRATION.json"
R4_FINAL_FREEZE = SIR / "results/slic_r4_final_freeze/FREEZE_MANIFEST.json"
R4_FINAL_REPORT = SIR / "docs/SLIC_R4_FINAL_REPORT.md"
R4_PROTOCOL_MODULE = SIR / "prototypes/reasoning/slic_r4_protocol.py"


def sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def source_bindings() -> Dict[str, Any]:
    """Every R5 binding is to the frozen R4 evidence, read and never modified."""
    return {
        "r4_populations_sha256": sha256(R4_POPULATIONS),
        "r4_preregistration_sha256": sha256(R4_PREREG),
        "r4_final_freeze_manifest_sha256": sha256(R4_FINAL_FREEZE),
        "r4_final_report_sha256": sha256(R4_FINAL_REPORT),
        "r4_protocol_module_sha256": sha256(R4_PROTOCOL_MODULE),
        "r5_protocol_module_sha256": sha256(SIR / "prototypes/reasoning/slic_r5_protocol.py"),
        "r5_generator_sha256": sha256(SIR / "scripts/slic_r5_generate_protocol.py"),
    }


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    r4_populations = json.loads(R4_POPULATIONS.read_text(encoding="utf-8"))
    bindings = source_bindings()

    prereg = P.preregistration(bindings)
    prereg_path = OUT / "PREREGISTRATION.json"
    prereg_path.write_text(json.dumps(prereg, indent=1, sort_keys=True) + "\n", encoding="utf-8")

    population = P.population_spec(r4_populations["units"], bindings)
    population_path = OUT / "POPULATIONS.json"
    population_path.write_text(json.dumps(population, indent=1, sort_keys=True) + "\n", encoding="utf-8")

    provenance = {
        "schema": "slic-r5-provenance-v1",
        "protocol_version": P.PROTOCOL_VERSION,
        "generated_by": "scripts/slic_r5_generate_protocol.py",
        "generated_on": "2026-11-25",
        "status": "PROPOSAL - SPECIFICATION ONLY",
        "source_evidence": {
            "r4_population": {"path": "results/slic_r4_protocol/POPULATIONS.json",
                              "sha256": bindings["r4_populations_sha256"],
                              "role": "the frozen 206-unit source population; read, never modified"},
            "r4_closure_baseline": {"path": "results/slic_r4_final_freeze/FREEZE_MANIFEST.json",
                                    "sha256": bindings["r4_final_freeze_manifest_sha256"],
                                    "role": "the R4 closure baseline at 5f6d9e4"},
            "r4_final_report": {"path": "docs/SLIC_R4_FINAL_REPORT.md",
                                "sha256": bindings["r4_final_report_sha256"],
                                "role": "the authoritative R4 closure narrative"},
        },
        "bindings": bindings,
        "what_this_package_did_not_do": [
            "run inference", "read any benchmark label", "materialize facts or withheld digests",
            "materialize candidate instances", "implement any admission pathway",
            "authorize any stage", "modify production inference or inference semantics",
            "modify any R1-R4 frozen artefact",
        ],
        "digests": {
            "preregistration_sha256": sha256(prereg_path),
            "populations_sha256": sha256(population_path),
        },
    }
    provenance_path = OUT / "PROVENANCE.json"
    provenance_path.write_text(json.dumps(provenance, indent=1, sort_keys=True) + "\n", encoding="utf-8")

    print("SLIC-R5 protocol package written (SPECIFICATION ONLY; authorizes nothing)")
    for path in (prereg_path, population_path, provenance_path):
        print(f"  {path.name:22s} sha256={sha256(path)}")
    print(f"  units bound: {population['n_units']} | groups: {population['r4_groups']}")
    print(f"  maximum adversarial candidates if all constructible: "
          f"{population['candidate_class_plan']['maximum_adversarial_candidates_if_all_constructible']}")
    print(f"  gates: {', '.join(P.GATE_ORDER)}")
    print(f"  hypotheses: {', '.join(P.HYPOTHESES)}")
    print(f"  verdict precedence: {' > '.join(P.VERDICT_ORDER)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
