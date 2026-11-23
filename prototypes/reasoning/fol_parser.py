"""A deterministic recursive-descent parser for FOLIO's Unicode FOL.

No language model, no prover, no statistics: a hand-written grammar over the
syntax the dataset actually uses, with every construction it does not support
reported as an explicit error rather than skipped.

Source syntax (as shipped by `benlipkin/folio`):
    ∀x ∃y            quantifiers, single-letter variables
    ¬  ∧  ∨  →  ↔  ⟷  ⊕   connectives
    Predicate(arg, arg)    atoms, arity >= 1
    parentheses

PRECEDENCE, loosest to tightest:  ↔  <  →  <  ⊕  <  ∨  <  ∧  <  ¬
A quantifier's body is parsed at the loosest level, so `∀x P(x) → Q(x)` reads
as `∀x (P(x) → Q(x))`; parentheses override it in the usual way. This
convention is stated in the representation spec and is checked against LINC's
converter by the validator.
"""
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Tuple

from . import representation as R


class FOLParseError(ValueError):
    """A construction this parser does not support. Always reported."""


# Identifiers are Unicode-aware: FOLIO contains names such as
# `LostToIgaŚwiątek`, and constants such as `y42.3billion` that carry an
# internal period. Both were found by the first validation run, not guessed.
_ID = r"[\w\-'’]+(?:\.[\w\-'’]+)*"
_TOKEN = re.compile(
    r"\s*(?:(?P<quant>[∀∃])|(?P<conn>[¬∧∨→↔⟷⊕])|(?P<lp>\()|(?P<rp>\))"
    r"|(?P<comma>,)|(?P<id>" + _ID + r")|(?P<other>\S))", re.UNICODE)


def tokenize(text: str) -> List[Tuple[str, str]]:
    tokens: List[Tuple[str, str]] = []
    pos = 0
    while pos < len(text):
        m = _TOKEN.match(text, pos)
        if not m:
            raise FOLParseError(f"cannot tokenize at {pos}: {text[pos:pos+20]!r}")
        pos = m.end()
        kind = m.lastgroup or "other"
        value = m.group(kind)
        tokens.append((kind, value))
    return tokens


class _Parser:
    def __init__(self, text: str):
        self.text = text
        self.tokens = tokenize(text)
        self.i = 0

    def peek(self) -> Tuple[str, str]:
        return self.tokens[self.i] if self.i < len(self.tokens) else ("end", "")

    def take(self) -> Tuple[str, str]:
        tok = self.peek()
        self.i += 1
        return tok

    def expect(self, kind: str, value: Optional[str] = None) -> Tuple[str, str]:
        tok = self.take()
        if tok[0] != kind or (value is not None and tok[1] != value):
            raise FOLParseError(f"expected {kind} {value or ''}, got {tok} in {self.text!r}")
        return tok

    def parse(self) -> Dict[str, Any]:
        f = self.parse_iff()
        if self.i != len(self.tokens):
            raise FOLParseError(f"trailing tokens {self.tokens[self.i:]} in {self.text!r}")
        return f

    # -- precedence levels -------------------------------------------------
    def parse_iff(self) -> Dict[str, Any]:
        left = self.parse_implies()
        while self.peek()[0] == "conn" and self.peek()[1] in ("↔", "⟷"):
            self.take()
            left = R.junction("iff", left, self.parse_implies())
        return left

    def parse_implies(self) -> Dict[str, Any]:
        left = self.parse_xor()
        while self.peek()[0] == "conn" and self.peek()[1] == "→":
            self.take()
            left = R.junction("implies", left, self.parse_xor())
        return left

    def parse_xor(self) -> Dict[str, Any]:
        left = self.parse_or()
        while self.peek()[0] == "conn" and self.peek()[1] == "⊕":
            self.take()
            left = R.junction("xor", left, self.parse_or())
        return left

    def parse_or(self) -> Dict[str, Any]:
        left = self.parse_and()
        while self.peek()[0] == "conn" and self.peek()[1] == "∨":
            self.take()
            left = R.junction("or", left, self.parse_and())
        return left

    def parse_and(self) -> Dict[str, Any]:
        left = self.parse_unary()
        while self.peek()[0] == "conn" and self.peek()[1] == "∧":
            self.take()
            left = R.junction("and", left, self.parse_unary())
        return left

    def parse_unary(self) -> Dict[str, Any]:
        kind, value = self.peek()
        if kind == "conn" and value == "¬":
            self.take()
            return R.negate(self.parse_unary())
        if kind == "quant":
            self.take()
            variables = [self.expect("id")[1]]
            while self.peek()[0] == "comma":
                self.take()
                variables.append(self.expect("id")[1])
            body = self.parse_iff()
            for v in reversed(variables):
                self._check_variable(v)
                body = R.quantify("forall" if value == "∀" else "exists", v, body)
            return body
        if kind == "lp":
            self.take()
            f = self.parse_iff()
            self.expect("rp")
            return f
        if kind == "id":
            return self.parse_atom()
        raise FOLParseError(f"unexpected token {kind} {value!r} in {self.text!r}")

    def parse_atom(self) -> Dict[str, Any]:
        name = self.expect("id")[1]
        if self.peek()[0] != "lp":
            # A bare identifier is not a formula in this grammar.
            raise FOLParseError(f"bare identifier {name!r} where an atom was expected "
                                f"in {self.text!r}")
        self.take()
        args: List[Dict[str, Any]] = []
        if self.peek()[0] != "rp":
            args.append(self.parse_term())
            while self.peek()[0] == "comma":
                self.take()
                args.append(self.parse_term())
        self.expect("rp")
        return R.atom(name, *args)

    def parse_term(self) -> Dict[str, Any]:
        kind, value = self.take()
        if kind != "id":
            raise FOLParseError(f"expected a term, got {kind} {value!r} in {self.text!r}")
        if len(value) == 1 and value.islower() and value.isalpha():
            return R.var(value)
        return R.const(value)

    @staticmethod
    def _check_variable(name: str) -> None:
        if not (len(name) == 1 and name.islower() and name.isalpha()):
            raise FOLParseError(f"unsupported quantified variable {name!r}: this grammar "
                                "binds single lowercase letters")


def parse_folio_fol(text: str) -> Dict[str, Any]:
    """Parse one FOLIO FOL expression into the R1 representation."""
    if not isinstance(text, str) or not text.strip():
        raise FOLParseError("empty FOL expression")
    return _Parser(text.strip()).parse()
