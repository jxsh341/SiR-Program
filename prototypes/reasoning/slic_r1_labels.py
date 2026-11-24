"""SLIC-R1 label access and scoring.

SEPARATE MODULE ON PURPOSE. The production inference phase
(`scripts/slic_r1_execute.py`) imports only `slic_r1_harness`, so it cannot
reach a label even by accident. An AST check enforces that boundary.

Labels are joined here, AFTER the answers have been frozen and their digest
verified.
"""
from __future__ import annotations

import math
from typing import Any, Dict, Iterable, List, Mapping, Sequence, Tuple

from slic_r1_harness import RECON, digest, read_jsonl

PW_ENCODED = RECON / "encoded/proofwriter_encoded.jsonl"
FO_ENCODED = RECON / "encoded/folio_encoded.jsonl"
PW_METADATA = RECON / "data/proofwriter_test.jsonl"
FO_METADATA = RECON / "data/folio_validation.jsonl"


def wilson_interval(successes: int, n: int, z: float = 1.959963984540054) -> Tuple[float, float]:
    """Wilson score interval for a binomial proportion."""
    if n == 0:
        return (0.0, 1.0)
    if successes <= 0:
        return (0.0, min(1.0, z * z / (n + z * z)))
    if successes >= n:
        # Wilson lower bound at k = n is n / (n + z^2); upper is exactly 1.
        return (max(0.0, n / (n + z * z)), 1.0)
    p = successes / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    spread = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return (max(0.0, centre - spread), min(1.0, centre + spread))


def exact_binomial_p(successes: int, n: int, p0: float) -> float:
    """Two-sided exact binomial p-value against the null rate p0."""
    if n == 0:
        return 1.0
    observed = math.comb(n, successes) * (p0 ** successes) * ((1 - p0) ** (n - successes))
    total = 0.0
    for k in range(n + 1):
        probability = math.comb(n, k) * (p0 ** k) * ((1 - p0) ** (n - k))
        if probability <= observed + 1e-15:
            total += probability
    return min(1.0, total)


def load_labels() -> Dict[str, str]:
    """Read every benchmark label. Only the scorer may call this."""
    labels: Dict[str, str] = {}
    for enc, meta in zip(read_jsonl(PW_ENCODED), read_jsonl(PW_METADATA)):
        labels[enc["id"]] = meta["label"]
    by_fol = {row["conclusion-FOL"].strip(): row["label"] for row in read_jsonl(FO_METADATA)}
    for enc in read_jsonl(FO_ENCODED):
        labels[enc["id"]] = by_fol[enc["conclusion"]["source"].strip()]
    return labels


def _counts(values: Iterable[str]) -> Dict[str, int]:
    out: Dict[str, int] = {}
    for value in values:
        out[value] = out.get(value, 0) + 1
    return dict(sorted(out.items()))


def score_records(records: Sequence[Mapping[str, Any]], labels: Mapping[str, str],
                  strata: Sequence[str]) -> Dict[str, Any]:
    """Score the frozen answers. BOTH denominators are always reported."""
    by_stratum: Dict[str, Dict[str, Any]] = {}
    for stratum in strata:
        rows = [r for r in records if r["stratum"] == stratum]
        evaluated = [r for r in rows if r["classification"] == "PROMOTED"]
        correct = sum(1 for r in evaluated if r["answer"] == labels.get(r["id"]))
        # The END-TO-END view scores every row in the denominator: a row with no
        # answer is not correct, and a row with an answer (any arm) is scored.
        correct_end_to_end = sum(1 for r in rows if r.get("answer") == labels.get(r["id"]))
        label_rows = [r for r in rows if r["id"] in labels]
        majority: Dict[str, int] = {}
        for row in label_rows:
            majority[labels[row["id"]]] = majority.get(labels[row["id"]], 0) + 1
        majority_label = max(majority, key=lambda k: (majority[k], k)) if majority else ""
        majority_rate = (majority.get(majority_label, 0) / len(label_rows)) if label_rows else 0.0
        by_stratum[stratum] = {
            "n_units": len(rows), "n_evaluated": len(evaluated),
            "n_correct_capability": correct,
            "accuracy_capability": (correct / len(evaluated)) if evaluated else 0.0,
            "accuracy_end_to_end": (correct_end_to_end / len(rows)) if rows else 0.0,
            "n_correct_end_to_end": correct_end_to_end,
            "wilson95_capability": list(wilson_interval(correct, len(evaluated))),
            "majority_label": majority_label, "majority_rate": majority_rate,
            "exact_binomial_p_vs_majority": (exact_binomial_p(correct, len(evaluated), majority_rate)
                                             if evaluated else 1.0),
            "classification_counts": _counts(r["classification"] for r in rows),
        }
    evaluated_all = [r for r in records if r["classification"] == "PROMOTED"]
    correct_all = sum(1 for r in evaluated_all if r["answer"] == labels.get(r["id"]))
    correct_end_to_end_all = sum(1 for r in records if r.get("answer") == labels.get(r["id"]))
    label_all = [r for r in records if r["id"] in labels]
    majority_all: Dict[str, int] = {}
    for row in label_all:
        majority_all[labels[row["id"]]] = majority_all.get(labels[row["id"]], 0) + 1
    majority_label = max(majority_all, key=lambda k: (majority_all[k], k)) if majority_all else ""
    majority_rate = (majority_all.get(majority_label, 0) / len(label_all)) if label_all else 0.0
    overall = {
        "n_units": len(records), "n_evaluated": len(evaluated_all),
        "n_correct_capability": correct_all,
        "accuracy_capability": (correct_all / len(evaluated_all)) if evaluated_all else 0.0,
        "accuracy_end_to_end": (correct_end_to_end_all / len(records)) if records else 0.0,
        "n_correct_end_to_end": correct_end_to_end_all,
        "wilson95_capability": list(wilson_interval(correct_all, len(evaluated_all))),
        "majority_label": majority_label, "majority_rate": majority_rate,
        "exact_binomial_p_vs_majority": (exact_binomial_p(correct_all, len(evaluated_all), majority_rate)
                                         if evaluated_all else 1.0),
        "classification_counts": _counts(r["classification"] for r in records),
    }
    return {"by_stratum": by_stratum, "overall": overall}


def confusion(records: Sequence[Mapping[str, Any]], labels: Mapping[str, str]) -> Dict[str, int]:
    out: Dict[str, int] = {}
    for record in records:
        if record["classification"] != "PROMOTED":
            continue
        key = f"{labels.get(record['id'], 'NO_LABEL')}->{record['answer']}"
        out[key] = out.get(key, 0) + 1
    return dict(sorted(out.items()))
