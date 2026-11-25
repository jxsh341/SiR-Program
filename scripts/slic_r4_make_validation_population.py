"""Generate the SLIC-R4 constructed VALIDATION population.

These are SYNTHETIC cases with known expected behaviour. They exist to
validate the IMPLEMENTATION - the shadow arms, the executor, the authorization
boundary and the non-interference instrumentation. They are NOT the experimental
population and they are not drawn from it.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

SIR = Path("C:/Users/user/SIR program")
OUT = SIR / "results/slic_r4_implementation/validation_population.json"


def atom(pred, *args):
    """A ground atom: every argument is a CONSTANT."""
    return {"node": "atom", "pred": pred,
            "args": [{"node": "const", "name": a} for a in args]}


def var_atom(pred, *args):
    """An atom whose arguments may be BOUND variables."""
    nodes = []
    for argument in args:
        if argument.startswith("?"):
            nodes.append({"node": "var", "name": argument[1:]})
        else:
            nodes.append({"node": "const", "name": argument})
    return {"node": "atom", "pred": pred, "args": nodes}


def rule(variables, body, head):
    node = {"node": "implies", "left": body, "right": head}
    for name in reversed(list(variables)):
        node = {"node": "forall", "var": name, "body": node}
    return node


def not_(literal):
    return {"node": "not", "f": literal}


def build():
    units = []

    # 1. a plainly derivable query: the shadow must add nothing
    units.append({
        "id": "VAL-01-DERIVABLE", "group": "V_DERIVABLE", "stratum": "VAL", "family": "VAL",
        "depth": 0, "expected_shadow": "no_route",
        "premises": [atom("p", "a"), rule(["x"], var_atom("p", "?x"), var_atom("q", "?x"))],
        "query": atom("q", "a"),
        "expectation": ("production derives q(a); the shadow must discover no complementary "
                        "route and add nothing")})

    # 2. a negated query whose complement IS derivable: production answers False
    units.append({
        "id": "VAL-02-NEG-DERIVABLE-COMPLEMENT", "group": "V_NEG_DERIVABLE", "stratum": "VAL",
        "family": "VAL", "depth": 0, "expected_shadow": "no_route",
        "premises": [atom("p", "a"), rule(["x"], var_atom("p", "?x"), var_atom("q", "?x"))],
        "query": not_(atom("q", "a")),
        "expectation": ("the complement q(a) is derivable, so production answers False; the "
                        "shadow must add nothing")})

    # 3. an R3-like case: the complement HAS a candidate route whose body is unsatisfied
    units.append({
        "id": "VAL-03-ROUTE-BLOCKED-BY-ABSENT-PREMISE", "group": "V_ROUTE_BLOCKED",
        "stratum": "VAL", "family": "VAL", "depth": 0, "expected_shadow": "route_blocked",
        "premises": [atom("p", "a"), rule(["x"], var_atom("s", "?x"), var_atom("q", "?x"))],
        "query": not_(atom("q", "a")),
        "expectation": ("the complement q(a) has a candidate route whose body s(a) is absent: "
                        "discovery finds the route, evaluation is blocked by an absent premise, "
                        "and NO additional derivation may be claimed")})

    # 4. no candidate rules at all
    units.append({
        "id": "VAL-04-NO-ROUTE", "group": "V_NO_ROUTE", "stratum": "VAL", "family": "VAL",
        "depth": 0, "expected_shadow": "no_route",
        "premises": [atom("p", "a")],
        "query": atom("r", "a"),
        "expectation": "neither polarity has a candidate rule: discovery finds nothing"})

    # 5. a chain deeper than production's closure-iteration budget: the H2 case
    chain = [atom("s0", "a")]
    depth = 60
    for index in range(depth):
        chain.append(rule(["x"], var_atom(f"s{index}", "?x"), var_atom(f"s{index + 1}", "?x")))
    units.append({
        "id": "VAL-05-DEEP-CHAIN-BUDGET", "group": "V_BUDGET", "stratum": "VAL", "family": "VAL",
        "depth": depth, "expected_shadow": "budget_interrupted",
        "premises": chain,
        "query": atom(f"s{depth}", "a"),
        "expectation": ("the chain is deeper than production's closure-iteration budget, so "
                        "production's fixed point is interrupted while the relaxed arm reaches "
                        "it: the H2 case, and the source of any additional derivation")})

    payload = {
        "schema": "slic-r4-validation-population-v1",
        "purpose": ("constructed cases that validate the IMPLEMENTATION; this is NOT the "
                    "experimental population and shares no unit with it"),
        "n_units": len(units),
        "units": units,
    }
    return payload


def main() -> int:
    payload = build()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(payload, indent=1, sort_keys=True, ensure_ascii=False) + "\n"
    OUT.write_text(text, encoding="utf-8")
    print(hashlib.sha256(text.encode("utf-8")).hexdigest(), OUT.name)
    print("units:", payload["n_units"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
