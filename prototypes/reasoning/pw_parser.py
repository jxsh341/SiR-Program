"""A deterministic, word-level parser for ProofWriter's controlled English.

No language model, no statistical parser, no prover, and no use of a sample's
answer or proof depth. It either produces a formula or raises PWParseError
with a machine-readable reason; nothing is silently discarded.

THE GRAMMAR IS WORD-LEVEL, not regex-over-whole-string. That distinction
matters: a regex will happily read `someone chases the bear and they are red`
as a copula clause whose subject is `someone chases the bear and they`, which
is nonsense. Here, clause boundaries are found from the verb positions and a
CLOSED lexicon, so conjunctions cannot be swallowed.

CLOSED LEXICON, measured from the 360-sample evaluation corpus (not guessed):
  adjectives: big blue cold furry green kind nice quiet red rough round smart
              white young
  verbs:      eats sees chases needs likes visits
              (stems eat see chase need like visit; `does not eat` shares the
              stem with `eats`)
Anything outside these lists is an ERROR with a reason code, never a guess.

SUPPORTED FORMS
  The cat is red.                        red(cat)
  The cat is not red.                    -red(cat)
  The cat eats the dog.                  eat(cat, dog)
  The cat does not eat the dog.          -eat(cat, dog)
  Someone is white and quiet.            white(x) & quiet(x)
  All red people are quiet.              all x.(red(x) -> quiet(x))
  All white people are not cold.         all x.(white(x) -> -cold(x))
  All young, red people are quiet.       all x.((young(x) & red(x)) -> quiet(x))
  If someone is big then they are quiet. all x.(big(x) -> quiet(x))
  If Fiona is big then Fiona is red.     big(fiona) -> red(fiona)
  If someone eats the squirrel and the squirrel eats the dog then they are nice.
                                         all x.((eat(x, squirrel) & eat(squirrel, dog)) -> nice(x))

NOUN PHRASES are taken verbatim (articles dropped), so `bald eagle` stays ONE
constant. Pronouns someone/something introduce the rule's variable; they/it
refer to it. A pronoun with no variable resolves to the single ground subject
of the preceding clause when there is exactly one (a documented anaphora rule),
and is an ERROR otherwise.

COMPOUND OBJECTS (`eats the dog and the rabbit`) are NOT supported: the
representation has binary predicates with single arguments, so such a sentence
would be reported as unsupported rather than approximated.
"""
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Tuple

from . import representation as R


class PWParseError(ValueError):
    """An unsupported or unrecognised construction. Carries a reason code."""

    def __init__(self, reason: str, detail: str):
        super().__init__(f"{reason}: {detail}")
        self.reason = reason
        self.detail = detail


ADJECTIVES = {
    "big", "blue", "cold", "furry", "green", "kind", "nice", "quiet", "red",
    "rough", "round", "smart", "white", "young",
}
FINITE_TO_STEM = {"eats": "eat", "sees": "see", "chases": "chase",
                  "needs": "need", "likes": "like", "visits": "visit"}
# The base form is finite after `they` / plural subjects (`they like the cat`),
# and maps to the SAME predicate as the third-person form. `does not eat` is
# still handled by the auxiliary branch, which is reached first.
FINITE_TO_STEM.update({stem: stem for stem in set(FINITE_TO_STEM.values())})
STEMS = set(FINITE_TO_STEM.values())
COPULA = {"is", "are"}
_QUANT_SUBJECTS = {"someone", "something"}
_PRONOUNS = {"they", "them", "it", "he", "she", "their"}
_ARTICLES = {"the", "a", "an"}


def _np_name(words: List[str]) -> str:
    """A noun phrase as written, minus articles, as one constant name."""
    kept = [w for w in words if w.lower() not in _ARTICLES]
    if not kept:
        raise PWParseError("empty_noun_phrase", " ".join(words))
    return "_".join(w.lower() for w in kept)


class _Context:
    """The state a rule's clauses share: its variable and its last subject."""

    def __init__(self) -> None:
        self.variable: Optional[str] = None
        self.last_subject: Optional[Dict[str, Any]] = None
        self.anaphora_resolutions = 0

    def subject(self, words: List[str]) -> Dict[str, Any]:
        if not words:
            if self.variable is not None:
                return R.var(self.variable)
            raise PWParseError("empty_subject", "no subject before the verb")
        first = words[0].lower()
        if len(words) == 1 and first in _QUANT_SUBJECTS:
            if self.variable is None:
                self.variable = "x"
            term = R.var(self.variable)
        elif len(words) == 1 and first in _PRONOUNS:
            if self.variable is not None:
                term = R.var(self.variable)
            elif self.last_subject is not None:
                term = self.last_subject
                self.anaphora_resolutions += 1
            else:
                raise PWParseError("unresolved_pronoun", " ".join(words))
        else:
            term = R.const(_np_name(words))
        self.last_subject = term
        return term


def _predicates(ctx: _Context, subject: Dict[str, Any], words: List[str],
                ) -> Tuple[Dict[str, Any], List[str]]:
    """A (possibly conjoined) adjective predicate list; returns the formula and
    the remaining words. `and` continues the list only when the next word is an
    adjective AND the word after it is not a verb -- otherwise it starts a new
    clause, which is the distinction a regex cannot make."""
    formulas: List[Dict[str, Any]] = []
    negated = False
    i = 0
    if words and words[0].lower() == "not":
        negated = True
        i = 1
    expect_adjective = True
    while i < len(words):
        w = words[i].lower().rstrip(",")
        if expect_adjective:
            if w not in ADJECTIVES:
                raise PWParseError("unsupported_predicate", w)
            formulas.append(R.atom(w, subject))
            expect_adjective = False
            i += 1
            continue
        if words[i] == ",":
            expect_adjective = True
            i += 1
            continue
        if words[i].lower() == "and":
            nxt = words[i + 1].lower() if i + 1 < len(words) else ""
            after = words[i + 2].lower() if i + 2 < len(words) else ""
            if nxt == "not" and after in ADJECTIVES:
                # `quiet and not cold`: a NEGATED conjunct, not a new clause.
                # This was the last unsupported pattern in the corpus.
                formulas.append(R.negate(R.atom(after, subject)))
                i += 3
                expect_adjective = False
                continue
            if nxt in ADJECTIVES and after not in COPULA and after not in FINITE_TO_STEM \
                    and after != "does":
                expect_adjective = True
                i += 1
                continue
        break
    if not formulas:
        raise PWParseError("empty_predicate", " ".join(words))
    out = formulas[0]
    for f in formulas[1:]:
        out = R.junction("and", out, f)
    if negated:
        out = R.negate(out)
    return out, words[i:]


def _object(ctx: _Context, words: List[str]) -> Tuple[Dict[str, Any], List[str]]:
    """An object noun phrase ends at a clause boundary, never inside it."""
    taken: List[str] = []
    i = 0
    while i < len(words):
        if words[i].lower() == "and":
            break
        taken.append(words[i])
        i += 1
    if not taken:
        raise PWParseError("empty_object", " ".join(words))
    term = ctx.subject(taken)
    return term, words[i:]


def _clause(ctx: _Context, words: List[str],
            default_subject: Optional[Dict[str, Any]] = None,
            ) -> Tuple[Dict[str, Any], List[str]]:
    """One clause; returns the formula and the words after its boundary."""
    if not words:
        raise PWParseError("empty_clause", "")
    lowered = [w.lower() for w in words]
    verb_at = None
    for i, w in enumerate(lowered):
        if w in COPULA or w in FINITE_TO_STEM or w in ("does", "do"):
            verb_at = i
            break
    if verb_at is None:
        if default_subject is not None:
            f, rest = _predicates(ctx, default_subject, words)
            return f, rest
        raise PWParseError("no_finite_verb", " ".join(words))

    subject_words = words[:verb_at]
    if subject_words:
        subject = ctx.subject(subject_words)
    elif default_subject is not None:
        subject = default_subject
    else:
        raise PWParseError("empty_subject", " ".join(words))

    verb = lowered[verb_at]
    rest = words[verb_at + 1:]
    if verb in COPULA:
        f, remaining = _predicates(ctx, subject, rest)
        return f, remaining
    if verb in ("does", "do"):
        # Singular AND plural negation: `does not eat` and `do not eat` share
        # the stem. The plural form was found by the validation suite, which
        # caught it producing a bogus constant AND losing the negation.
        if not rest or rest[0].lower() != "not":
            raise PWParseError("unsupported_auxiliary", " ".join(words))
        if len(rest) < 2 or rest[1].lower() not in STEMS:
            raise PWParseError("unknown_verb", rest[1] if len(rest) > 1 else "")
        stem = rest[1].lower()
        obj, remaining = _object(ctx, rest[2:])
        return R.negate(R.atom(stem, subject, obj)), remaining
    obj, remaining = _object(ctx, rest)
    return R.atom(FINITE_TO_STEM[verb], subject, obj), remaining


def _clauses(ctx: _Context, text: str,
             default_subject: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    words = text.replace(",", " , ").split()
    formulas: List[Dict[str, Any]] = []
    remaining = words
    while remaining:
        f, rest = _clause(ctx, remaining, default_subject)
        formulas.append(f)
        if rest and rest[0].lower() == "and":
            rest = rest[1:]
            if not rest:
                raise PWParseError("trailing_conjunction", text)
            remaining = rest
            continue
        if rest:
            raise PWParseError("unsupported_clause", " ".join(rest))
        remaining = []
    out = formulas[0]
    for f in formulas[1:]:
        out = R.junction("and", out, f)
    return out


def parse_sentence(text: str) -> Dict[str, Any]:
    """Parse one ProofWriter sentence into the R1 representation."""
    if not isinstance(text, str) or not text.strip():
        raise PWParseError("empty_sentence", repr(text))
    sentence = text.strip().rstrip(".").strip()
    lowered = sentence.lower()

    if lowered.startswith("all "):
        m = re.match(r"^all\s+(.+?)\s+(people|things)\s+are\s+(.+)$", sentence, flags=re.I)
        if not m:
            raise PWParseError("unsupported_universal", sentence)
        restriction, _kind, consequent = m.groups()
        ctx = _Context()
        ctx.variable = "x"
        subject = R.var("x")
        antecedent, rest = _predicates(ctx, subject,
                                       restriction.replace(",", " , ").split())
        if rest:
            raise PWParseError("unsupported_restriction", " ".join(rest))
        body = _clauses(ctx, consequent, default_subject=subject)
        return R.quantify("forall", "x", R.junction("implies", antecedent, body))

    if lowered.startswith("if "):
        m = re.match(r"^if\s+(.+?)\s+then\s+(.+)$", sentence, flags=re.I)
        if not m:
            raise PWParseError("unsupported_conditional", sentence)
        antecedent_text, consequent_text = m.groups()
        ctx = _Context()
        antecedent = _clauses(ctx, antecedent_text)
        consequent = _clauses(ctx, consequent_text)
        body = R.junction("implies", antecedent, consequent)
        if ctx.variable is not None:
            return R.quantify("forall", ctx.variable, body)
        return body

    if lowered.startswith(("there ", "some ", "every ", "no ", "most ")):
        raise PWParseError("unsupported_quantifier", sentence)

    ctx = _Context()
    return _clauses(ctx, sentence)
