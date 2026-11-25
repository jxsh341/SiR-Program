"""Build the SLIC-R4 experimental unit manifest from the FROZEN sources.

This materialises the experimental population's premises and queries so that a
Stage B run needs no further reconstruction. It is INERT: building the manifest
does not execute anything, and under a Stage A authorization the executor
REFUSES to run this population.

The premises come from R1's label-free encoded sources, and every unit's
problem digest is checked against the frozen R4 POPULATIONS.json.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

SIR = Path("C:/Users/user/SIR program")
for extra in (SIR, SIR / "prototypes/reasoning"):
    if str(extra) not in sys.path:
        sys.path.insert(0, str(extra))

import slic_r1_harness as R1  # noqa: E402

OUT = SIR / "results/slic_r4_implementation/experimental_unit_manifest.json"
PROTOCOL_DIR = SIR / "results/slic_r4_protocol"


def main() -> int:
    populations = json.loads((PROTOCOL_DIR / "POPULATIONS.json").read_text(encoding="utf-8"))
    wanted = {u["id"]: u for u in populations["units"]}
    units = []
    for encoded in R1.read_jsonl(R1.PW_ENCODED):
        entry = wanted.get(encoded["id"])
        if entry is None:
            continue
        premises = [p["formula"] for p in encoded["premises"]]
        query = encoded["conclusion"]["formula"]
        actual = R1.digest({"premises": premises, "query": query})
        if actual != entry["problem_sha256"]:
            print(f"REFUSED problem_digest_mismatch: {encoded['id']}")
            return 2
        units.append({"id": encoded["id"], "group": entry["group"], "stratum": entry["stratum"],
                      "family": entry["family"], "depth": entry["depth"],
                      "problem_sha256": entry["problem_sha256"], "premises": premises,
                      "query": query, "source": "R1's label-free encoded sources"})
    folio_units = []
    for encoded in R1.read_jsonl(R1.FO_ENCODED):
        entry = wanted.get(encoded["id"])
        if entry is None:
            continue
        premises = [p["formula"] for p in encoded["premises"]]
        query = encoded["conclusion"]["formula"]
        actual = R1.digest({"premises": premises, "query": query})
        if actual != entry["problem_sha256"]:
            print(f"REFUSED problem_digest_mismatch: {encoded['id']}")
            return 2
        folio_units.append({"id": encoded["id"], "group": entry["group"],
                            "stratum": entry["stratum"], "family": entry["family"],
                            "depth": entry["depth"], "problem_sha256": entry["problem_sha256"],
                            "premises": premises, "query": query,
                            "source": "R1's label-free encoded sources"})
    units.extend(folio_units)
    units.sort(key=lambda u: u["id"])
    missing = sorted(set(wanted) - {u["id"] for u in units})
    if missing:
        print(f"REFUSED units_missing_from_sources: {len(missing)} e.g. {missing[:3]}")
        return 2
    payload = {
        "schema": "slic-r4-experimental-unit-manifest-v1",
        "n_units": len(units),
        "unit_id_set_sha256": R1.digest(sorted(u["id"] for u in units)),
        "group_id_set_sha256": R1.digest(sorted({u["group"] for u in units})),
        "population_sha256": R1.digest([u["problem_sha256"] for u in units]),
        "populations_source_sha256": R1.file_sha256(PROTOCOL_DIR / "POPULATIONS.json"),
        "note": ("inert: building this manifest executes nothing. Under a Stage A "
                 "authorization the executor REFUSES this population."),
        "units": units,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(payload, indent=1, sort_keys=True, ensure_ascii=False) + "\n"
    OUT.write_text(text, encoding="utf-8")
    print(hashlib.sha256(text.encode("utf-8")).hexdigest(), OUT.name)
    print("units:", len(units))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
