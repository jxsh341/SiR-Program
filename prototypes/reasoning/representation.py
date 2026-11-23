"""R1 FORMAL REPRESENTATION SPECIFICATION (version 1.0.0, 2026-11-23)

A small, explicit first-order term language. It is the ONLY structure the R2
SiR-inference stage will consume, and it is deliberately independent of any
external prover, parser or language model.

FORMULA GRAMMAR
---------------
    formula   ::= atom | negation | junction | implication | biconditional
                | xor | universal | existential
    atom      ::= PREDICATE '(' term (',' term)* ')'        -- arity >= 1
    negation  ::= 'not' formula
    junction  ::= formula ('and' | 'or') formula            -- BINARY, nested
    implication      ::= formula 'implies' formula
    biconditional    ::= formula 'iff' formula
    xor              ::= formula 'xor' formula              -- EXCLUSIVE or,
                          kept as a first-class node, never silently expanded
    universal ::= 'forall' VAR '.' formula
    existential ::= 'exists' VAR '.' formula
    term      ::= CONSTANT | VARIABLE

CANONICAL SERIALISATION
-----------------------
JSON objects with a "node" tag, serialised with json.dumps(sort_keys=True,
separators=(",", ":")) so that two encodings of the same input are
byte-identical. Node tags and fields:

    {"node":"atom","pred":str,"args":[term,...]}
    {"node":"const","name":str}
    {"node":"var","name":str}
    {"node":"not","f":formula}
    {"node":"and","left":formula,"right":formula}
    {"node":"or","left":formula,"right":formula}
    {"node":"implies","left":formula,"right":formula}
    {"node":"iff","left":formula,"right":formula}
    {"node":"xor","left":formula,"right":formula}
    {"node":"forall","var":str,"body":formula}
    {"node":"exists","var":str,"body":formula}

CONJUNCTIONS AND DISJUNCTIONS OF MORE THAN TWO ITEMS are nested to the LEFT in
SOURCE ORDER: (a & b & c) == and(and(a,b),c). Nothing is flattened, sorted or
reordered, because order is part of what fidelity means here.

VARIABLES keep their SOURCE names and every quantifier carries its own binder;
nothing is alpha-renamed, so scope is inspectable exactly as written. A
free-variable analysis is provided for validation, not for rewriting.

LABEL BLINDNESS. No function in this package reads a benchmark answer, label,
proof depth or proof annotation. The encoder's output must be identical whether
those fields are present, absent or permuted; a test enforces this.

ENCODING IS NOT INFERENCE. Nothing here decides truth, entailment or
satisfiability, and no function calls a theorem prover.
"""
from __future__ import annotations

import hashlib
import json
import re
from typing import Any, Dict, Iterable, List, Mapping, Sequence

SPEC_VERSION = "1.0.0"

#: Node tags that take a single subformula.
UNARY = {"not": "f"}
#: Node tags that take a left and a right subformula.
BINARY = {"and": ("left", "right"), "or": ("left", "right"),
          "implies": ("left", "right"), "iff": ("left", "right"),
          "xor": ("left", "right")}
#: Node tags that bind a variable.
BINDERS = {"forall", "exists"}


def const(name: str) -> Dict[str, Any]:
    return {"node": "const", "name": name}


def var(name: str) -> Dict[str, Any]:
    return {"node": "var", "name": name}


def atom(pred: str, *args: Dict[str, Any]) -> Dict[str, Any]:
    if not args:
        raise ValueError(f"an atom needs at least one argument: {pred}")
    return {"node": "atom", "pred": pred, "args": list(args)}


def negate(f: Dict[str, Any]) -> Dict[str, Any]:
    return {"node": "not", "f": f}


def junction(kind: str, left: Dict[str, Any], right: Dict[str, Any]) -> Dict[str, Any]:
    if kind not in BINARY:
        raise ValueError(f"unknown connective {kind!r}")
    return {"node": kind, "left": left, "right": right}


def quantify(kind: str, variable: str, body: Dict[str, Any]) -> Dict[str, Any]:
    if kind not in BINDERS:
        raise ValueError(f"unknown quantifier {kind!r}")
    return {"node": kind, "var": variable, "body": body}


def canonical(formula: Mapping[str, Any]) -> str:
    """The one canonical string form of a formula."""
    return json.dumps(formula, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False)


def digest(formula: Mapping[str, Any]) -> str:
    return hashlib.sha256(canonical(formula).encode("utf-8")).hexdigest()


def walk(formula: Mapping[str, Any]) -> Iterable[Mapping[str, Any]]:
    """Every node, in a fixed pre-order. Used by the validators."""
    yield formula
    node = formula.get("node")
    if node == "atom":
        return
    if node in UNARY:
        yield from walk(formula[UNARY[node]])
    elif node in BINARY:
        left, right = BINARY[node]
        yield from walk(formula[left])
        yield from walk(formula[right])
    elif node in BINDERS:
        yield from walk(formula["body"])


def free_variables(formula: Mapping[str, Any]) -> List[str]:
    """Variables that occur without a binder, reported in sorted order.

    A rule with a free variable is usually an encoding defect (a pronoun that
    was not resolved), so the validator treats this as a first-class signal.
    """
    found: set[str] = set()

    def visit(f: Mapping[str, Any], bound: set[str]) -> None:
        node = f.get("node")
        if node == "var":
            if f["name"] not in bound:
                found.add(f["name"])
        elif node == "atom":
            for a in f["args"]:
                visit(a, bound)
        elif node in UNARY:
            visit(f[UNARY[node]], bound)
        elif node in BINARY:
            left, right = BINARY[node]
            visit(f[left], bound)
            visit(f[right], bound)
        elif node in BINDERS:
            visit(f["body"], bound | {f["var"]})

    visit(formula, set())
    return sorted(found)


def predicates(formula: Mapping[str, Any]) -> List[str]:
    """Every predicate symbol with its arity, in sorted order."""
    seen = {(n["pred"], len(n["args"])) for n in walk(formula) if n.get("node") == "atom"}
    return sorted(f"{p}/{a}" for p, a in seen)


# ---------------------------------------------------------------------------
# NLTK rendering, used ONLY as a deterministic reference target for validation
# ---------------------------------------------------------------------------

def to_nltk(formula: Mapping[str, Any], *, expand_xor: bool = True,
            linc_style: bool = True) -> str:
    """Render in NLTK's ASCII syntax, for comparison against LINC's converter.

    This is a rendering, not a reasoning step. LINC's `convert_to_nltk_rep` is
    deterministic string rewriting, so comparing against it needs no prover.

    expand_xor: XOR has no NLTK surface form, so for VALIDATION ONLY it is
    rendered by its definition, (A & -B) | (-A & B). The stored AST always
    keeps the first-class `xor` node; nothing is expanded in the artefact.

    linc_style: apply LINC's constant normalisation when rendering constants --
    multi-letter lowercase constants are capitalised, digits become Zero..Nine,
    '.' becomes Dot, '’' is dropped, 'Ś'->'S', 'ą'->'a'. NLTK treats
    capitalised identifiers as constants and lowercase ones as variables, so
    this is required for a STRUCTURAL comparison, not a cosmetic choice.
    """
    node = formula.get("node")
    if node == "atom":
        args = ", ".join(to_nltk(a, expand_xor=expand_xor, linc_style=linc_style)
                         for a in formula["args"])
        pred = formula["pred"]
        if linc_style:
            # LINC's character map is applied to the WHOLE formula string, so
            # digits inside predicate names are spelled out too: Top10 becomes
            # TopOneZero. Predicate names are never capitalised by its rule.
            for k, v in _LINC_CHAR_MAP.items():
                pred = pred.replace(k, v)
        return f"{pred}({args})"
    if node == "const":
        name = formula["name"]
        if linc_style:
            # LINC capitalises every run of 2+ lowercase letters that is not
            # followed by '(': `fifa22` -> `Fifa22`, `strangerThings` ->
            # `StrangerThings`. A fullmatch would miss both, which is exactly
            # what the first comparison caught.
            name = re.sub(r"\b([a-z]{2,})(?!\()",
                          lambda m: m.group(1).capitalize(), name)
            for k, v in _LINC_CHAR_MAP.items():
                name = name.replace(k, v)
        return name
    if node == "var":
        return formula["name"]
    if node == "xor" and expand_xor:
        expanded = R_xor_expansion(formula)
        return to_nltk(expanded, expand_xor=True, linc_style=linc_style)
    if node == "not":
        return "-" + _wrap(formula["f"], parent="not",
                           expand_xor=expand_xor, linc_style=linc_style)
    if node in BINARY:
        left, right = BINARY[node]
        symbol = {"and": "&", "or": "|", "implies": "->", "iff": "<->",
                  "xor": "XOR"}[node]
        return (f"{_wrap(formula[left], parent=node, expand_xor=expand_xor, linc_style=linc_style)}"
                f" {symbol} "
                f"{_wrap(formula[right], parent=node, expand_xor=expand_xor, linc_style=linc_style)}")
    if node in BINDERS:
        q = "all" if node == "forall" else "exists"
        return f"{q} {formula['var']}.{_wrap(formula['body'], parent=node, expand_xor=expand_xor, linc_style=linc_style)}"
    raise ValueError(f"cannot render {node!r}")


#: LINC's character map, restricted to the entries that can appear inside a
#: constant. Applied only when rendering for the comparison.
_LINC_CHAR_MAP = {"0": "Zero", "1": "One", "2": "Two", "3": "Three", "4": "Four",
                  "5": "Five", "6": "Six", "7": "Seven", "8": "Eight", "9": "Nine",
                  ".": "Dot", "Ś": "S", "ą": "a", "’": ""}


def R_xor_expansion(formula: Mapping[str, Any]) -> Dict[str, Any]:
    """(A xor B) == ((A & -B) | (-A & B)), used for validation rendering only."""
    a, b = formula["left"], formula["right"]
    return junction("or",
                    junction("and", a, negate(b)),
                    junction("and", negate(a), b))


#: Precedence used when deciding where parentheses are needed, and the
#: precedence the FOLIO parser itself uses. Documented, because an
#: undocumented precedence convention is a silent fidelity risk.
PRECEDENCE = {"iff": 1, "implies": 2, "xor": 3, "or": 4, "and": 5,
              "not": 6, "atom": 7, "forall": 0, "exists": 0}


def _wrap(f: Mapping[str, Any], parent: str, *, expand_xor: bool = True,
          linc_style: bool = True) -> str:
    text = to_nltk(f, expand_xor=expand_xor, linc_style=linc_style)
    node = f.get("node")
    if node in ("atom", "const", "var"):
        return text
    child = PRECEDENCE.get(node, 7)
    parent_prec = PRECEDENCE.get(parent, 7)
    if parent == "not":
        return text if child > parent_prec else f"({text})"
    if parent in BINDERS:
        # A compound body MUST be parenthesised: NLTK reads `all x.P -> Q`
        # with the arrow outside the quantifier, which is a different
        # formula, not a different spelling of the same one.
        return text if node in ("atom", "const", "var") else f"({text})"
    return text if child > parent_prec else f"({text})"
