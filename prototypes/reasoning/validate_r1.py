"""R1 validation suite: golden cases, corpus invariants, determinism, blindness.

Runs with the PROJECT interpreter and the standard library only. The FOLIO
structural comparison against LINC's converter lives in
`C:/Users/user/recon/r1_validate_folio.py` because it needs NLTK; everything
else is checked here, independently of that.

WHAT THIS PROVES AND WHAT IT DOES NOT. Passing means the encoder is
deterministic, label-blind, structurally sane on every sample, and exactly
right on the hand-derived golden cases. It does NOT prove that the encodings
are semantically correct in general, and it says NOTHING about SiR's ability
to reason over them. That is R2's question.
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from collections import Counter
from pathlib import Path

SIR = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(SIR))

from prototypes.reasoning import representation as R
from prototypes.reasoning.encoder import (encode_folio_record,
                                          encode_proofwriter_record)
from prototypes.reasoning.fol_parser import parse_folio_fol
from prototypes.reasoning.pw_parser import ADJECTIVES, STEMS, parse_sentence

DATA = Path("C:/Users/user/recon/data")
OUT = Path("C:/Users/user/recon/encoded")
RESULTS: list[dict] = []


def check(name: str, ok: bool, detail: str = "") -> bool:
    RESULTS.append({"check": name, "passed": bool(ok), "detail": detail})
    print(f"  {'PASS' if ok else 'FAIL'}  {name} {detail}")
    return ok


def atom(pred, *args):
    return R.atom(pred, *args)


def c(name):
    return R.const(name)


def v(name):
    return R.var(name)


def implies(a, b):
    return R.junction("implies", a, b)


def conj(a, b):
    return R.junction("and", a, b)


def neg(f):
    return R.negate(f)


def fa(x, body):
    return R.quantify("forall", x, body)


GOLDEN_PW = [
    ("The cat is red.", atom("red", c("cat"))),
    ("The cat is not red.", neg(atom("red", c("cat")))),
    ("The cat eats the dog.", atom("eat", c("cat"), c("dog"))),
    ("The cat does not eat the dog.", neg(atom("eat", c("cat"), c("dog")))),
    ("The dog does not see the rabbit.", neg(atom("see", c("dog"), c("rabbit")))),
    ("The bald eagle chases the dog.", atom("chase", c("bald_eagle"), c("dog"))),
    ("All red people are quiet.", fa("x", implies(atom("red", v("x")), atom("quiet", v("x"))))),
    ("All white people are not cold.", fa("x", implies(atom("white", v("x")), neg(atom("cold", v("x")))))),
    ("All young, red people are quiet.",
     fa("x", implies(conj(atom("young", v("x")), atom("red", v("x"))), atom("quiet", v("x"))))),
    ("All rough, furry things are quiet.",
     fa("x", implies(conj(atom("rough", v("x")), atom("furry", v("x"))), atom("quiet", v("x"))))),
    ("If someone is big then they are quiet.", fa("x", implies(atom("big", v("x")), atom("quiet", v("x"))))),
    ("If something is young then it is nice.", fa("x", implies(atom("young", v("x")), atom("nice", v("x"))))),
    ("If Fiona is big then Fiona is red.", implies(atom("big", c("fiona")), atom("red", c("fiona")))),
    ("If someone is quiet and not cold then they are red.",
     fa("x", implies(conj(atom("quiet", v("x")), neg(atom("cold", v("x")))), atom("red", v("x"))))),
    ("If someone is white and quiet then they are red.",
     fa("x", implies(conj(atom("white", v("x")), atom("quiet", v("x"))), atom("red", v("x"))))),
    ("If someone eats the squirrel and the squirrel eats the dog then they are nice.",
     fa("x", implies(conj(atom("eat", v("x"), c("squirrel")), atom("eat", c("squirrel"), c("dog"))),
                     atom("nice", v("x"))))),
    ("If someone chases the bear and they are red then they visit the dog.",
     fa("x", implies(conj(atom("chase", v("x"), c("bear")), atom("red", v("x"))),
                     atom("visit", v("x"), c("dog"))))),
    ("If someone is big and they see the rabbit then the rabbit eats the cat.",
     fa("x", implies(conj(atom("big", v("x")), atom("see", v("x"), c("rabbit"))),
                     atom("eat", c("rabbit"), c("cat"))))),
    ("If the cat is red then it is quiet.", implies(atom("red", c("cat")), atom("quiet", c("cat")))),
    ("If someone is not big then they are not nice.",
     fa("x", implies(neg(atom("big", v("x"))), neg(atom("nice", v("x")))))),
    # plural negation, pinned after the validation suite caught it missing
    ("If someone likes the cow and they do not eat the cat then they do not eat the bald eagle.",
     fa("x", implies(conj(atom("like", v("x"), c("cow")), neg(atom("eat", v("x"), c("cat")))),
                     neg(atom("eat", v("x"), c("bald_eagle")))))),
]

GOLDEN_FOL = [
    ("∀x (TalentShows(x) → Engaged(x))",
     fa("x", implies(atom("TalentShows", v("x")), atom("Engaged", v("x"))))),
    ("¬Top10(thelegendofzelda)", neg(atom("Top10", c("thelegendofzelda")))),
    ("(Engaged(bonnie) ∧ Students(bonnie)) ⊕ (¬Engaged(bonnie) ∧ ¬Students(bonnie))",
     R.junction("xor",
                conj(atom("Engaged", c("bonnie")), atom("Students", c("bonnie"))),
                conj(neg(atom("Engaged", c("bonnie"))), neg(atom("Students", c("bonnie")))))),
    ("∀x ∀y (Game(x) ∧ InTop10(x) ∧ Created(x, y) → Japanese(y))",
     fa("x", fa("y", implies(conj(conj(atom("Game", v("x")), atom("InTop10", v("x"))),
                                  atom("Created", v("x"), v("y"))),
                             atom("Japanese", v("y")))))),
]


def main() -> int:
    print("=" * 70)
    print("1. GOLDEN CASES: hand-derived formulas, exact structural equality")
    print("=" * 70)
    ok = True
    for text, expected in GOLDEN_PW:
        got = parse_sentence(text)
        ok &= check(f"PW  {text[:58]}", got == expected,
                    "" if got == expected else f"\n       got      {R.canonical(got)}\n       expected {R.canonical(expected)}")
    for text, expected in GOLDEN_FOL:
        got = parse_folio_fol(text)
        ok &= check(f"FOL {text[:58]}", got == expected,
                    "" if got == expected else f"\n       got      {R.canonical(got)}\n       expected {R.canonical(expected)}")

    print("\n" + "=" * 70)
    print("2. CORPUS ENCODING (360 ProofWriter + 182 FOLIO samples)")
    print("=" * 70)
    pw_rows = [json.loads(l) for l in (DATA / "proofwriter_eval_360.jsonl").read_text().splitlines()]
    fol_rows = [json.loads(l) for l in (DATA / "folio_eval_182.jsonl").read_text().splitlines()]
    pw_encoded = [encode_proofwriter_record(r) for r in pw_rows]
    fol_encoded = [encode_folio_record(r) for r in fol_rows]
    ok &= check("ProofWriter: every sample complete",
                all(e["status"] == "complete" for e in pw_encoded),
                f"{sum(e['status']=='complete' for e in pw_encoded)}/{len(pw_encoded)}")
    ok &= check("FOLIO: every sample complete",
                all(e["status"] == "complete" for e in fol_encoded),
                f"{sum(e['status']=='complete' for e in fol_encoded)}/{len(fol_encoded)}")

    print("\n" + "=" * 70)
    print("3. STRUCTURAL INVARIANTS over every encoded sentence")
    print("=" * 70)
    bad_free, bad_constant, bad_negation, bad_quantifier, bad_arity = [], [], [], [], []
    for e in pw_encoded + fol_encoded:
        for item in list(e["premises"]) + [e["conclusion"]]:
            if not item["ok"]:
                continue
            f = item["formula"]
            source = item["source"]
            if R.free_variables(f):
                bad_free.append((e["id"], source))
            for node in R.walk(f):
                if node.get("node") == "const":
                    name = node["name"]
                    tokens = set(name.split("_"))
                    if ("_and_" in name or name.split("_")[0] in STEMS
                            or name in ("is", "are", "does")
                            or tokens & {"they", "them", "it", "he", "she", "their",
                                         "someone", "something", "do", "does", "not",
                                         "is", "are"}):
                        bad_constant.append((e["id"], name, source[:70]))
                if node.get("node") == "atom":
                    pred, arity = node["pred"], len(node["args"])
                    if pred in ADJECTIVES and arity != 1:
                        bad_arity.append((e["id"], pred, arity))
                    if pred in STEMS and arity != 2:
                        bad_arity.append((e["id"], pred, arity))
            if e["suite"] == "proofwriter":
                nodes = {n.get("node") for n in R.walk(f)}
                lowered = source.lower()
                if (" not " in f" {lowered} " or "does not" in lowered) and "not" not in nodes:
                    bad_negation.append((e["id"], source))
                if (lowered.startswith("all ") or lowered.startswith("if someone")
                        or lowered.startswith("if something")) and f.get("node") != "forall":
                    bad_quantifier.append((e["id"], source))
    ok &= check("no free variables anywhere", not bad_free, str(bad_free[:4]))
    ok &= check("no constant swallowed a conjunction or a verb", not bad_constant,
                str(bad_constant[:4]))
    ok &= check("every negated sentence encodes a 'not' node", not bad_negation,
                str(bad_negation[:4]))
    ok &= check("every universal rule is quantified at the root", not bad_quantifier,
                str(bad_quantifier[:4]))
    ok &= check("predicate arities: adjectives 1, verbs 2", not bad_arity,
                str(bad_arity[:4]))

    print("\n" + "=" * 70)
    print("4. DETERMINISM, and BLINDNESS to answers and depths")
    print("=" * 70)
    again = [encode_proofwriter_record(r) for r in pw_rows]
    ok &= check("re-encoding the same input is byte-identical",
                [e["sha256"] for e in again] == [e["sha256"] for e in pw_encoded])
    fol_again = [encode_folio_record(r) for r in fol_rows]
    ok &= check("FOLIO re-encoding is byte-identical",
                [e["sha256"] for e in fol_again] == [e["sha256"] for e in fol_encoded])

    stripped = [encode_proofwriter_record({"id": r["id"], "premises": r["premises"],
                                           "conclusion": r["conclusion"]})
                for r in pw_rows]
    ok &= check("identical output with label and depth ABSENT",
                [e["sha256"] for e in stripped] == [e["sha256"] for e in pw_encoded])
    permuted_rows = []
    for i, r in enumerate(pw_rows):
        other = pw_rows[(i + 37) % len(pw_rows)]
        permuted_rows.append({**r, "label": other["label"], "depth": other["depth"]})
    permuted = [encode_proofwriter_record(r) for r in permuted_rows]
    ok &= check("identical output with labels and depths PERMUTED",
                [e["sha256"] for e in permuted] == [e["sha256"] for e in pw_encoded])

    print("\n" + "=" * 70)
    print("5. ENCODED ARTEFACTS AND DIGESTS")
    print("=" * 70)
    OUT.mkdir(parents=True, exist_ok=True)
    digests = {}
    for name, records in [("proofwriter_encoded", pw_encoded), ("folio_encoded", fol_encoded)]:
        path = OUT / f"{name}.jsonl"
        with path.open("w", encoding="utf-8") as fh:
            for e in records:
                fh.write(json.dumps(e, ensure_ascii=False, sort_keys=True) + "\n")
        digests[name] = hashlib.sha256(path.read_bytes()).hexdigest()
        print(f"   {name}: {len(records)} records, sha256 {digests[name]}")

    report = {"checks": RESULTS, "n_passed": sum(r["passed"] for r in RESULTS),
              "n_checks": len(RESULTS), "artefact_sha256": digests,
              "n_golden": len(GOLDEN_PW) + len(GOLDEN_FOL)}
    (DATA / "r1_validation_report.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    print(f"\nRESULT: {report['n_passed']}/{report['n_checks']} checks passed")
    print("wrote", DATA / "r1_validation_report.json")
    return 0 if report["n_passed"] == report["n_checks"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
