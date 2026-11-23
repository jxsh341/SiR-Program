"""R1 encoder: benchmark records -> R1 symbolic records, with explicit coverage.

LABEL BLINDNESS BY CONSTRUCTION. These functions read only `id`, `premises`,
`conclusion` (ProofWriter) or `premises-FOL`, `conclusion-FOL` (FOLIO). They
never read `label`, `answer`, `QDep` or any proof annotation, so an encoded
artefact cannot be influenced by an answer. A test additionally proves that
permuting those fields leaves every byte of output unchanged.

COVERAGE IS EXPLICIT. A record is "complete" only when every premise and the
conclusion were encoded. Anything else is "incomplete", with the offending
sentences and their reason codes attached. Nothing is silently discarded and
no sentence is replaced by a placeholder.
"""
from __future__ import annotations

import hashlib
import json
from typing import Any, Dict, List, Mapping, Optional

from . import representation as R
from .fol_parser import FOLParseError, parse_folio_fol
from .pw_parser import PWParseError, parse_sentence

ENCODER_VERSION = "1.0.0"


def _encode_one(text: str, parser) -> Dict[str, Any]:
    try:
        formula = parser(text)
        return {"ok": True, "source": text, "formula": formula,
                "canonical": R.canonical(formula), "sha256": R.digest(formula),
                "predicates": R.predicates(formula),
                "free_variables": R.free_variables(formula)}
    except (PWParseError, FOLParseError) as exc:
        reason = getattr(exc, "reason", "unsupported_fol_construction")
        return {"ok": False, "source": text, "reason": reason, "error": str(exc)[:400]}


def encode_proofwriter_record(record: Mapping[str, Any]) -> Dict[str, Any]:
    """Encode one ProofWriter sample. Reads no answer and no depth."""
    premises = list(record["premises"])
    conclusion = record["conclusion"]
    encoded_premises = [_encode_one(p, parse_sentence) for p in premises]
    encoded_conclusion = _encode_one(conclusion, parse_sentence)
    unsupported = [{"role": f"premise[{i}]", **p} for i, p in enumerate(encoded_premises)
                   if not p["ok"]]
    if not encoded_conclusion["ok"]:
        unsupported.append({"role": "conclusion", **encoded_conclusion})
    out = {
        "id": record["id"],
        "suite": "proofwriter",
        "encoder_version": ENCODER_VERSION,
        "spec_version": R.SPEC_VERSION,
        "status": "complete" if not unsupported else "incomplete",
        "n_premises": len(premises),
        "premises": encoded_premises,
        "conclusion": encoded_conclusion,
        "unsupported": unsupported,
    }
    out["sha256"] = hashlib.sha256(
        json.dumps(out, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()
    return out


def encode_folio_record(record: Mapping[str, Any]) -> Dict[str, Any]:
    """Encode one FOLIO sample from its supplied FOL. Reads no label."""
    premises = list(record["premises-FOL"])
    conclusion = record["conclusion-FOL"]
    encoded_premises = [_encode_one(p, parse_folio_fol) for p in premises]
    encoded_conclusion = _encode_one(conclusion, parse_folio_fol)
    unsupported = [{"role": f"premise[{i}]", **p} for i, p in enumerate(encoded_premises)
                   if not p["ok"]]
    if not encoded_conclusion["ok"]:
        unsupported.append({"role": "conclusion", **encoded_conclusion})
    out = {
        "id": f"folio-line-{record.get('source_line_1based', 'unknown')}",
        "suite": "folio",
        "encoder_version": ENCODER_VERSION,
        "spec_version": R.SPEC_VERSION,
        "status": "complete" if not unsupported else "incomplete",
        "n_premises": len(premises),
        "premises": encoded_premises,
        "conclusion": encoded_conclusion,
        "unsupported": unsupported,
    }
    out["sha256"] = hashlib.sha256(
        json.dumps(out, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()
    return out
