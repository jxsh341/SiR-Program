"""Verify the frozen PyG G3 contract: constants in the module vs the document.

Mirrors the BrainPy B3 rule: the contract digest (SHA-256 over the frozen constants AND the
module source) is recorded in the preregistration manifest; if the code and the document
disagree, the run is REFUSED. This script recomputes the digest, checks that the constants
quoted in docs/PYG_G3_TASK_CONTRACT.md match the module, and refuses on any mismatch.
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "prototypes" / "pyg" / "b3"))

import contract  # noqa: E402

DOC = ROOT / "docs" / "PYG_G3_TASK_CONTRACT.md"
ARM_DOC = ROOT / "docs" / "PYG_G3_ARM_SPECIFICATION.md"


def main() -> int:
    digest = contract.contract_digest()
    doc_text = DOC.read_text(encoding="utf-8") if DOC.exists() else ""
    quoted = re.search(r"contract digest[:\s*`]+([0-9a-f]{64})", doc_text, re.I)
    quoted_digest = quoted.group(1) if quoted else None

    # every frozen constant must be quoted in the document with its value
    mismatches = []
    for key, value in (("N_NODES", contract.N_NODES), ("N_EDGES", contract.N_EDGES),
                       ("NODE_FEATURE_DIM", contract.NODE_FEATURE_DIM),
                       ("HIDDEN_DIM", contract.HIDDEN_DIM),
                       ("N_MESSAGE_LAYERS", contract.N_MESSAGE_LAYERS),
                       ("SSM_STATE_DIM", contract.SSM_STATE_DIM),
                       ("TRAIN_STEPS", contract.TRAIN_STEPS), ("EVAL_STEPS", contract.EVAL_STEPS)):
        if f"{key} = {value}" not in doc_text:
            mismatches.append(f"{key} = {value}")
    # the arms live in the arm specification; the constants live in the contract
    arm_text = ARM_DOC.read_text(encoding="utf-8") if ARM_DOC.exists() else ""
    for arm, spec in contract.ARMS.items():
        if f"**{arm}**" not in arm_text:
            mismatches.append(f"arm {arm} missing from the arm specification")
        if spec["graph_engine"] not in arm_text or spec["learning_rule"] not in arm_text:
            mismatches.append(f"arm {arm} specification text mismatch")

    ok = (quoted_digest == digest) and not mismatches
    rec = {"contract_id": contract.CONTRACT_ID,
           "contract_version": contract.CONTRACT_VERSION,
           "digest": digest,
           "digest_quoted_in_doc": quoted_digest,
           "digest_matches": quoted_digest == digest,
           "constant_mismatches": mismatches,
           "ok": ok}
    out = ROOT / "prototypes" / "results" / "pyg_G3_contract_verification.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(rec, indent=1, sort_keys=True))
    print(json.dumps(rec, indent=1))
    if not ok:
        print("REFUSED: contract code and document disagree", file=sys.stderr)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
