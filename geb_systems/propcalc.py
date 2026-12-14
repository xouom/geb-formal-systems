"""The Propositional Calculus of "Godel, Escher, Bach", chapter VII.

This module provides:

* ``GRAMMAR``, the Lark grammar of well-formed strings, with ``parse`` and
  ``is_well_formed``;
* the rules of inference as functions over formula trees, each named as the
  book names it;
* ``check_derivation``, which checks a derivation written as in the book,
  including fantasies, and reports for every line the rule and the earlier
  lines it uses;
* ``is_tautology`` and ``conclusion_is_tautology``, a truth-table check that
  every checked theorem is true under every assignment of truth values.

Atoms are the letters P, Q and R followed by any number of primes (``'``).
On input, ``&``, ``|`` and ``->`` are accepted for and, or and implies; output
always uses the Unicode signs of :mod:`geb_systems.formula`.  Spaces and tabs
inside a formula are ignored.

The system has no axioms.  Every theorem comes out of a fantasy.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from itertools import product
from typing import Callable, Dict, List, Optional, Sequence, Tuple

from lark import Lark, Transformer
from lark.exceptions import LarkError

from .formula import (
    And,
    Atom,
    Formula,
    Implies,
    Not,
    Or,
    Path,
    atoms_of,
    replace_at,
    subformula_at,
)

GRAMMAR = r"""
start: formula

?formula: ATOM                                -> atom
        | "~" formula                         -> negation
        | "<" formula AND_OP formula ">"      -> conjunction
        | "<" formula OR_OP formula ">"       -> disjunction
        | "<" formula IMPLIES_OP formula ">"  -> implication

ATOM: /[PQR]'*/
AND_OP: "∧" | "&"
OR_OP: "∨" | "|"
IMPLIES_OP: "⊃" | "->"

%ignore /[ \t]+/
"""


@dataclass(frozen=True)
class PropAtom(Atom):
    """An atom of the Propositional Calculus: P, Q or R followed by primes."""

    name: str

    def __post_init__(self) -> None:
        if not re.fullmatch(r"[PQR]'*", self.name):
            raise ValueError(f"not an atom of the Propositional Calculus: {self.name!r}")

    def render(self) -> str:
        return self.name


class _Build(Transformer):
    """Turns a Lark parse tree into a formula tree."""

    def start(self, children):
        return children[0]

    def atom(self, children):
        return PropAtom(str(children[0]))

    def negation(self, children):
        return Not(children[0])

    def conjunction(self, children):
        return And(children[0], children[2])

    def disjunction(self, children):
        return Or(children[0], children[2])

    def implication(self, children):
        return Implies(children[0], children[2])


_PARSER = Lark(GRAMMAR, parser="lalr", transformer=_Build())


class NotWellFormed(ValueError):
    """Raised when a string is not a well-formed string of the system."""


def parse(text: str) -> Formula:
    """Return the formula tree of a well-formed string; raise ``NotWellFormed`` otherwise."""
    try:
        return _PARSER.parse(text)
    except LarkError as error:
        raise NotWellFormed(f"not well-formed: {text!r} ({type(error).__name__})") from error


def is_well_formed(text: str) -> bool:
    """Return True exactly when ``text`` is a well-formed string."""
    try:
        parse(text)
    except NotWellFormed:
        return False
    return True


# ---------------------------------------------------------------------------
# Rules of inference
# ---------------------------------------------------------------------------


class RuleError(ValueError):
    """Raised when a rule of inference does not apply to the formulas given."""


Rewrite = Callable[[Formula], Optional[Formula]]


def _double_tilde_delete(f: Formula) -> Optional[Formula]:
    if isinstance(f, Not) and isinstance(f.body, Not):
        return f.body.body
    return None


def _double_tilde_insert(f: Formula) -> Optional[Formula]:
    return Not(Not(f))


def _contrapositive_forward(f: Formula) -> Optional[Formula]:
    if isinstance(f, Implies):
        return Implies(Not(f.right), Not(f.left))
    return None


def _contrapositive_backward(f: Formula) -> Optional[Formula]:
    if isinstance(f, Implies) and isinstance(f.left, Not) and isinstance(f.right, Not):
        return Implies(f.right.body, f.left.body)
    return None


def _de_morgan_forward(f: Formula) -> Optional[Formula]:
    if isinstance(f, And) and isinstance(f.left, Not) and isinstance(f.right, Not):
        return Not(Or(f.left.body, f.right.body))
    return None


def _de_morgan_backward(f: Formula) -> Optional[Formula]:
    if isinstance(f, Not) and isinstance(f.body, Or):
        return And(Not(f.body.left), Not(f.body.right))
    return None


def _switcheroo_forward(f: Formula) -> Optional[Formula]:
    if isinstance(f, Or):
        return Implies(Not(f.left), f.right)
    return None


def _switcheroo_backward(f: Formula) -> Optional[Formula]:
    if isinstance(f, Implies) and isinstance(f.left, Not):
        return Or(f.left.body, f.right)
    return None


def _apply_at(formula: Formula, path: Path, rewrite: Rewrite, rule: str, shape: str) -> Formula:
    target = subformula_at(formula, path)
    result = rewrite(target)
    if result is None:
        raise RuleError(f"{rule}: {target} at path {tuple(path)} is not of the form {shape}")
    return replace_at(formula, path, result)


def joining(x: Formula, y: Formula) -> Formula:
    """Joining rule: from theorems x and y, return <x∧y>."""
    return And(x, y)


def separation(conjunction: Formula) -> Tuple[Formula, Formula]:
    """Separation rule: from a theorem <x∧y>, return both x and y."""
    if not isinstance(conjunction, And):
        raise RuleError(f"separation: {conjunction} is not of the form <x∧y>")
    return conjunction.left, conjunction.right


def double_tilde(formula: Formula, path: Path = (), insert: bool = False) -> Formula:
    """Double-tilde rule: delete ``~~`` from, or insert it at, the sub-formula at ``path``.

    Deleting requires the sub-formula to begin with two tildes.  Inserting
    always gives a well-formed result, because it is done on a tree.
    """
    if insert:
        return _apply_at(formula, path, _double_tilde_insert, "double-tilde", "x")
    return _apply_at(formula, path, _double_tilde_delete, "double-tilde", "~~x")


def fantasy_rule(premise: Formula, outcome: Formula) -> Formula:
    """Fantasy rule: a fantasy with this premise and last line yields <premise⊃outcome>.

    The scoping of fantasies is enforced by :func:`check_derivation`.
    """
    return Implies(premise, outcome)


def carry_over(theorem: Formula) -> Formula:
    """Carry-over rule: a line of the enclosing level may be restated inside a fantasy.

    The formula is unchanged.  :func:`check_derivation` enforces that the line
    comes from the level directly above the fantasy.
    """
    return theorem


def detachment(x: Formula, implication: Formula) -> Formula:
    """Rule of detachment: from theorems x and <x⊃y>, return y."""
    if not isinstance(implication, Implies):
        raise RuleError(f"detachment: {implication} is not of the form <x⊃y>")
    if implication.left != x:
        raise RuleError(f"detachment: {implication} does not begin with {x}")
    return implication.right


def contrapositive(formula: Formula, path: Path = (), reverse: bool = False) -> Formula:
    """Contrapositive rule: <x⊃y> becomes <~y⊃~x> at ``path``; ``reverse`` undoes that."""
    if reverse:
        return _apply_at(formula, path, _contrapositive_backward, "contrapositive",
                         "<~y⊃~x>")
    return _apply_at(formula, path, _contrapositive_forward, "contrapositive", "<x⊃y>")


def de_morgan(formula: Formula, path: Path = (), reverse: bool = False) -> Formula:
    """De Morgan's rule: <~x∧~y> becomes ~<x∨y> at ``path``; ``reverse`` undoes that."""
    if reverse:
        return _apply_at(formula, path, _de_morgan_backward, "De Morgan", "~<x∨y>")
    return _apply_at(formula, path, _de_morgan_forward, "De Morgan", "<~x∧~y>")


def switcheroo(formula: Formula, path: Path = (), reverse: bool = False) -> Formula:
    """Switcheroo rule: <x∨y> becomes <~x⊃y> at ``path``; ``reverse`` undoes that."""
    if reverse:
        return _apply_at(formula, path, _switcheroo_backward, "switcheroo", "<~x⊃y>")
    return _apply_at(formula, path, _switcheroo_forward, "switcheroo", "<x∨y>")


_INTERCHANGES: Dict[str, Tuple[Rewrite, ...]] = {
    "double-tilde": (_double_tilde_delete, _double_tilde_insert),
    "contrapositive": (_contrapositive_forward, _contrapositive_backward),
    "De Morgan": (_de_morgan_forward, _de_morgan_backward),
    "switcheroo": (_switcheroo_forward, _switcheroo_backward),
}


def rewrites_in_one_step(before: Formula, after: Formula, rule: str) -> bool:
    """Return True when one use of an interchange rule turns ``before`` into ``after``.

    ``rule`` is one of "double-tilde", "contrapositive", "De Morgan" and
    "switcheroo".  The use may be in either direction and at any sub-formula.
    """
    return _one_rewrite(before, after, _INTERCHANGES[rule])


def _one_rewrite(a: Formula, b: Formula, rewrites: Sequence[Rewrite]) -> bool:
    for rewrite in rewrites:
        if rewrite(a) == b:
            return True
    if type(a) is not type(b):
        return False
    kids_a, kids_b = a.children(), b.children()
    if not kids_a or len(kids_a) != len(kids_b) or a.with_children(kids_b) != b:
        return False
    differing = [i for i, (x, y) in enumerate(zip(kids_a, kids_b)) if x != y]
    if len(differing) != 1:
        return False
    i = differing[0]
    return _one_rewrite(kids_a[i], kids_b[i], rewrites)


# ---------------------------------------------------------------------------
# Derivations
# ---------------------------------------------------------------------------

RULE_NAMES = (
    "premise",
    "joining",
    "separation",
    "double-tilde",
    "fantasy rule",
    "carry-over",
    "detachment",
    "contrapositive",
    "De Morgan",
    "switcheroo",
)
"""Canonical names of the rules, as reported in :class:`Step`."""

# Keyword searched for in a justification, in this order, and the rule it names.
_RULE_KEYWORDS = (
    ("premise", "premise"),
    ("carry", "carry-over"),
    ("fantasy", "fantasy rule"),
    ("join", "joining"),
    ("separat", "separation"),
    ("tilde", "double-tilde"),
    ("detach", "detachment"),
    ("modus ponens", "detachment"),
    ("contrapositive", "contrapositive"),
    ("morgan", "De Morgan"),
    ("switcheroo", "switcheroo"),
)


class DerivationError(ValueError):
    """Raised when a derivation is not valid.  ``line`` is the 1-based text line."""

    def __init__(self, line: int, text: str, reason: str) -> None:
        super().__init__(f"line {line}: {reason}  [{text}]")
        self.line = line
        self.text = text
        self.reason = reason


@dataclass(frozen=True)
class Step:
    """One checked line of a derivation.

    ``kind`` is "push", "pop" or "formula".  ``formula`` is the line's formula;
    for a pop it is the implication the closed fantasy yields.  ``rule`` is a
    name from ``RULE_NAMES`` (or "push" for an opening bracket) and ``uses``
    holds the text line numbers of the earlier lines the rule draws on.
    ``depth`` is the number of fantasies enclosing the line; a bracket counts
    as part of the level outside the fantasy it opens or closes.
    """

    line: int
    kind: str
    formula: Optional[Formula]
    rule: str
    uses: Tuple[int, ...]
    depth: int


@dataclass(frozen=True)
class CheckedDerivation:
    """The result of a successful :func:`check_derivation`."""

    steps: Tuple[Step, ...]

    @property
    def theorems(self) -> Tuple[Formula, ...]:
        """The formulas established outside every fantasy, in order."""
        return tuple(s.formula for s in self.steps if s.depth == 0 and s.formula is not None)

    @property
    def conclusion(self) -> Optional[Formula]:
        """The last theorem, or None when no line lies outside every fantasy."""
        found = self.theorems
        return found[-1] if found else None


@dataclass
class _Frame:
    """One level of reality: the top level or one fantasy."""

    open_line: int
    premise: Optional[Tuple[Formula, int]] = None
    lines: List[Tuple[Formula, int]] = None  # type: ignore[assignment]
    closed: List[Tuple[Formula, int, int]] = None  # type: ignore[assignment]

    def __post_init__(self) -> None:
        self.lines = []
        self.closed = []


_LABEL = re.compile(r"^\(\d+\)\s*")
_SPLIT = re.compile(r"^(.*?)(?:\t|  )\s*(.*)$")


def _split_line(raw: str) -> Tuple[str, str]:
    stripped = _LABEL.sub("", raw.strip())
    match = _SPLIT.match(stripped)
    if match:
        return match.group(1).strip(), match.group(2).strip()
    return stripped, ""


def _rule_from_text(justification: str) -> Optional[str]:
    lowered = justification.lower()
    for keyword, rule in _RULE_KEYWORDS:
        if keyword in lowered:
            return rule
    return None


def _latest(lines: List[Tuple[Formula, int]], wanted: Formula) -> Optional[int]:
    for formula, number in reversed(lines):
        if formula == wanted:
            return number
    return None


def _try_rule(rule: str, target: Formula, frame: _Frame,
              parent: Optional[_Frame]) -> Optional[Tuple[int, ...]]:
    """Return the lines that justify ``target`` by ``rule``, or None."""
    here = frame.lines
    if rule == "fantasy rule":
        for implication, premise_line, outcome_line in reversed(frame.closed):
            if implication == target:
                return (premise_line, outcome_line)
        return None
    if rule == "carry-over":
        if parent is None:
            return None
        found = _latest(parent.lines, target)
        return None if found is None else (found,)
    if rule == "joining":
        if not isinstance(target, And):
            return None
        left, right = _latest(here, target.left), _latest(here, target.right)
        return None if left is None or right is None else (left, right)
    if rule == "separation":
        for formula, number in reversed(here):
            if isinstance(formula, And) and target in (formula.left, formula.right):
                return (number,)
        return None
    if rule == "detachment":
        for formula, number in reversed(here):
            if isinstance(formula, Implies) and formula.right == target:
                first = _latest(here, formula.left)
                if first is not None:
                    return (first, number)
        return None
    rewrites = _INTERCHANGES[rule]
    for formula, number in reversed(here):
        if _one_rewrite(formula, target, rewrites):
            return (number,)
    return None


_SEARCH_ORDER = (
    "fantasy rule",
    "joining",
    "separation",
    "detachment",
    "double-tilde",
    "contrapositive",
    "De Morgan",
    "switcheroo",
    "carry-over",
)


def check_derivation(text: str) -> CheckedDerivation:
    """Check a derivation and return every line's rule and the lines it uses.

    Each non-blank line of ``text`` holds a formula, ``[`` (push into a
    fantasy) or ``]`` (pop out of it).  Leading indentation and a leading label
    such as ``(12)`` are ignored.  A justification may follow a tab or two
    spaces; only the rule name in it is read, and the checker chooses the
    earlier lines itself.  A line without a justification is accepted if any
    rule justifies it.

    Scoping follows the book: the line after ``[`` is the fantasy's premise;
    rules draw only on lines of the current level; carry-over brings in a line
    of the level directly above; ``]`` makes <premise⊃last line> available
    at the enclosing level, and a later line there may restate it by the
    fantasy rule.  No line of a closed fantasy is usable afterwards, and no
    line outside a fantasy can be a premise, since the system has no axioms.

    Raise ``DerivationError`` naming the first invalid line.
    """
    stack: List[_Frame] = [_Frame(open_line=0)]
    steps: List[Step] = []
    awaiting_premise = False

    for number, raw in enumerate(text.splitlines(), start=1):
        body, justification = _split_line(raw)
        if not body:
            continue
        frame = stack[-1]
        parent = stack[-2] if len(stack) > 1 else None
        depth = len(stack) - 1

        def fail(reason: str) -> DerivationError:
            return DerivationError(number, raw.strip(), reason)

        if body == "[":
            if awaiting_premise:
                raise fail("a fantasy must begin with a premise, not with '['")
            stack.append(_Frame(open_line=number))
            awaiting_premise = True
            steps.append(Step(number, "push", None, "push", (), depth))
            continue

        if body == "]":
            if parent is None:
                raise fail("']' with no open fantasy")
            if awaiting_premise or frame.premise is None:
                raise fail("a fantasy must have a premise before it is closed")
            premise, premise_line = frame.premise
            outcome, outcome_line = frame.lines[-1]
            implication = fantasy_rule(premise, outcome)
            stack.pop()
            parent.lines.append((implication, number))
            parent.closed.append((implication, premise_line, outcome_line))
            steps.append(Step(number, "pop", implication, "fantasy rule",
                              (premise_line, outcome_line), depth - 1))
            continue

        try:
            formula = parse(body)
        except NotWellFormed:
            raise fail(f"{body!r} is not a well-formed string") from None

        if awaiting_premise:
            awaiting_premise = False
            frame.premise = (formula, number)
            frame.lines.append((formula, number))
            steps.append(Step(number, "formula", formula, "premise", (), depth))
            continue

        named = _rule_from_text(justification) if justification else None
        if justification and named is None:
            raise fail(f"unknown rule in justification {justification!r}")
        if named == "premise":
            if parent is None:
                raise fail("the system has no axioms: only the first line inside a "
                           "fantasy is a premise")
            raise fail("only the first line after '[' is a premise")
        if named == "carry-over" and parent is None:
            raise fail("carry-over is only possible inside a fantasy")

        candidates = (named,) if named else _SEARCH_ORDER
        for rule in candidates:
            uses = _try_rule(rule, formula, frame, parent)
            if uses is not None:
                frame.lines.append((formula, number))
                steps.append(Step(number, "formula", formula, rule, uses, depth))
                break
        else:
            if named:
                raise fail(f"{formula} does not follow by {named} from the lines "
                           f"available at this level")
            raise fail(f"no rule yields {formula} from the lines available at this level")

    if not steps:
        raise DerivationError(0, "", "the derivation is empty")
    if len(stack) > 1:
        open_line = stack[-1].open_line
        raise DerivationError(open_line, "[", f"the fantasy opened on line {open_line} "
                                              "is never closed")
    return CheckedDerivation(tuple(steps))


# ---------------------------------------------------------------------------
# Truth tables
# ---------------------------------------------------------------------------


def evaluate(formula: Formula, valuation: Dict[Atom, bool]) -> bool:
    """Return the truth value of ``formula`` when each atom has the value in ``valuation``.

    Raise ``TypeError`` for a node that is not an atom or a connective.
    """
    if isinstance(formula, Atom):
        return valuation[formula]
    if isinstance(formula, Not):
        return not evaluate(formula.body, valuation)
    if isinstance(formula, And):
        return evaluate(formula.left, valuation) and evaluate(formula.right, valuation)
    if isinstance(formula, Or):
        return evaluate(formula.left, valuation) or evaluate(formula.right, valuation)
    if isinstance(formula, Implies):
        return (not evaluate(formula.left, valuation)) or evaluate(formula.right, valuation)
    raise TypeError(f"no truth table for {type(formula).__name__}")


def is_tautology(formula: Formula) -> bool:
    """Return True exactly when ``formula`` is true in every row of its truth table."""
    atoms = atoms_of(formula)
    for values in product((False, True), repeat=len(atoms)):
        if not evaluate(formula, dict(zip(atoms, values))):
            return False
    return True


def conclusion_is_tautology(derivation: CheckedDerivation) -> bool:
    """Return True when the conclusion of a checked derivation is a tautology.

    Raise ``ValueError`` when the derivation has no line outside every fantasy.
    """
    if derivation.conclusion is None:
        raise ValueError("the derivation has no conclusion outside a fantasy")
    return is_tautology(derivation.conclusion)
