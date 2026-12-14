"""Immutable syntax trees for the logical formulas of "Godel, Escher, Bach".

The tree is shared by every system in this package that builds formulas out of
the connectives of the Propositional Calculus (chapter VII): negation, and,
or, implies.  Leaves are atoms.  The atom type is opaque here: each system
defines its own atom classes (the letters P, Q, R of the Propositional
Calculus, the equations of Typographical Number Theory) as subclasses of
:class:`Atom`.

Further node kinds, such as quantifiers, are added by subclassing
:class:`Formula` and implementing three methods:

* ``children()`` returns the immediate sub-formulas, left to right;
* ``with_children(children)`` returns a copy with those sub-formulas replaced;
* ``render()`` returns the node in the book's notation.

Every generic function in this module (``positions``, ``subformula_at``,
``replace_at``, ``atoms_of``) works through those three methods only, so new
node kinds work with them without any change to the classes defined here.

Printed notation follows the book: a tilde for negation, angle brackets
around every binary compound, and the signs U+2227 (and), U+2228 (or) and
U+2283 (implies, the horseshoe).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import ClassVar, Iterator, Sequence, Tuple

AND_SIGN = "∧"
OR_SIGN = "∨"
IMPLIES_SIGN = "⊃"
NOT_SIGN = "~"

Path = Tuple[int, ...]
"""A position in a tree: the child indices to follow from the root."""


class Formula:
    """Base class of every formula node.

    Subclasses are frozen dataclasses, so formulas are immutable, hashable and
    compared by structure.  ``str(formula)`` gives the book's notation.
    """

    def children(self) -> Tuple["Formula", ...]:
        """Return the immediate sub-formulas, left to right."""
        return ()

    def with_children(self, children: Sequence["Formula"]) -> "Formula":
        """Return a node of the same kind with its sub-formulas replaced."""
        if children:
            raise ValueError(f"{type(self).__name__} has no sub-formulas")
        return self

    def render(self) -> str:
        """Return the formula in the book's notation."""
        raise NotImplementedError(f"{type(self).__name__} does not define render()")

    def __str__(self) -> str:
        return self.render()


class Atom(Formula):
    """Base class of atomic formulas.

    An atom has no sub-formulas.  Concrete atom classes add their own fields
    and ``render`` method.
    """


@dataclass(frozen=True)
class Not(Formula):
    """Negation: a tilde followed by the negated formula."""

    body: Formula

    def children(self) -> Tuple[Formula, ...]:
        return (self.body,)

    def with_children(self, children: Sequence[Formula]) -> Formula:
        (body,) = children
        return Not(body)

    def render(self) -> str:
        return NOT_SIGN + self.body.render()


@dataclass(frozen=True)
class Binary(Formula):
    """A compound of two formulas, printed as ``<left SIGN right>``.

    Concrete subclasses set ``SIGN``.  Two binary formulas are equal only when
    they are of the same subclass and have equal operands.
    """

    left: Formula
    right: Formula
    SIGN: ClassVar[str] = "?"

    def children(self) -> Tuple[Formula, ...]:
        return (self.left, self.right)

    def with_children(self, children: Sequence[Formula]) -> Formula:
        left, right = children
        return type(self)(left, right)

    def render(self) -> str:
        return f"<{self.left.render()}{self.SIGN}{self.right.render()}>"


@dataclass(frozen=True)
class And(Binary):
    """Conjunction, printed with U+2227."""

    SIGN: ClassVar[str] = AND_SIGN


@dataclass(frozen=True)
class Or(Binary):
    """Disjunction, printed with U+2228."""

    SIGN: ClassVar[str] = OR_SIGN


@dataclass(frozen=True)
class Implies(Binary):
    """Implication, printed with the horseshoe U+2283."""

    SIGN: ClassVar[str] = IMPLIES_SIGN


def positions(formula: Formula, prefix: Path = ()) -> Iterator[Tuple[Path, Formula]]:
    """Yield every (path, sub-formula) pair of ``formula``, root first, in pre-order."""
    yield prefix, formula
    for index, child in enumerate(formula.children()):
        yield from positions(child, prefix + (index,))


def subformula_at(formula: Formula, path: Path) -> Formula:
    """Return the sub-formula at ``path``; raise ``IndexError`` if there is none."""
    node = formula
    for depth, index in enumerate(path):
        kids = node.children()
        if not 0 <= index < len(kids):
            raise IndexError(f"no sub-formula at path {tuple(path[:depth + 1])} of {formula}")
        node = kids[index]
    return node


def replace_at(formula: Formula, path: Path, replacement: Formula) -> Formula:
    """Return a copy of ``formula`` with the sub-formula at ``path`` replaced.

    Raise ``IndexError`` if ``path`` does not name a sub-formula.
    """
    if not path:
        return replacement
    kids = list(formula.children())
    index = path[0]
    if not 0 <= index < len(kids):
        raise IndexError(f"no sub-formula at path {tuple(path)} of {formula}")
    kids[index] = replace_at(kids[index], path[1:], replacement)
    return formula.with_children(kids)


def atoms_of(formula: Formula) -> Tuple[Atom, ...]:
    """Return the distinct atoms of ``formula`` in order of first appearance."""
    seen: dict = {}
    for _, node in positions(formula):
        if isinstance(node, Atom):
            seen.setdefault(node, None)
    return tuple(seen)
