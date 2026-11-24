"""SLIC-R1 preparation: read the dataset metadata and build the population.

This module is used ONLY by the protocol generator. It reads the dataset
metadata files, which ALSO carry the benchmark labels, in order to extract the
dataset's own DEPTH field and to verify the FOLIO join alignment. It never
copies a label into any artefact: the label values are not read here at all
(the metadata rows are consulted for `raw.QDep` and for conclusion-text
alignment only).

The production executor imports `slic_r1_harness`, never this module.
"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Any, Dict, List

SIR = Path("C:/Users/user/SIR program")
if str(SIR / "prototypes/reasoning") not in sys.path:
    sys.path.insert(0, str(SIR / "prototypes/reasoning"))

import slic_r1_harness as H

PW_ENCODED = H.RECON / "encoded/proofwriter_encoded.jsonl"
FO_ENCODED = H.RECON / "encoded/folio_encoded.jsonl"
PW_METADATA = H.RECON / "data/proofwriter_test.jsonl"
FO_METADATA = H.RECON / "data/folio_validation.jsonl"


def build_prepared_units() -> List[Dict[str, Any]]:
    """The population with depth metadata, alignment verified, screen applied."""
    units: List[Dict[str, Any]] = []

    encoded_pw = H.read_jsonl(PW_ENCODED)
    meta_pw = H.read_jsonl(PW_METADATA)
    if len(encoded_pw) != len(meta_pw):
        raise ValueError("proofwriter encoded/metadata length mismatch")
    for enc, meta in zip(encoded_pw, meta_pw):
        if enc["conclusion"]["source"].strip() != meta["conclusion"].strip():
            raise ValueError(f"proofwriter alignment broken at {enc['id']}")
        depth = int(meta["raw"]["QDep"])
        premises = [p["formula"] for p in enc["premises"]]
        query = enc["conclusion"]["formula"]
        reasons = H.screen_unit(premises, query)
        units.append({
            "id": enc["id"], "stratum": f"PW-D{depth}", "suite": "proofwriter",
            "family": enc["id"].split("-OWA-")[0], "depth": depth,
            "premises": premises, "query": query,
            "screen_reasons": reasons, "in_fragment": not reasons,
            "encoded_sha256": enc["sha256"],
        })

    encoded_fo = H.read_jsonl(FO_ENCODED)
    validation = H.read_jsonl(FO_METADATA)
    for enc in encoded_fo:
        line = int(enc["id"].split("-")[-1])
        row = validation[line - 1]
        if row["conclusion-FOL"].strip() != enc["conclusion"]["source"].strip():
            raise ValueError(f"folio alignment broken at {enc['id']}")
        premises = [p["formula"] for p in enc["premises"]]
        query = enc["conclusion"]["formula"]
        reasons = H.screen_unit(premises, query)
        units.append({
            "id": enc["id"], "stratum": "FOLIO", "suite": "folio",
            "family": "FOLIO", "depth": None,
            "premises": premises, "query": query,
            "screen_reasons": reasons, "in_fragment": not reasons,
            "encoded_sha256": enc["sha256"],
        })
    return units
