"""The string systems of chapters I to III of Godel, Escher, Bach.

Three systems are formalised, each with a Lark grammar for its well-formed
strings (exposed as a module-level string) and plain functions that decide
membership, apply the rules and check derivations.

* The MIU-system (chapter I): strings over the letters M, I and U, one axiom
  and four rules.
* The pq-system (chapter II): strings of hyphens split by one ``p`` and one
  ``q``; theorems are the true additions.
* The tq-system (chapter III): the same shape with ``t``; theorems are the
  true multiplications.  The C-system adds the rule that turns a product of
  two numbers that are each greater than one into a theorem ``C`` followed by
  the product, so the C-type theorems are exactly the composite numbers.

Primes cannot be captured the same way by adding a rule of the form "if Cx is
not a theorem then Px is a theorem".  A rule may only inspect theorems already
produced; the absence of a theorem is not a string that exists, so testing it
is reasoning outside the system.  Capturing primes needs a further device: a
system whose own theorems state non-divisibility, so that primality becomes a
property of a positive statement.

Every hyphen-string in the pq, tq and C systems is non-empty, so every number
is at least one.  Positions reported for MIU rule applications are zero-based
indices into the source string.
"""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from typing import Optional

from lark import Lark
from lark.exceptions import LarkError

MIU_GRAMMAR = r"""
start: LETTER+
LETTER: "M" | "I" | "U"
"""

PQ_GRAMMAR = r"""
start: HYPHENS "p" HYPHENS "q" HYPHENS
HYPHENS: "-"+
"""

TQ_GRAMMAR = r"""
start: HYPHENS "t" HYPHENS "q" HYPHENS
HYPHENS: "-"+
"""

C_GRAMMAR = r"""
start: "C" HYPHENS
HYPHENS: "-"+
"""

_miu_parser = Lark(MIU_GRAMMAR, start="start", parser="lalr")
_pq_parser = Lark(PQ_GRAMMAR, start="start", parser="lalr")
_tq_parser = Lark(TQ_GRAMMAR, start="start", parser="lalr")
_c_parser = Lark(C_GRAMMAR, start="start", parser="lalr")

MIU_AXIOM = "MI"
AXIOM = 0  # rule number reported for a line that is the axiom


def _accepts(parser: Lark, s: str) -> bool:
    """Return True when the grammar parses all of ``s``."""
    try:
        parser.parse(s)
    except LarkError:
        return False
    return True


def _counts(parser: Lark, s: str) -> Optional[tuple[int, ...]]:
    """Return the length of each hyphen group in ``s``, or None if ill-formed."""
    try:
        tree = parser.parse(s)
    except LarkError:
        return None
    return tuple(len(tok) for tok in tree.children)


# ---------------------------------------------------------------------------
# MIU-system
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Step:
    """A string together with the rule application that produced it.

    ``rule`` is 1 to 4, or 0 for the axiom.  ``position`` is the zero-based
    index in the source string where the rule acted.
    """

    string: str
    rule: int
    position: int


@dataclass(frozen=True)
class LineCheck:
    """The verdict on one line of a derivation.

    A justified line has ``error`` None, the ``rule`` (0 for the axiom), the
    index ``source`` of the earlier line it follows from (None for the axiom)
    and the ``position`` where the rule acted.  An unjustified line has an
    ``error`` and no rule.
    """

    line: str
    rule: Optional[int]
    source: Optional[int]
    position: Optional[int]
    error: Optional[str] = None

    @property
    def ok(self) -> bool:
        return self.error is None


def is_well_formed(s: str) -> bool:
    """Return True when ``s`` is a non-empty string over the letters M, I, U."""
    return _accepts(_miu_parser, s)


def successors(s: str) -> list[Step]:
    """Return every string one application of one MIU rule to ``s`` produces.

    Results are ordered by rule number, then by position.  Raises
    ``ValueError`` when ``s`` is not well-formed.
    """
    if not is_well_formed(s):
        raise ValueError(f"not a well-formed MIU string: {s!r}")
    out: list[Step] = []
    if s.endswith("I"):  # rule 1: a final I gains a U after it
        out.append(Step(s + "U", 1, len(s) - 1))
    if s.startswith("M"):  # rule 2: M followed by x becomes M x x
        out.append(Step(s + s[1:], 2, 0))
    for i in range(len(s) - 2):  # rule 3: III becomes U
        if s[i:i + 3] == "III":
            out.append(Step(s[:i] + "U" + s[i + 3:], 3, i))
    for i in range(len(s) - 1):  # rule 4: UU is deleted
        if s[i:i + 2] == "UU":
            out.append(Step(s[:i] + s[i + 2:], 4, i))
    return out


def check_derivation(lines: list[str]) -> list[LineCheck]:
    """Return one verdict per line of a purported MIU derivation.

    A line is justified when it is the axiom MI or when one rule applied to
    an earlier line produces it.  The axiom is preferred, then the most
    recent earlier line.  A derivation is valid when every verdict is ok.
    """
    results: list[LineCheck] = []
    for i, line in enumerate(lines):
        if not is_well_formed(line):
            results.append(LineCheck(line, None, None, None, "not well-formed"))
            continue
        if line == MIU_AXIOM:
            results.append(LineCheck(line, AXIOM, None, None))
            continue
        found: Optional[LineCheck] = None
        for j in range(i - 1, -1, -1):
            if not is_well_formed(lines[j]):
                continue
            for step in successors(lines[j]):
                if step.string == line:
                    found = LineCheck(line, step.rule, j, step.position)
                    break
            if found:
                break
        results.append(
            found or LineCheck(line, None, None, None, "no rule produces it from an earlier line")
        )
    return results


def derive(target: str, max_steps: int = 10, max_length: int = 16) -> Optional[list[Step]]:
    """Search breadth-first for a derivation of ``target`` from the axiom.

    The first step is the axiom (rule 0).  Strings longer than ``max_length``
    are never visited and at most ``max_steps`` rule applications are made.
    Returns a shortest derivation within those limits, or None when none is
    found, which includes every ill-formed target.
    """
    if not is_well_formed(target):
        return None
    start = Step(MIU_AXIOM, AXIOM, 0)
    parent: dict[str, Optional[Step]] = {MIU_AXIOM: None}
    steps: dict[str, Step] = {MIU_AXIOM: start}
    depth = {MIU_AXIOM: 0}
    queue: deque[str] = deque([MIU_AXIOM])
    while queue:
        cur = queue.popleft()
        if cur == target:
            path: list[Step] = []
            node: Optional[str] = cur
            while node is not None:
                path.append(steps[node])
                prev = parent[node]
                node = None if prev is None else prev.string
            return path[::-1]
        if depth[cur] >= max_steps:
            continue
        for step in successors(cur):
            if len(step.string) > max_length or step.string in parent:
                continue
            parent[step.string] = Step(cur, step.rule, step.position)
            steps[step.string] = step
            depth[step.string] = depth[cur] + 1
            queue.append(step.string)
    return None


def i_count_invariant(s: str) -> int:
    """Return the number of I letters in ``s`` modulo 3.

    The axiom has one I.  Rules 1 and 4 leave the count unchanged, rule 2
    doubles it and rule 3 lowers it by three, so a count of 0 modulo 3 is
    never reached from 1.
    """
    return s.count("I") % 3


def explain_unreachable(s: str) -> Optional[str]:
    """Return why ``s`` cannot be a theorem, or None if no invariant excludes it.

    Two invariants are checked: every theorem starts with M, and the count of
    I letters in every theorem is not a multiple of three.
    """
    if not is_well_formed(s):
        return f"{s!r} is not a well-formed MIU string"
    if not s.startswith("M"):
        return "every theorem begins with M, because no rule changes the first letter"
    if i_count_invariant(s) == 0:
        return (
            f"{s!r} has {s.count('I')} I letters, a multiple of 3. "
            "The axiom MI has 1. Rules 1 and 4 keep the count, rule 2 doubles it "
            "and rule 3 lowers it by 3, so the count modulo 3 is only ever 1 or 2."
        )
    return None


# ---------------------------------------------------------------------------
# pq-system
# ---------------------------------------------------------------------------


def pq_is_well_formed(s: str) -> bool:
    """Return True when ``s`` is hyphens, ``p``, hyphens, ``q``, hyphens."""
    return _accepts(_pq_parser, s)


def pq_is_axiom(s: str) -> bool:
    """Return True when ``s`` is ``x p - q x-`` for a hyphen-string x."""
    n = _counts(_pq_parser, s)
    return n is not None and n[1] == 1 and n[2] == n[0] + 1


def pq_rule(s: str) -> Optional[str]:
    """Apply the rule to a well-formed string: ``x p y q z`` gives ``x p y- q z-``.

    Returns None when ``s`` is ill-formed.
    """
    n = _counts(_pq_parser, s)
    if n is None:
        return None
    return "-" * n[0] + "p" + "-" * (n[1] + 1) + "q" + "-" * (n[2] + 1)


def pq_is_theorem(s: str) -> bool:
    """Return True when ``s`` is well-formed and its counts satisfy X + Y = Z."""
    n = _counts(_pq_parser, s)
    return n is not None and n[0] + n[1] == n[2]


def pq_derivation(s: str) -> Optional[list[str]]:
    """Return the strings from the axiom to the theorem ``s``, or None.

    The axiom is followed by Y - 1 applications of the rule.
    """
    if not pq_is_theorem(s):
        return None
    n = _counts(_pq_parser, s)
    assert n is not None
    x, y = n[0], n[1]
    line = "-" * x + "p-q" + "-" * (x + 1)
    out = [line]
    for _ in range(y - 1):
        line = pq_rule(line)  # type: ignore[assignment]
        out.append(line)
    return out


def pq_interpretation(s: str) -> str:
    """Return the addition statement ``s`` stands for, e.g. ``2 plus 3 equals 5``.

    The statement is returned whether or not it is true.  Raises
    ``ValueError`` when ``s`` is ill-formed.
    """
    n = _counts(_pq_parser, s)
    if n is None:
        raise ValueError(f"not a well-formed pq string: {s!r}")
    return f"{n[0]} plus {n[1]} equals {n[2]}"


# ---------------------------------------------------------------------------
# tq-system and the C-system built on it
# ---------------------------------------------------------------------------


def tq_is_well_formed(s: str) -> bool:
    """Return True when ``s`` is hyphens, ``t``, hyphens, ``q``, hyphens."""
    return _accepts(_tq_parser, s)


def tq_is_axiom(s: str) -> bool:
    """Return True when ``s`` is ``x t - q x`` for a hyphen-string x."""
    n = _counts(_tq_parser, s)
    return n is not None and n[1] == 1 and n[2] == n[0]


def tq_rule(s: str) -> Optional[str]:
    """Apply the rule: ``x t y q z`` gives ``x t y- q zx``.

    Returns None when ``s`` is ill-formed.
    """
    n = _counts(_tq_parser, s)
    if n is None:
        return None
    return "-" * n[0] + "t" + "-" * (n[1] + 1) + "q" + "-" * (n[2] + n[0])


def tq_is_theorem(s: str) -> bool:
    """Return True when ``s`` is well-formed and its counts satisfy X * Y = Z."""
    n = _counts(_tq_parser, s)
    return n is not None and n[0] * n[1] == n[2]


def tq_derivation(s: str) -> Optional[list[str]]:
    """Return the strings from the axiom to the theorem ``s``, or None.

    The axiom is followed by Y - 1 applications of the rule.
    """
    if not tq_is_theorem(s):
        return None
    n = _counts(_tq_parser, s)
    assert n is not None
    x, y = n[0], n[1]
    line = "-" * x + "t-q" + "-" * x
    out = [line]
    for _ in range(y - 1):
        line = tq_rule(line)  # type: ignore[assignment]
        out.append(line)
    return out


def tq_interpretation(s: str) -> str:
    """Return the multiplication statement ``s`` stands for, e.g. ``2 times 3 equals 6``.

    The statement is returned whether or not it is true.  Raises
    ``ValueError`` when ``s`` is ill-formed.
    """
    n = _counts(_tq_parser, s)
    if n is None:
        raise ValueError(f"not a well-formed tq string: {s!r}")
    return f"{n[0]} times {n[1]} equals {n[2]}"


def c_is_well_formed(s: str) -> bool:
    """Return True when ``s`` is ``C`` followed by a non-empty hyphen-string."""
    return _accepts(_c_parser, s)


def c_rule(s: str) -> Optional[str]:
    """Apply the C rule to a tq theorem ``x- t y- q z``, giving ``Cz``.

    Both factors must have at least two hyphens, which is what ``x-`` and
    ``y-`` mean for non-empty x and y.  Returns None when ``s`` is not a tq
    theorem of that shape.
    """
    n = _counts(_tq_parser, s)
    if n is None or n[0] * n[1] != n[2] or n[0] < 2 or n[1] < 2:
        return None
    return "C" + "-" * n[2]


def c_is_theorem(s: str) -> bool:
    """Return True when ``s`` is ``C`` followed by a composite number of hyphens."""
    n = _counts(_c_parser, s)
    if n is None:
        return False
    z = n[0]
    return any(z % d == 0 for d in range(2, int(z ** 0.5) + 1))


def c_derivation(s: str) -> Optional[list[str]]:
    """Return the derivation of the C-type theorem ``s``, or None.

    The derivation is a tq derivation of ``d t (Z/d) q Z`` for the smallest
    divisor d of Z that is greater than one, followed by ``s``.
    """
    if not c_is_theorem(s):
        return None
    z = len(s) - 1
    d = next(k for k in range(2, z) if z % k == 0)
    product = "-" * d + "t" + "-" * (z // d) + "q" + "-" * z
    lines = tq_derivation(product)
    assert lines is not None
    return lines + [s]
