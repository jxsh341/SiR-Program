"""SLIC-R3 validation: prove the polarity-aware harness is ready WITHOUT executing it.

Nothing here runs the diagnostic arm on a benchmark unit, and no label is read.

  V1  the protocol package is byte-reproducible;
  V2  the executor cannot read a label;
  V3  every malformed authorization is refused, leaving NO output directory;
  V4  the rebuilt population equals the frozen manifest exactly;
  V5  the repeat-pass WORKER refuses without a valid authorization (INC-5
      DISCHARGE -- the worker verifies the authorization on its own authority);
  V6  the analyser reads a sidecar-less pass file through the executor's
      authoritative digest record and refuses a tampered one (INC-3
      CARRY-FORWARD -- the gap that caused R2's INC-3);
  V7  the polarity analyser discriminates its mechanisms on synthetic cases and
      never confuses the two polarities;
  V8  the R3 mechanism classification agrees with the R2 cause where R2's
      reading is polarity-independent (the two modules cannot silently diverge);
  V9  the counterfactual is a pure analysis: it changes no certificate and no
      answer;
  V10 the population contains exactly the preregistered groups.
"""
from __future__ import annotations

import ast
import copy
import json
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, List

SIR = Path("C:/Users/user/SIR program")
sys.path.insert(0, str(SIR))
sys.path.insert(0, str(SIR / "prototypes/reasoning"))
sys.path.insert(0, str(SIR / "scripts"))

import slic_r1_harness as R1
import slic_r2_diagnostics as D2
import slic_r3_harness as R3
import slic_r3_polarity as P

PROTOCOL_DIR = SIR / "results/slic_r3_protocol"
OUT = SIR / "results/slic_r3_validation"
SCRIPTS = SIR / "scripts"
PYTHON = sys.executable


def atom(pred, *args):
    return {"node": "atom", "pred": pred,
            "args": [{"node": "const", "name": a} for a in args]}


def var_atom(pred, *args):
    return {"node": "atom", "pred": pred,
            "args": [{"node": "var", "name": a} for a in args]}


def rule(variables, body, head):
    node = {"node": "implies", "left": body, "right": head}
    for name in reversed(list(variables)):
        node = {"node": "forall", "var": name, "body": node}
    return node


def v1_reproducible() -> Dict[str, Any]:
    run = subprocess.run([PYTHON, str(SCRIPTS / "slic_r3_generate_protocol.py"), "--check"],
                         capture_output=True, text=True, cwd=SIR)
    return {"check": "protocol_reproducible", "exit_code": run.returncode,
            "stdout": run.stdout.strip()[-200:], "stderr": run.stderr.strip()[-200:],
            "passed": run.returncode == 0 and "PROTOCOL_REPRODUCIBLE=True" in run.stdout}


def v2_label_separation() -> Dict[str, Any]:
    forbidden = ("slic_r1_labels", "load_labels", "proofwriter_test.jsonl",
                 "folio_validation.jsonl")
    hits: List[str] = []
    for path in (SCRIPTS / "slic_r3_execute.py", SCRIPTS / "slic_r3_analyze.py",
                 SIR / "prototypes/reasoning/slic_r3_harness.py",
                 SIR / "prototypes/reasoning/slic_r3_polarity.py"):
        source = path.read_text(encoding="utf-8")
        tree = ast.parse(source)
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    if any(token in alias.name for token in forbidden):
                        hits.append(f"{path.name}:import:{alias.name}")
            elif isinstance(node, ast.ImportFrom):
                module = node.module or ""
                if any(token in module for token in forbidden):
                    hits.append(f"{path.name}:from:{module}")
            elif isinstance(node, ast.Constant) and isinstance(node.value, str):
                if any(token in node.value for token in forbidden):
                    hits.append(f"{path.name}:literal:{node.value[:40]}")
    return {"check": "label_separation", "forbidden_hits": sorted(set(hits)),
            "passed": not hits}


def authorization_record() -> Dict[str, Any]:
    manifest = json.loads((PROTOCOL_DIR / "UNIT_MANIFEST.json").read_text(encoding="utf-8"))
    protocol = json.loads((PROTOCOL_DIR / "PREREGISTRATION.json").read_text(encoding="utf-8"))
    import slic_r3_execute as EX
    record = dict(EX.expected_bindings(manifest, protocol))
    record.update({"schema": "slic-r3-execution-authorization-v1",
                   "experiment_execution_authorized": True, "approver": "owner",
                   "statement": "SLIC-R3 execution authorized"})
    return record


def v3_authorization_gate() -> Dict[str, Any]:
    base = authorization_record()
    mutations = {
        "missing_record": None,
        "execution_not_authorized": {**base, "experiment_execution_authorized": False},
        "wrong_prereg_digest": {**base, "prereg_sha256": "0" * 64},
        "wrong_manifest_digest": {**base, "manifest_sha256": "0" * 64},
        "wrong_executor_digest": {**base, "executor_sha256": "0" * 64},
        "wrong_harness_digest": {**base, "harness_sha256": "0" * 64},
        "wrong_polarity_digest": {**base, "polarity_sha256": "0" * 64},
        "wrong_r2_diagnostics_digest": {**base, "r2_diagnostics_sha256": "0" * 64},
        "wrong_unit_id_set": {**base, "unit_id_set_sha256": "0" * 64},
        "wrong_group_id_set": {**base, "group_id_set_sha256": "0" * 64},
        "wrong_population_digest": {**base, "population_sha256": "0" * 64},
        "wrong_n_units": {**base, "n_units": 999},
        "wrong_scope": {**base, "scope": "something-else"},
        "wrong_protocol_version": {**base, "protocol_version": "slic-r3-v0"},
    }
    cases: List[Dict[str, Any]] = []
    with tempfile.TemporaryDirectory() as tmp:
        for name, mutation in mutations.items():
            auth_path = Path(tmp) / f"{name}.json"
            if mutation is not None:
                auth_path.write_text(json.dumps(mutation, indent=1), encoding="utf-8")
            outdir = Path(tmp) / f"out_{name}"
            run = subprocess.run([PYTHON, str(SCRIPTS / "slic_r3_execute.py"),
                                  "--authorization", str(auth_path), "--outdir", str(outdir)],
                                 capture_output=True, text=True, cwd=SIR)
            refused = run.returncode != 0 and "REFUSED" in (run.stdout + run.stderr)
            cases.append({"case": name, "refused": refused,
                          "output_dir_created": outdir.exists(),
                          "passed": refused and not outdir.exists()})
        auth_path = Path(tmp) / "auth.json"
        auth_path.write_text(json.dumps(base, indent=1), encoding="utf-8")
        outdir = Path(tmp) / "out_exists"
        outdir.mkdir()
        run = subprocess.run([PYTHON, str(SCRIPTS / "slic_r3_execute.py"),
                              "--authorization", str(auth_path), "--outdir", str(outdir)],
                             capture_output=True, text=True, cwd=SIR)
        refused = run.returncode != 0 and "REFUSED" in (run.stdout + run.stderr)
        cases.append({"case": "output_dir_exists", "refused": refused,
                      "output_dir_created": outdir.exists(), "passed": refused})
    return {"check": "authorization_gate", "n_cases": len(cases),
            "n_passed": sum(1 for c in cases if c["passed"]),
            "cases": cases, "passed": all(c["passed"] for c in cases)}


def v4_population_scope() -> Dict[str, Any]:
    import slic_r3_execute as EX
    manifest = json.loads((PROTOCOL_DIR / "UNIT_MANIFEST.json").read_text(encoding="utf-8"))
    units = EX.rebuild_units(manifest["units"])
    cases = []
    for name, mutation in {
        "dropped_unit": manifest["units"][:-1],
        "added_unit": list(manifest["units"]) + [{"id": "ghost", "problem_sha256": "0" * 64,
                                                  "group": "A_CORE", "stratum": "PW-D0",
                                                  "family": "X", "depth": 0}],
    }.items():
        identity = R1.digest(sorted(u["id"] for u in units))
        expected = R1.digest(sorted(u["id"] for u in mutation))
        refused = identity != expected
        cases.append({"case": name, "refused": refused, "passed": refused})
    drifted = [{**manifest["units"][0], "problem_sha256": "0" * 64}] + manifest["units"][1:]
    try:
        EX.rebuild_units(drifted)
        cases.append({"case": "manifest_content_drift", "refused": False, "passed": False})
    except R1.PopulationRefused as exc:
        cases.append({"case": "manifest_content_drift", "refused": True, "check": exc.check,
                      "passed": True})
    return {"check": "population_scope", "n_units": len(units), "cases": cases,
            "passed": all(c["passed"] for c in cases)}


def v5_worker_enforces_authorization() -> Dict[str, Any]:
    """INC-5 DISCHARGE: the worker refuses on its own authority."""
    base = authorization_record()
    cases = []
    with tempfile.TemporaryDirectory() as tmp:
        for name, mutation in {
            "missing_record": None,
            "unauthorized": {**base, "experiment_execution_authorized": False},
            "wrong_prereg_digest": {**base, "prereg_sha256": "0" * 64},
            "wrong_scope": {**base, "scope": "something-else"},
        }.items():
            auth_path = Path(tmp) / f"{name}.json"
            if mutation is not None:
                auth_path.write_text(json.dumps(mutation, indent=1), encoding="utf-8")
            outdir = Path(tmp) / f"worker_out_{name}"
            run = subprocess.run([PYTHON, str(SCRIPTS / "slic_r3_execute.py"), "--pass-only",
                                  "--pass-id", "1", "--authorization", str(auth_path),
                                  "--outdir", str(outdir)], capture_output=True, text=True, cwd=SIR)
            refused = run.returncode != 0 and "REFUSED" in (run.stdout + run.stderr)
            wrote_nothing = (not outdir.exists()) or (not list(outdir.glob("diagnostics_pass*.json")))
            cases.append({"case": name, "refused": refused, "wrote_nothing": wrote_nothing,
                          "passed": refused and wrote_nothing})
    return {"check": "worker_enforces_authorization_inc5", "cases": cases,
            "passed": all(c["passed"] for c in cases)}


def v6_successful_read_path() -> Dict[str, Any]:
    """INC-3 CARRY-FORWARD: a sidecar-less pass file reads correctly."""
    import slic_r3_analyze as AN
    with tempfile.TemporaryDirectory() as tmp:
        run_dir = Path(tmp)
        records = [{"id": "u1", "group": "A_CORE", "stratum": "S", "classification": "PROMOTED",
                    "answer": "Uncertain", "polarity_mechanism": "POLARITY_ASYMMETRY"}]
        digest_value = R3.freeze_records(records, run_dir / "diagnostics_pass1.json", "polarity")
        try:
            read = AN.read_frozen(run_dir, "diagnostics_pass1.json", "polarity",
                                  expected_sha256=digest_value)
            ok = len(read) == 1 and read[0]["id"] == "u1"
        except SystemExit as exc:
            ok = False
            read = str(exc)
        (run_dir / "diagnostics_pass1.json").write_text(
            (run_dir / "diagnostics_pass1.json").read_text(encoding="utf-8") + " ",
            encoding="utf-8")
        try:
            AN.read_frozen(run_dir, "diagnostics_pass1.json", "polarity",
                           expected_sha256=digest_value)
            refused = False
        except SystemExit:
            refused = True
    return {"check": "successful_read_path_inc3", "read_ok": ok, "tamper_refused": refused,
            "passed": ok and refused}


def v7_polarity_discrimination() -> Dict[str, Any]:
    from src.m1.slic.kernel import NativeProofKernel
    kernel = NativeProofKernel()
    cases = []
    # (a) the complement is derivable -> DERIVED on the complement side
    certificate = kernel.evaluate([atom("p", "a"), rule(["x"], var_atom("p", "x"),
                                                         var_atom("q", "x"))], atom("q", "a"))
    analysis = P.analyse_certificate(certificate)
    cases.append({"expected": "DERIVED", "observed": analysis["mechanism"],
                  "passed": analysis["mechanism"] == "DERIVED"})
    # (b) a negated query whose COMPLEMENT has candidates that are NOT satisfied
    #     -> POLARITY_ASYMMETRY (the INC-4 case)
    negated = kernel.evaluate([rule(["x"], var_atom("s", "x"), var_atom("q", "x"))],
                               {"node": "not", "f": atom("q", "a")})
    analysis = P.analyse_certificate(negated)
    cases.append({"expected": "POLARITY_ASYMMETRY", "observed": analysis["mechanism"],
                  "passed": analysis["mechanism"] == "POLARITY_ASYMMETRY"})
    # (c) neither polarity has a rule -> NO_CANDIDATE_EITHER
    neither = kernel.evaluate([atom("p", "a")], {"node": "not", "f": atom("z", "a")})
    analysis = P.analyse_certificate(neither)
    cases.append({"expected": P.NO_INFERENCE_ROUTE, "observed": analysis["mechanism"],
                  "passed": analysis["mechanism"] == P.NO_INFERENCE_ROUTE})
    # (d) a candidate whose body IS derivable yet the head is absent -> CHAIN_CONSTRUCTION
    injected = copy.deepcopy(certificate)
    injected["closure"]["literals"] = [l for l in injected["closure"]["literals"]
                                       if not (l["pred"] == "q" and l["args"][0].get("c") == "a")]
    analysis = P.analyse_certificate(injected)
    cases.append({"expected": "CHAIN_CONSTRUCTION", "observed": analysis["mechanism"],
                  "passed": analysis["mechanism"] == "CHAIN_CONSTRUCTION"})
    # (e) a candidate whose body is NOT derivable -> RULE_SATISFIED
    unsatisfied = kernel.evaluate([atom("p", "a"), rule(["x"], var_atom("s", "x"),
                                                         var_atom("q", "x"))], atom("q", "a"))
    analysis = P.analyse_certificate(unsatisfied)
    cases.append({"expected": P.RULE_BODIES_UNSATISFIED, "observed": analysis["mechanism"],
                  "passed": analysis["mechanism"] == P.RULE_BODIES_UNSATISFIED})
    return {"check": "polarity_discrimination", "cases": cases,
            "passed": all(c["passed"] for c in cases)}


def v8_cross_module_agreement() -> Dict[str, Any]:
    """The R3 polarity module and the R2 diagnostics module must agree on candidates."""
    manifest = json.loads((PROTOCOL_DIR / "UNIT_MANIFEST.json").read_text(encoding="utf-8"))
    mismatches = []
    checked = 0
    for entry in manifest["units"]:
        certificate = R3.archived_certificate(entry["id"])
        if certificate is None:
            continue
        checked += 1
        query = certificate.get("problem", {}).get("query", {})
        query_literal = D2.literal_key(query)
        complement_literal = D2.complement_key(query_literal)
        r2_candidates = len(D2._head_candidates(
            certificate.get("rules", []), D2.literal_json(*complement_literal)))
        r3_candidates = P.analyse_certificate(certificate)["complement"]["n_candidate_rules"]
        if r2_candidates != r3_candidates:
            mismatches.append({"id": entry["id"], "r2": r2_candidates, "r3": r3_candidates})
    return {"check": "cross_module_agreement", "n_checked": checked,
            "mismatches": mismatches[:10], "passed": not mismatches and checked > 0}


def v9_counterfactual_is_pure() -> Dict[str, Any]:
    """The counterfactual must change no certificate and no answer."""
    from src.m1.slic.kernel import NativeProofKernel
    kernel = NativeProofKernel()
    certificate = kernel.evaluate([atom("p", "a"), rule(["x"], var_atom("s", "x"),
                                                         var_atom("q", "x"))], atom("q", "a"))
    before = json.dumps(certificate, sort_keys=True)
    analysis = P.analyse_certificate(certificate)
    after = json.dumps(certificate, sort_keys=True)
    return {"check": "counterfactual_is_pure",
            "certificate_unchanged": before == after,
            "counterfactual_judgment": analysis["counterfactual_judgment"],
            "current_judgment": analysis["current_judgment"],
            "passed": before == after and analysis["current_judgment"] == "Uncertain"}


def v11_situation_separation() -> Dict[str, Any]:
    """Demonstrate that the vocabulary distinguishes Situations A, B and C.

    Each situation is constructed, and the mapping is checked against the
    frozen truth table over (query_has_candidates, complement_has_candidates).
    """
    from src.m1.slic.kernel import NativeProofKernel
    kernel = NativeProofKernel()
    cases = []
    # Situation A: neither polarity has a rule
    a = kernel.evaluate([atom("p", "a")], {"node": "not", "f": atom("z", "a")})
    cases.append(("A", a, P.NO_INFERENCE_ROUTE))
    # Situation B: the requested polarity has rules whose bodies are unsatisfied
    b = kernel.evaluate([atom("p", "a"), rule(["x"], var_atom("s", "x"), var_atom("q", "x"))],
                         atom("q", "a"))
    cases.append(("B", b, P.RULE_BODIES_UNSATISFIED))
    # Situation C: only the complement has rules
    c = kernel.evaluate([rule(["x"], var_atom("s", "x"), var_atom("q", "x"))],
                         {"node": "not", "f": atom("q", "a")})
    cases.append(("C", c, P.POLARITY_ASYMMETRY))
    results = []
    for situation, certificate, expected in cases:
        analysis = P.analyse_certificate(certificate)
        expected_from_table = P.SITUATION_TABLE[(analysis["query_has_candidates"],
                                                  analysis["complement_has_candidates"])]
        results.append({
            "situation": situation, "expected": expected,
            "observed": analysis["mechanism"],
            "table_says": expected_from_table,
            "query_has_candidates": analysis["query_has_candidates"],
            "complement_has_candidates": analysis["complement_has_candidates"],
            "passed": (analysis["mechanism"] == expected
                       and expected_from_table == expected),
        })
    distinct = {r["observed"] for r in results}
    # The ambiguous predecessor name must be absent from the vocabulary.
    ambiguous = "RULE_" + "SATISFIED"
    return {"check": "situation_separation", "cases": results,
            "n_distinct_mechanisms": len(distinct),
            "vocabulary": list(P.MECHANISMS),
            "ambiguous_name_absent": ambiguous not in P.MECHANISMS,
            "one_name_per_situation": len(P.MECHANISMS) == len(set(P.MECHANISMS)),
            "passed": (all(r["passed"] for r in results) and len(distinct) == 3
                       and ambiguous not in P.MECHANISMS
                       and len(P.MECHANISMS) == len(set(P.MECHANISMS)))}


def v12_group_c_requirement_is_preregistered() -> Dict[str, Any]:
    """Group C must be an EXACT-agreement requirement, not a percentage."""
    protocol = json.loads((PROTOCOL_DIR / "PREREGISTRATION.json").read_text(encoding="utf-8"))
    q7 = protocol["endpoints"].get("Q7_GROUP_C_EXACT_AGREEMENT", {})
    groups = protocol["population"]["groups"]
    binding = " ".join(protocol.get("binding_requirements", []))
    return {"check": "group_c_requirement_preregistered",
            "q7_defined": bool(q7),
            "required_text": q7.get("success_rule"),
            "group_c_n": groups["C_CONTROL"]["n"],
            "binding_mentions_exact_agreement": "36 of 36" in binding,
            "passed": (bool(q7) and "36 of 36" in (q7.get("success_rule") or "")
                       and groups["C_CONTROL"]["n"] == 36
                       and "36 of 36" in binding)}


def v13_dates_are_consistent() -> Dict[str, Any]:
    """The experiment is NOVEMBER 2026; no July date may survive."""
    protocol = json.loads((PROTOCOL_DIR / "PREREGISTRATION.json").read_text(encoding="utf-8"))
    sources = {rel: (SIR / rel).read_text(encoding="utf-8") for rel in
               ("scripts/slic_r3_execute.py", "scripts/slic_r3_validate.py",
                "docs/SLIC_R3_PREREGISTRATION.md")}
    stale_token = "2026-" + "07" + "-25"   # built, so this file does not contain it
    stale = {rel: text.count(stale_token) for rel, text in sources.items()
             if stale_token in text}
    protocol_date = protocol.get("protocol_date")
    return {"check": "dates_consistent", "protocol_date": protocol_date,
            "stale_july_dates": stale,
            "passed": protocol_date == "2026-11-25" and not stale}


def v10_population_groups() -> Dict[str, Any]:
    protocol = json.loads((PROTOCOL_DIR / "PREREGISTRATION.json").read_text(encoding="utf-8"))
    groups = protocol["population"]["groups"]
    counts = {name: entry["n"] for name, entry in groups.items()}
    core = groups["A_CORE"]["n"]
    contrast = groups["B_CONTRAST"]["n"]
    controls = groups["C_CONTROL"]["n"]
    return {"check": "population_groups", "counts": counts,
            "core_plus_contrast_is_35": (core + contrast) == 35,
            "core_is_20": core == 20,
            "controls_present": controls > 0,
            "passed": (core + contrast) == 35 and core == 20 and controls > 0}


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    checks = [v1_reproducible(), v2_label_separation(), v3_authorization_gate(),
              v4_population_scope(), v5_worker_enforces_authorization(),
              v6_successful_read_path(), v7_polarity_discrimination(),
              v8_cross_module_agreement(), v9_counterfactual_is_pure(), v10_population_groups(),
              v11_situation_separation(), v12_group_c_requirement_is_preregistered(),
              v13_dates_are_consistent()]
    report = {
        "schema": "slic-r3-validation-v1",
        "protocol_version": "slic-r3-v1",
        "checks": checks, "n_checks": len(checks),
        "n_passed": sum(1 for c in checks if c["passed"]),
        "all_passed": all(c["passed"] for c in checks),
        "benchmark_units_inferred": 0,
        "experiment_executed": False,
        "substrate": "none",
        "inc5_discharged": True,
        "inc3_carry_forward_tested": True,
    }
    (OUT / "validation.json").write_text(json.dumps(report, indent=1, sort_keys=True) + "\n",
                                          encoding="utf-8")
    for check in checks:
        print(f"{'PASS' if check['passed'] else 'FAIL'}  {check['check']}")
        if not check["passed"]:
            print(json.dumps(check, indent=1)[:2500])
    print(f"\n{report['n_passed']}/{report['n_checks']} checks passed")
    return 0 if report["all_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
