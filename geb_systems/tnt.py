"""Typographical Number Theory (TNT) of "Godel, Escher, Bach", chapters VIII and IX.

This module provides:

* ``GRAMMAR``, the Lark grammar of TNT strings, with ``parse``,
  ``is_well_formed``, ``parse_term``, ``is_term`` and ``is_numeral``;
* the book's formation rules, including the two restrictions on variables:
  a quantifier ``∀u:`` or ``∃u:`` may only be placed in front of a formula in
  which ``u`` is free, and the two halves of a compound may not use one
  variable free in one half and quantified in the other;
* ``free_variables``, ``is_open`` and ``is_closed``;
* the five axioms (``AXIOMS``) and the rules of inference as functions, each
  named as the book names it;
* ``check_derivation``, which checks a derivation line by line and reports the
  rule and the earlier lines each line rests on;
* ``evaluate``, the truth value of a sentence under the standard reading of
  the symbols, as far as it can be computed;
* ``numeral`` and a few translations of ordinary statements into TNT.

Notation.  Numerals are ``0``, ``S0``, ``SS0`` and so on.  Variables are the
letters a to e, each followed by any number of primes (``'``).  Terms are
built with ``S``, ``(s+t)`` and ``(s·t)``, where the dot is U+00B7.  Atoms are
``s=t``.  Formulas are built with the tilde, the connectives in angle brackets
(``∧``, ``∨``, ``⊃``) and the quantifiers ``∀u:`` and ``∃u:``.  On input,
``*`` is accepted for the dot, ``A`` and ``E`` for the quantifiers (``Aa:``,
``Ea:``) and ``&``, ``|`` and ``->`` for the connectives.  Spaces and tabs are
ignored.  Printing always gives the Unicode form.

The propositional part reuses :mod:`geb_systems.propcalc` over the shared
syntax tree of :mod:`geb_systems.formula`.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import ClassVar, Dict, FrozenSet, List, Optional, Sequence, Set, Tuple, Union

from lark import Lark, Transformer
from lark.exceptions import LarkError

from . import propcalc
from .formula import And, Atom, Binary, Formula, Implies, Not, Or, Path
from .propcalc import (
    CheckedDerivation,
    DerivationError,
    NotWellFormed,
    RuleError,
    Step,
    _Frame,
    _latest,
    _one_rewrite,
    _split_line,
    _try_rule,
)

FORALL_SIGN = "∀"
EXISTS_SIGN = "∃"
TIMES_SIGN = "·"

GRAMMAR = r"""
formula_start: formula
term_start: term

?formula: term "=" term                       -> atom
        | "~" formula                         -> negation
        | "<" formula AND_OP formula ">"      -> conjunction
        | "<" formula OR_OP formula ">"       -> disjunction
        | "<" formula IMPLIES_OP formula ">"  -> implication
        | FORALL VARIABLE ":" formula         -> forall
        | EXISTS VARIABLE ":" formula         -> exists

?term: "0"                                    -> zero
     | VARIABLE                               -> variable
     | "S" term                               -> successor
     | "(" term "+" term ")"                  -> plus
     | "(" term TIMES term ")"                -> times

VARIABLE: /[a-e]'*/
FORALL: "∀" | "A"
EXISTS: "∃" | "E"
AND_OP: "∧" | "&"
OR_OP: "∨" | "|"
IMPLIES_OP: "⊃" | "->"
TIMES: "·" | "*"

%ignore /[ \t]+/
"""

FormulaLike = Union[Formula, str]


# ---------------------------------------------------------------------------
# Terms
# ---------------------------------------------------------------------------


class Term:
    """Base class of TNT terms.

    Subclasses are frozen dataclasses: terms are immutable, hashable and
    compared by structure.  ``str(term)`` gives the book's notation.
    """

    def children(self) -> Tuple["Term", ...]:
        """Return the immediate sub-terms, left to right."""
        return ()

    def with_children(self, children: Sequence["Term"]) -> "Term":
        """Return a term of the same kind with its sub-terms replaced."""
        return self

    def render(self) -> str:
        """Return the term in the book's notation."""
        raise NotImplementedError

    def __str__(self) -> str:
        return self.render()


@dataclass(frozen=True)
class Zero(Term):
    """The numeral 0."""

    def render(self) -> str:
        return "0"


@dataclass(frozen=True)
class Var(Term):
    """A variable: one of the letters a to e followed by any number of primes."""

    name: str

    def __post_init__(self) -> None:
        if not re.fullmatch(r"[a-e]'*", self.name):
            raise ValueError(f"not a TNT variable: {self.name!r}")

    def render(self) -> str:
        return self.name


@dataclass(frozen=True)
class Succ(Term):
    """The successor of a term, written with a leading S."""

    arg: Term

    def children(self) -> Tuple[Term, ...]:
        return (self.arg,)

    def with_children(self, children: Sequence[Term]) -> Term:
        (arg,) = children
        return Succ(arg)

    def render(self) -> str:
        count, inner = _strip_successors(self)
        return "S" * count + inner.render()


@dataclass(frozen=True)
class Plus(Term):
    """A sum, written ``(s+t)``."""

    left: Term
    right: Term

    def children(self) -> Tuple[Term, ...]:
        return (self.left, self.right)

    def with_children(self, children: Sequence[Term]) -> Term:
        left, right = children
        return Plus(left, right)

    def render(self) -> str:
        return f"({self.left.render()}+{self.right.render()})"


@dataclass(frozen=True)
class Times(Term):
    """A product, written ``(s·t)`` with the middle dot U+00B7."""

    left: Term
    right: Term

    def children(self) -> Tuple[Term, ...]:
        return (self.left, self.right)

    def with_children(self, children: Sequence[Term]) -> Term:
        left, right = children
        return Times(left, right)

    def render(self) -> str:
        return f"({self.left.render()}{TIMES_SIGN}{self.right.render()})"


def _strip_successors(term: Term) -> Tuple[int, Term]:
    count = 0
    while isinstance(term, Succ):
        count += 1
        term = term.arg
    return count, term


def numeral(n: int) -> Term:
    """Return the numeral for ``n``: ``n`` copies of S followed by 0."""
    if n < 0:
        raise ValueError("numerals stand for natural numbers, which are not negative")
    term: Term = Zero()
    for _ in range(n):
        term = Succ(term)
    return term


def term_variables(term: Term) -> FrozenSet[str]:
    """Return the names of the variables that occur in ``term``."""
    if isinstance(term, Var):
        return frozenset((term.name,))
    found: Set[str] = set()
    for child in term.children():
        found |= term_variables(child)
    return frozenset(found)


# ---------------------------------------------------------------------------
# Formulas: atoms and quantifiers
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Equation(Atom):
    """An atom of TNT: two terms joined by ``=``."""

    left: Term
    right: Term

    def render(self) -> str:
        return f"{self.left.render()}={self.right.render()}"


@dataclass(frozen=True)
class Quantifier(Formula):
    """A quantifier sign, a variable, a colon and the formula it governs."""

    variable: str
    body: Formula
    SIGN: ClassVar[str] = "?"

    def children(self) -> Tuple[Formula, ...]:
        return (self.body,)

    def with_children(self, children: Sequence[Formula]) -> Formula:
        (body,) = children
        return type(self)(self.variable, body)

    def render(self) -> str:
        return f"{self.SIGN}{self.variable}:{self.body.render()}"


@dataclass(frozen=True)
class ForAll(Quantifier):
    """Universal quantification, printed with U+2200."""

    SIGN: ClassVar[str] = FORALL_SIGN


@dataclass(frozen=True)
class Exists(Quantifier):
    """Existential quantification, printed with U+2203."""

    SIGN: ClassVar[str] = EXISTS_SIGN


# ---------------------------------------------------------------------------
# Parsing and the formation rules
# ---------------------------------------------------------------------------


class _Build(Transformer):
    """Turns a Lark parse tree into a TNT term or formula tree."""

    def formula_start(self, children):
        return children[0]

    def term_start(self, children):
        return children[0]

    def zero(self, children):
        return Zero()

    def variable(self, children):
        return Var(str(children[0]))

    def successor(self, children):
        return Succ(children[0])

    def plus(self, children):
        return Plus(children[0], children[1])

    def times(self, children):
        return Times(children[0], children[2])

    def atom(self, children):
        return Equation(children[0], children[1])

    def negation(self, children):
        return Not(children[0])

    def conjunction(self, children):
        return And(children[0], children[2])

    def disjunction(self, children):
        return Or(children[0], children[2])

    def implication(self, children):
        return Implies(children[0], children[2])

    def forall(self, children):
        return ForAll(str(children[1]), children[2])

    def exists(self, children):
        return Exists(str(children[1]), children[2])


_PARSER = Lark(GRAMMAR, parser="lalr", transformer=_Build(),
               start=["formula_start", "term_start"])


def _status(formula: Formula) -> Tuple[FrozenSet[str], FrozenSet[str]]:
    """Return (free, quantified) variable names; raise ``NotWellFormed`` on a violation."""
    if isinstance(formula, Equation):
        return term_variables(formula.left) | term_variables(formula.right), frozenset()
    if isinstance(formula, Not):
        return _status(formula.body)
    if isinstance(formula, Binary):
        free_l, bound_l = _status(formula.left)
        free_r, bound_r = _status(formula.right)
        clash = (free_l & bound_r) | (free_r & bound_l)
        if clash:
            names = ", ".join(sorted(clash))
            raise NotWellFormed(f"not well-formed: in {formula} the variable(s) {names} are "
                                "free in one half and quantified in the other")
        return free_l | free_r, bound_l | bound_r
    if isinstance(formula, Quantifier):
        free_b, bound_b = _status(formula.body)
        u = formula.variable
        if u not in free_b:
            why = "is already quantified" if u in bound_b else "does not occur"
            raise NotWellFormed(f"not well-formed: in {formula} the variable {u} {why} "
                                "in the formula the quantifier governs; it must be free there")
        return free_b - {u}, bound_b | {u}
    raise TypeError(f"not a TNT formula node: {type(formula).__name__}")


def check_formation(formula: Formula) -> Formula:
    """Return ``formula`` if it obeys TNT's formation rules; raise ``NotWellFormed`` otherwise."""
    _status(formula)
    return formula


def parse(text: str) -> Formula:
    """Return the formula tree of a well-formed TNT string; raise ``NotWellFormed`` otherwise.

    The string must match ``GRAMMAR`` and obey both restrictions on variables
    stated in the module docstring.
    """
    try:
        tree = _PARSER.parse(text, start="formula_start")
    except LarkError as error:
        raise NotWellFormed(f"not well-formed: {text!r} ({type(error).__name__})") from error
    return check_formation(tree)


def is_well_formed(text: str) -> bool:
    """Return True exactly when ``text`` is a well-formed formula of TNT."""
    try:
        parse(text)
    except NotWellFormed:
        return False
    return True


def parse_term(text: str) -> Term:
    """Return the term tree of ``text``; raise ``NotWellFormed`` if it is not a term."""
    try:
        return _PARSER.parse(text, start="term_start")
    except LarkError as error:
        raise NotWellFormed(f"not a term: {text!r} ({type(error).__name__})") from error


def is_term(text: str) -> bool:
    """Return True exactly when ``text`` is a TNT term."""
    try:
        parse_term(text)
    except NotWellFormed:
        return False
    return True


def is_numeral(text: str) -> bool:
    """Return True exactly when ``text`` is a numeral: S repeated any number of times, then 0."""
    try:
        term = parse_term(text)
    except NotWellFormed:
        return False
    return isinstance(_strip_successors(term)[1], Zero)


def _as_formula(value: FormulaLike) -> Formula:
    return parse(value) if isinstance(value, str) else check_formation(value)


def _as_term(value: Union[Term, str]) -> Term:
    return parse_term(value) if isinstance(value, str) else value


def free_variables(formula: FormulaLike) -> FrozenSet[str]:
    """Return the names of the variables free in a well-formed formula."""
    return _status(_as_formula(formula))[0]


def quantified_variables(formula: FormulaLike) -> FrozenSet[str]:
    """Return the names of the variables quantified somewhere in a well-formed formula."""
    return _status(_as_formula(formula))[1]


def variables_of(formula: Formula) -> FrozenSet[str]:
    """Return every variable name that occurs in ``formula``, free or quantified."""
    free, bound = _status(formula)
    return free | bound


def is_open(formula: FormulaLike) -> bool:
    """Return True when the formula has at least one free variable."""
    return bool(free_variables(formula))


def is_closed(formula: FormulaLike) -> bool:
    """Return True when the formula has no free variable, that is, when it is a sentence."""
    return not free_variables(formula)


# ---------------------------------------------------------------------------
# Substitution and matching
# ---------------------------------------------------------------------------


def _subst_term(term: Term, name: str, replacement: Term) -> Term:
    if isinstance(term, Var):
        return replacement if term.name == name else term
    kids = term.children()
    if not kids:
        return term
    return term.with_children([_subst_term(k, name, replacement) for k in kids])


def substitute(formula: Formula, name: str, replacement: Term) -> Formula:
    """Return ``formula`` with every free occurrence of variable ``name`` replaced.

    This is the book's X{t/u} notation.  It does not check for capture; the
    rules that use it check their own restrictions.
    """
    if isinstance(formula, Equation):
        return Equation(_subst_term(formula.left, name, replacement),
                        _subst_term(formula.right, name, replacement))
    if isinstance(formula, Quantifier) and formula.variable == name:
        return formula
    return formula.with_children([substitute(k, name, replacement)
                                  for k in formula.children()])


def _match_term(pattern: Term, name: str, target: Term, binding: Dict[str, Term]) -> bool:
    if isinstance(pattern, Var) and pattern.name == name:
        if name in binding:
            return binding[name] == target
        binding[name] = target
        return True
    if type(pattern) is not type(target):
        return False
    if isinstance(pattern, Var):
        return pattern == target
    return all(_match_term(p, name, t, binding)
               for p, t in zip(pattern.children(), target.children()))


def _match(pattern: Formula, name: str, target: Formula, binding: Dict[str, Term]) -> bool:
    if type(pattern) is not type(target):
        return False
    if isinstance(pattern, Equation):
        assert isinstance(target, Equation)
        return (_match_term(pattern.left, name, target.left, binding)
                and _match_term(pattern.right, name, target.right, binding))
    if isinstance(pattern, Quantifier):
        assert isinstance(target, Quantifier)
        if pattern.variable != target.variable:
            return False
    return all(_match(p, name, t, binding)
               for p, t in zip(pattern.children(), target.children()))


def _instance_term(pattern: Formula, name: str, target: Formula) -> Optional[Term]:
    """Return the term t with pattern{t/name} == target, or None when there is none."""
    binding: Dict[str, Term] = {}
    if not _match(pattern, name, target, binding):
        return None
    return binding.get(name)


def _replace_occurrences(formula: Formula, old: Term, new: Term,
                         chosen: Optional[Set[int]], counter: List[int]) -> Formula:
    def in_term(term: Term) -> Term:
        if term == old:
            index = counter[0]
            counter[0] += 1
            return new if chosen is None or index in chosen else term
        kids = term.children()
        return term.with_children([in_term(k) for k in kids]) if kids else term

    if isinstance(formula, Equation):
        left = in_term(formula.left)
        return Equation(left, in_term(formula.right))
    return formula.with_children([_replace_occurrences(k, old, new, chosen, counter)
                                  for k in formula.children()])


# ---------------------------------------------------------------------------
# Axioms
# ---------------------------------------------------------------------------

AXIOM_STRINGS: Tuple[str, ...] = (
    "∀a:~Sa=0",
    "∀a:(a+0)=a",
    "∀a:∀b:(a+Sb)=S(a+b)",
    "∀a:(a·0)=0",
    "∀a:∀b:(a·Sb)=((a·b)+a)",
)
"""The five axioms of TNT, in the book's order (Axiom 1 first)."""

AXIOMS: Tuple[Formula, ...] = tuple(parse(text) for text in AXIOM_STRINGS)


def axiom_number(formula: FormulaLike) -> Optional[int]:
    """Return 1 to 5 when the formula is that axiom, otherwise None."""
    f = _as_formula(formula)
    for number, axiom in enumerate(AXIOMS, start=1):
        if f == axiom:
            return number
    return None


# ---------------------------------------------------------------------------
# Rules of inference
# ---------------------------------------------------------------------------


def _checked(result: Formula, rule: str) -> Formula:
    try:
        return check_formation(result)
    except NotWellFormed as error:
        raise RuleError(f"{rule}: the result is not well-formed ({error})") from None


def joining(x: FormulaLike, y: FormulaLike) -> Formula:
    """Joining rule: from x and y, return <x∧y>, provided that it is well-formed."""
    return _checked(propcalc.joining(_as_formula(x), _as_formula(y)), "joining")


def separation(conjunction: FormulaLike) -> Tuple[Formula, Formula]:
    """Separation rule: from <x∧y>, return x and y."""
    return propcalc.separation(_as_formula(conjunction))


def double_tilde(formula: FormulaLike, path: Path = (), insert: bool = False) -> Formula:
    """Double-tilde rule at the sub-formula at ``path`` (see :func:`propcalc.double_tilde`)."""
    return propcalc.double_tilde(_as_formula(formula), path, insert)


def fantasy_rule(premise: FormulaLike, outcome: FormulaLike) -> Formula:
    """Fantasy rule: return <premise⊃outcome>, provided that it is well-formed."""
    return _checked(propcalc.fantasy_rule(_as_formula(premise), _as_formula(outcome)),
                    "fantasy rule")


def carry_over(theorem: FormulaLike) -> Formula:
    """Carry-over rule: return the formula unchanged; scoping is checked by derivations."""
    return propcalc.carry_over(_as_formula(theorem))


def detachment(x: FormulaLike, implication: FormulaLike) -> Formula:
    """Rule of detachment: from x and <x⊃y>, return y."""
    return propcalc.detachment(_as_formula(x), _as_formula(implication))


def contrapositive(formula: FormulaLike, path: Path = (), reverse: bool = False) -> Formula:
    """Contrapositive rule at ``path`` (see :func:`propcalc.contrapositive`)."""
    return propcalc.contrapositive(_as_formula(formula), path, reverse)


def de_morgan(formula: FormulaLike, path: Path = (), reverse: bool = False) -> Formula:
    """De Morgan's rule at ``path`` (see :func:`propcalc.de_morgan`)."""
    return propcalc.de_morgan(_as_formula(formula), path, reverse)


def switcheroo(formula: FormulaLike, path: Path = (), reverse: bool = False) -> Formula:
    """Switcheroo rule at ``path`` (see :func:`propcalc.switcheroo`)."""
    return propcalc.switcheroo(_as_formula(formula), path, reverse)


def _spec_violation(body: Formula, term: Term) -> FrozenSet[str]:
    return term_variables(term) & _status(body)[1]


def specification(theorem: FormulaLike, term: Union[Term, str]) -> Formula:
    """Rule of specification: from ∀u:x, return x with every u replaced by ``term``.

    Restriction: no variable of ``term`` may be quantified anywhere in x.
    Raise ``RuleError`` when the theorem is not universal or the restriction fails.
    """
    f, t = _as_formula(theorem), _as_term(term)
    if not isinstance(f, ForAll):
        raise RuleError(f"specification: {f} does not begin with a universal quantifier")
    bad = _spec_violation(f.body, t)
    if bad:
        raise RuleError(f"specification: the term {t} contains {', '.join(sorted(bad))}, "
                        f"which is quantified in {f.body}")
    return _checked(substitute(f.body, f.variable, t), "specification")


def generalization(theorem: FormulaLike, variable: str,
                   fantasy_premises: Sequence[FormulaLike] = ()) -> Formula:
    """Rule of generalization: from x, in which ``variable`` is free, return ∀variable:x.

    ``fantasy_premises`` are the premises of the fantasies the theorem lies in.
    Restriction: the variable may not be free in any of them.
    """
    f = _as_formula(theorem)
    if variable not in free_variables(f):
        raise RuleError(f"generalization: {variable} is not free in {f}")
    for premise in fantasy_premises:
        p = _as_formula(premise)
        if variable in free_variables(p):
            raise RuleError(f"generalization: {variable} is free in the fantasy premise {p}")
    return ForAll(variable, f)


def _interchange_forward(f: Formula) -> Optional[Formula]:
    if isinstance(f, ForAll) and isinstance(f.body, Not):
        return Not(Exists(f.variable, f.body.body))
    return None


def _interchange_backward(f: Formula) -> Optional[Formula]:
    if isinstance(f, Not) and isinstance(f.body, Exists):
        return ForAll(f.body.variable, Not(f.body.body))
    return None


def interchange(formula: FormulaLike, path: Path = (), reverse: bool = False) -> Formula:
    """Rule of interchange: ∀u:~ becomes ~∃u: at ``path``; ``reverse`` goes the other way."""
    f = _as_formula(formula)
    if reverse:
        return propcalc._apply_at(f, path, _interchange_backward, "interchange", "~∃u:x")
    return propcalc._apply_at(f, path, _interchange_forward, "interchange", "∀u:~x")


def existence(theorem: FormulaLike, term: Union[Term, str], variable: str,
              occurrences: Optional[Sequence[int]] = None) -> Formula:
    """Rule of existence: replace appearances of ``term`` by ``variable`` and prefix ∃variable:.

    ``occurrences`` lists the zero-based indices, in left-to-right order, of
    the appearances to replace; None replaces all.  The variable must not
    occur in the theorem, and no variable of ``term`` may be quantified in it.
    """
    f, t = _as_formula(theorem), _as_term(term)
    var = Var(variable)
    if variable in variables_of(f):
        raise RuleError(f"existence: {variable} already occurs in {f}")
    bad = term_variables(t) & _status(f)[1]
    if bad:
        raise RuleError(f"existence: the term {t} contains {', '.join(sorted(bad))}, "
                        f"which is quantified in {f}")
    chosen = None if occurrences is None else set(occurrences)
    counter = [0]
    body = _replace_occurrences(f, t, var, chosen, counter)
    if counter[0] == 0:
        raise RuleError(f"existence: the term {t} does not appear in {f}")
    if chosen is not None and (not chosen or max(chosen) >= counter[0] or min(chosen) < 0):
        raise RuleError(f"existence: {t} appears {counter[0]} time(s) in {f}; "
                        f"occurrences {sorted(chosen)} are not all among them")
    return _checked(Exists(variable, body), "existence")


def _equation(f: Formula, rule: str) -> Equation:
    if not isinstance(f, Equation):
        raise RuleError(f"{rule}: {f} is not an atom of the form s=t")
    return f


def symmetry(theorem: FormulaLike) -> Formula:
    """Rule of equality, symmetry: from r=s, return s=r."""
    e = _equation(_as_formula(theorem), "symmetry")
    return Equation(e.right, e.left)


def transitivity(first: FormulaLike, second: FormulaLike) -> Formula:
    """Rule of equality, transitivity: from r=s and s=t, return r=t."""
    a = _equation(_as_formula(first), "transitivity")
    b = _equation(_as_formula(second), "transitivity")
    if a.right != b.left:
        raise RuleError(f"transitivity: {a} and {b} do not share a middle term")
    return Equation(a.left, b.right)


def add_s(theorem: FormulaLike) -> Formula:
    """Rule of successorship, add S: from r=t, return Sr=St."""
    e = _equation(_as_formula(theorem), "add S")
    return Equation(Succ(e.left), Succ(e.right))


def drop_s(theorem: FormulaLike) -> Formula:
    """Rule of successorship, drop S: from Sr=St, return r=t."""
    e = _equation(_as_formula(theorem), "drop S")
    if not (isinstance(e.left, Succ) and isinstance(e.right, Succ)):
        raise RuleError(f"drop S: {e} is not of the form Sr=St")
    return Equation(e.left.arg, e.right.arg)


def induction_premises(conclusion: FormulaLike) -> Tuple[Formula, Formula]:
    """Return the two theorems from which induction yields ``conclusion`` ∀u:X{u}.

    They are ∀u:<X{u}⊃X{Su/u}> and X{0/u}.
    """
    f = _as_formula(conclusion)
    if not isinstance(f, ForAll):
        raise RuleError(f"induction: {f} does not begin with a universal quantifier")
    u, x = f.variable, f.body
    step = ForAll(u, Implies(x, substitute(x, u, Succ(Var(u)))))
    return step, substitute(x, u, Zero())


def induction(step: FormulaLike, base: FormulaLike) -> Formula:
    """Rule of induction: from ∀u:<X{u}⊃X{Su/u}> and X{0/u}, return ∀u:X{u}."""
    s, b = _as_formula(step), _as_formula(base)
    if not (isinstance(s, ForAll) and isinstance(s.body, Implies)):
        raise RuleError(f"induction: {s} is not of the form ∀u:<X{{u}}⊃X{{Su/u}}>")
    u, x = s.variable, s.body.left
    if u not in free_variables(x):
        raise RuleError(f"induction: {u} is not free in {x}")
    if s.body.right != substitute(x, u, Succ(Var(u))):
        raise RuleError(f"induction: the right side of {s.body} is not {x} with S{u} for {u}")
    if b != substitute(x, u, Zero()):
        raise RuleError(f"induction: {b} is not {x} with 0 for {u}")
    return ForAll(u, x)


# ---------------------------------------------------------------------------
# Derivations
# ---------------------------------------------------------------------------

PROPOSITIONAL_RULES = (
    "joining", "separation", "double-tilde", "fantasy rule", "carry-over", "detachment",
    "contrapositive", "De Morgan", "switcheroo",
)

RULE_NAMES = ("axiom", "premise") + PROPOSITIONAL_RULES + (
    "specification", "generalization", "interchange", "existence", "symmetry",
    "transitivity", "add S", "drop S", "induction",
)
"""Canonical names of the rules, as reported in :class:`propcalc.Step`."""

_RULE_KEYWORDS = (
    ("axiom", "axiom"),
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
    ("specif", "specification"),
    ("generali", "generalization"),
    ("interchange", "interchange"),
    ("existence", "existence"),
    ("symmetr", "symmetry"),
    ("transitiv", "transitivity"),
    ("add s", "add S"),
    ("drop s", "drop S"),
    ("induction", "induction"),
)

_SEARCH_ORDER = (
    "axiom", "fantasy rule", "joining", "separation", "detachment", "symmetry",
    "transitivity", "add S", "drop S", "specification", "generalization", "interchange",
    "existence", "induction", "double-tilde", "contrapositive", "De Morgan", "switcheroo",
    "carry-over",
)


def _rule_from_text(justification: str) -> Optional[str]:
    lowered = justification.lower()
    for keyword, rule in _RULE_KEYWORDS:
        if keyword in lowered:
            return rule
    return None


Outcome = Union[Tuple[int, ...], str, None]
"""A rule check's result: the lines used, a reason the rule is blocked, or None."""


def _try_tnt_rule(rule: str, target: Formula, stack: List[_Frame],
                  justification: str) -> Outcome:
    frame = stack[-1]
    parent = stack[-2] if len(stack) > 1 else None
    here = frame.lines

    if rule == "axiom":
        number = axiom_number(target)
        wanted = re.search(r"axiom\s*(\d+)", justification.lower())
        if number is None:
            return f"{target} is not an axiom" if wanted else None
        if wanted and int(wanted.group(1)) != number:
            return f"{target} is axiom {number}, not axiom {wanted.group(1)}"
        return ()

    if rule in PROPOSITIONAL_RULES:
        return _try_rule(rule, target, frame, parent)

    if rule == "specification":
        reason: Optional[str] = None
        for line, number in reversed(here):
            if not isinstance(line, ForAll):
                continue
            term = _instance_term(line.body, line.variable, target)
            if term is None:
                continue
            bad = _spec_violation(line.body, term)
            if bad:
                reason = reason or (f"specification of line {number} would put {term} for "
                                    f"{line.variable}, but {', '.join(sorted(bad))} is "
                                    f"quantified in {line.body}")
                continue
            return (number,)
        return reason

    if rule == "generalization":
        if not isinstance(target, ForAll):
            return None
        found = _latest(here, target.body)
        if found is None:
            return None
        for level in stack[1:]:
            if level.premise is not None:
                premise, premise_line = level.premise
                if target.variable in free_variables(premise):
                    return (f"generalization on {target.variable} is not allowed: it is free "
                            f"in the premise of the fantasy on line {premise_line}")
        return (found,)

    if rule == "interchange":
        for line, number in reversed(here):
            if _one_rewrite(line, target, (_interchange_forward, _interchange_backward)):
                return (number,)
        return None

    if rule == "existence":
        if not isinstance(target, Exists):
            return None
        for line, number in reversed(here):
            if target.variable in variables_of(line):
                continue
            term = _instance_term(target.body, target.variable, line)
            if term is not None and not term_variables(term) & _status(line)[1]:
                return (number,)
        return None

    if not isinstance(target, Equation) and rule != "induction":
        return None

    if rule == "symmetry":
        found = _latest(here, Equation(target.right, target.left))
        return None if found is None else (found,)

    if rule == "transitivity":
        for line, number in reversed(here):
            if isinstance(line, Equation) and line.left == target.left:
                second = _latest(here, Equation(line.right, target.right))
                if second is not None:
                    return (number, second)
        return None

    if rule == "add S":
        if isinstance(target.left, Succ) and isinstance(target.right, Succ):
            found = _latest(here, Equation(target.left.arg, target.right.arg))
            return None if found is None else (found,)
        return None

    if rule == "drop S":
        found = _latest(here, Equation(Succ(target.left), Succ(target.right)))
        return None if found is None else (found,)

    if rule == "induction":
        if not isinstance(target, ForAll):
            return None
        step, base = induction_premises(target)
        step_line, base_line = _latest(here, step), _latest(here, base)
        if step_line is None or base_line is None:
            return None
        return (step_line, base_line)

    raise ValueError(f"unknown rule {rule!r}")


def check_derivation(text: str) -> CheckedDerivation:
    """Check a TNT derivation and return every line's rule and the lines it uses.

    The line format is that of :func:`propcalc.check_derivation`: one formula,
    ``[`` or ``]`` per line; leading indentation and a label such as ``(12)``
    are ignored; a justification may follow a tab or two spaces.  Only the
    rule name in a justification is read (for an axiom, also its number); the
    checker finds the earlier lines itself.  A line without a justification is
    accepted if any rule justifies it.

    Axioms may be stated at any level.  Rules draw on lines of the current
    level only; carry-over brings in a line of the level directly above.
    Generalization is refused on a variable free in the premise of any
    enclosing fantasy, and specification is refused when the new term has a
    variable quantified in the formula.  A closing ``]`` is refused when
    <premise⊃last line> is not well-formed.

    Raise ``DerivationError`` naming the first invalid line and the reason.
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
            try:
                implication = fantasy_rule(premise, outcome)
            except RuleError as error:
                raise fail(str(error)) from None
            stack.pop()
            parent.lines.append((implication, number))
            parent.closed.append((implication, premise_line, outcome_line))
            steps.append(Step(number, "pop", implication, "fantasy rule",
                              (premise_line, outcome_line), depth - 1))
            continue

        try:
            formula = parse(body)
        except NotWellFormed as error:
            raise fail(str(error)) from None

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
            raise fail("only the first line after '[' is a premise")
        if named == "carry-over" and parent is None:
            raise fail("carry-over is only possible inside a fantasy")

        reason: Optional[str] = None
        for rule in (named,) if named else _SEARCH_ORDER:
            outcome_ = _try_tnt_rule(rule, formula, stack, justification)
            if isinstance(outcome_, tuple):
                frame.lines.append((formula, number))
                steps.append(Step(number, "formula", formula, rule, outcome_, depth))
                break
            if isinstance(outcome_, str) and reason is None:
                reason = outcome_
        else:
            if reason is not None:
                raise fail(reason)
            if named:
                raise fail(f"{formula} does not follow by {named} from the lines "
                           "available at this level")
            raise fail(f"no rule yields {formula} from the lines available at this level")

    if not steps:
        raise DerivationError(0, "", "the derivation is empty")
    if len(stack) > 1:
        open_line = stack[-1].open_line
        raise DerivationError(open_line, "[", f"the fantasy opened on line {open_line} "
                                              "is never closed")
    return CheckedDerivation(tuple(steps))


# ---------------------------------------------------------------------------
# The standard interpretation
# ---------------------------------------------------------------------------


def value(term: Union[Term, str], env: Optional[Dict[str, int]] = None) -> int:
    """Return the natural number a term stands for, with variables valued by ``env``.

    Raise ``KeyError`` for a variable that ``env`` does not value.
    """
    t = _as_term(term)
    env = env or {}
    count, inner = _strip_successors(t)
    if isinstance(inner, Zero):
        return count
    if isinstance(inner, Var):
        return count + env[inner.name]
    if isinstance(inner, Plus):
        return count + value(inner.left, env) + value(inner.right, env)
    if isinstance(inner, Times):
        return count + value(inner.left, env) * value(inner.right, env)
    raise TypeError(f"not a TNT term: {type(inner).__name__}")


def _evaluate(f: Formula, env: Dict[str, int], bound: Optional[int]) -> Optional[bool]:
    if isinstance(f, Equation):
        return value(f.left, env) == value(f.right, env)
    if isinstance(f, Not):
        inner = _evaluate(f.body, env, bound)
        return None if inner is None else not inner
    if isinstance(f, (And, Or, Implies)):
        left = _evaluate(f.left, env, bound)
        if isinstance(f, Implies):
            left = None if left is None else not left
        decisive = isinstance(f, (Or, Implies))  # the value that settles the whole
        if left is decisive:
            return decisive
        right = _evaluate(f.right, env, bound)
        if right is decisive:
            return decisive
        if left is None or right is None:
            return None
        return not decisive
    if isinstance(f, Quantifier):
        if bound is None:
            return None
        settles = isinstance(f, Exists)  # a witness settles ∃, a counterexample settles ∀
        for k in range(bound + 1):
            if _evaluate(f.body, {**env, f.variable: k}, bound) is settles:
                return settles
        return None
    raise TypeError(f"not a TNT formula node: {type(f).__name__}")


def evaluate(formula: FormulaLike, max_bound: Optional[int] = None) -> Optional[bool]:
    """Return the truth value of a sentence of TNT under the standard interpretation.

    0 is zero, S is successor, + and · are addition and multiplication, and
    quantifiers range over the natural numbers.  The result is True, False, or
    None for "not decided".  Exactly the following is decided:

    * every quantifier-free sentence, always;
    * ∃u:x is True when some value of u from 0 to ``max_bound`` makes x True;
    * ∀u:x is False when some value of u from 0 to ``max_bound`` makes x False;
    * a tilde flips True and False and keeps None; a compound is decided when
      its decided parts settle it by its truth table (False settles ∧, True
      settles ∨, and <x⊃y> is settled by x False or y True).

    Everything else is None.  In particular a search never makes ∃u:x False
    or ∀u:x True, because values beyond the bound are not examined; and with
    ``max_bound`` None no quantifier is searched at all.  A True or False
    result is therefore always the formula's true value.

    Raise ``ValueError`` when the formula has a free variable or the bound is negative.
    """
    f = _as_formula(formula)
    free = free_variables(f)
    if free:
        raise ValueError(f"{f} is open (free: {', '.join(sorted(free))}); "
                         "only sentences have a truth value")
    if max_bound is not None and max_bound < 0:
        raise ValueError("max_bound must be a natural number")
    return _evaluate(f, {}, max_bound)


# ---------------------------------------------------------------------------
# Translations
# ---------------------------------------------------------------------------

TRANSLATIONS: Dict[str, str] = {
    "one plus one is two": "(S0+S0)=SS0",
    "zero is not the successor of any number": "∀a:~Sa=0",
    "addition is commutative": "∀a:∀b:(a+b)=(b+a)",
    "every number has a larger one": "∀a:∃b:∃c:b=(a+Sc)",
    "b is even": "∃e:b=(SS0·e)",
    "b is prime": "<∃c:b=SSc∧~∃d:∃e:b=(SSd·SSe)>",
    "there is no largest prime":
        "∀a:∃b:<∃a':b=(a+a')∧<∃c:b=SSc∧~∃d:∃e:b=(SSd·SSe)>>",
}
"""Ordinary statements and their TNT translations.

"b is even" and "b is prime" have b free; the others are sentences.  The
prime formula says that b is at least 2 and is not a product of two numbers
that are each at least 2.
"""


def translation(name: str) -> Formula:
    """Return the formula for one of the statements named in ``TRANSLATIONS``."""
    return parse(TRANSLATIONS[name])


def instantiate(formula: FormulaLike, variable: str, n: int) -> Formula:
    """Return the formula with the numeral for ``n`` in place of the free ``variable``."""
    f = _as_formula(formula)
    if variable not in free_variables(f):
        raise ValueError(f"{variable} is not free in {f}")
    return substitute(f, variable, numeral(n))
