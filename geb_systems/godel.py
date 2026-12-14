"""Godel numbering, as set out in chapter IX of "Godel, Escher, Bach".

Two numberings are provided.

The MIU-system as numbers.  Each MIU string becomes a number by reading M as
3, I as 1 and U as 0, so MI is 31 and MUIU is 3010.  Each of the four
typographical rules then becomes an arithmetical rule on these numbers,
stated with natural numbers k, m and n where n < 10^m:

* rule 1: from 10m + 1, make 10(10m + 1)               (a final I gains a U);
* rule 2: from 3·10^m + n, make 10^m(3·10^m + n) + n   (Mx becomes Mxx);
* rule 3: from k·10^(m+3) + 111·10^m + n, make k·10^(m+1) + n   (III becomes U);
* rule 4: from k·10^(m+2) + n, make k·10^m + n         (UU is deleted).

``arithmetic_successors`` applies these rules to a number, and
``rules_agree`` checks that they give exactly the numbers of the strings the
typographical rules of :mod:`geb_systems.strings` give.  The numbering loses a
leading U (its digit 0 is not written), so it is faithful only for strings
that do not begin with U; every MIU theorem begins with M.  In rule 4 the two
zeros removed must be written digits of the number, so k is at least 1.

TNT as numbers.  Each symbol of TNT has a three-digit codon (``CODONS``), and
a string's Godel number is its codons written one after another.  The table
covers austere TNT, whose only variables are a, a', a'', and so on; use
``to_austere`` to rename b to e first.  The codon 611 stands for punctuation
between the lines of a derivation; ``encode`` and ``decode`` write it as a
newline.

What the book does next.  Once rules are arithmetical, the set of numbers of
TNT theorems is a set defined by arithmetic, so TNT can talk about its own
theorems.  The book builds the proof-pair relation: two numbers form a proof
pair when the first is the Godel number of a derivation whose last line has
the second as its Godel number.  This relation can be checked by a bounded
calculation, so TNT can express it with a formula having two free variables.
The book then introduces arithmoquining: putting the Godel number of a
formula, as a numeral, in place of the formula's free variable.  Applying
that operation to a formula that itself says "the arithmoquinification of a
is not the number of any theorem" produces the sentence G, which states that
G itself is not a theorem of TNT.

The full sentence G is not printed here, nor is a formula for "a is the Godel
number of an MIU theorem".  Such formulas are well defined but enormous: the
proof-pair relation alone needs arithmetic for decimal digit manipulation and
for sequences of numbers, and the numeral for the Godel number of the
uncle formula would need more S symbols than could ever be written out,
since that number has at least three digits for every symbol of a long formula.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Dict, List, Optional

from .strings import successors

CODONS: Dict[str, str] = {
    "0": "666",
    "S": "123",
    "=": "111",
    "+": "112",
    "·": "236",
    "(": "362",
    ")": "323",
    "<": "212",
    ">": "213",
    "[": "312",
    "]": "313",
    "a": "262",
    "'": "163",
    "∧": "161",
    "∨": "616",
    "⊃": "633",
    "~": "223",
    "∃": "333",
    "∀": "626",
    ":": "636",
}
"""The book's codon for each symbol of austere TNT."""

PUNCTUATION_CODON = "611"
"""The codon separating the lines of a derivation, written as a newline in text."""

_SYMBOLS: Dict[str, str] = {codon: symbol for symbol, codon in CODONS.items()}
_ALIASES = {"*": "·", "A": "∀", "E": "∃", "&": "∧", "|": "∨"}


def encode(text: str) -> int:
    """Return the Godel number of a string of austere TNT symbols.

    The string need not be well-formed.  Spaces and tabs are ignored, a
    newline becomes the punctuation codon 611, and the ASCII aliases of
    :mod:`geb_systems.tnt` (``* A E & | ->``) are accepted.  Raise
    ``ValueError`` for an empty string or a symbol with no codon, including
    the variables b to e.
    """
    digits: List[str] = []
    i = 0
    while i < len(text):
        ch = text[i]
        if text.startswith("->", i):
            digits.append(CODONS["⊃"])
            i += 2
            continue
        i += 1
        if ch in " \t\r":
            continue
        if ch == "\n":
            digits.append(PUNCTUATION_CODON)
            continue
        symbol = _ALIASES.get(ch, ch)
        if symbol in CODONS:
            digits.append(CODONS[symbol])
        elif ch in "bcde":
            raise ValueError(f"variable {ch!r} has no codon; rename with to_austere first")
        else:
            raise ValueError(f"symbol {ch!r} has no codon")
    if not digits:
        raise ValueError("an empty string has no Godel number")
    return int("".join(digits))


def decode(number: int) -> str:
    """Return the string whose Godel number is ``number``, in Unicode notation.

    Raise ``ValueError`` when the decimal digits do not split into codons.
    """
    if number <= 0:
        raise ValueError("Godel numbers are positive")
    digits = str(number)
    if len(digits) % 3:
        raise ValueError(f"{number} does not split into three-digit codons")
    out: List[str] = []
    for start in range(0, len(digits), 3):
        codon = digits[start:start + 3]
        if codon == PUNCTUATION_CODON:
            out.append("\n")
        elif codon in _SYMBOLS:
            out.append(_SYMBOLS[codon])
        else:
            raise ValueError(f"{codon} is not a codon")
    return "".join(out)


def to_austere(text: str) -> str:
    """Rename the variables of a TNT string to a, a', a'', ... in order of first appearance.

    The renaming is one-to-one, so a well-formed formula stays well-formed and
    keeps its meaning.
    """
    names: Dict[str, str] = {}

    def rename(match: "re.Match[str]") -> str:
        old = match.group(0)
        if old not in names:
            names[old] = "a" + "'" * len(names)
        return names[old]

    return re.sub(r"[a-e]'*", rename, text)


# ---------------------------------------------------------------------------
# The MIU-system as arithmetic
# ---------------------------------------------------------------------------

_MIU_DIGITS = {"M": "3", "I": "1", "U": "0"}
_MIU_LETTERS = {digit: letter for letter, digit in _MIU_DIGITS.items()}


def miu_number(s: str) -> int:
    """Return the number of an MIU string, reading M as 3, I as 1 and U as 0.

    Raise ``ValueError`` for an empty string, a letter other than M, I, U, or a
    leading U, whose digit 0 would be lost.
    """
    if not s or any(ch not in _MIU_DIGITS for ch in s):
        raise ValueError(f"not an MIU string: {s!r}")
    if s[0] == "U":
        raise ValueError(f"{s!r} begins with U, whose digit 0 would be lost")
    return int("".join(_MIU_DIGITS[ch] for ch in s))


def miu_string(number: int) -> str:
    """Return the MIU string of a number whose decimal digits are all 3, 1 or 0."""
    digits = str(number)
    if number < 0 or any(d not in _MIU_LETTERS for d in digits):
        raise ValueError(f"{number} has a digit other than 3, 1 and 0")
    return "".join(_MIU_LETTERS[d] for d in digits)


@dataclass(frozen=True)
class ArithmeticStep:
    """One application of an arithmetical MIU rule.

    ``number`` is the result and ``rule`` is 1 to 4.  ``m``, ``n`` and ``k``
    are the values of the book's parameters for this application; a rule
    that does not use a parameter leaves it None.
    """

    number: int
    rule: int
    m: int
    n: Optional[int] = None
    k: Optional[int] = None


def arithmetic_successors(number: int) -> List[ArithmeticStep]:
    """Return every result of one arithmetical MIU rule applied to ``number``.

    Results are ordered by rule, then from the leftmost digit position to the
    rightmost, which is the order of :func:`geb_systems.strings.successors`.
    """
    if number <= 0:
        raise ValueError("MIU numbers are positive")
    width = len(str(number))
    out: List[ArithmeticStep] = []
    if number % 10 == 1:
        m = number // 10
        out.append(ArithmeticStep(10 * number, 1, m))
    m = width - 1
    if number // 10 ** m == 3:
        n = number % 10 ** m
        out.append(ArithmeticStep(10 ** m * number + n, 2, m, n))
    for m in range(width - 3, -1, -1):
        if (number // 10 ** m) % 1000 == 111:
            k, n = number // 10 ** (m + 3), number % 10 ** m
            out.append(ArithmeticStep(k * 10 ** (m + 1) + n, 3, m, n, k))
    for m in range(width - 3, -1, -1):
        if (number // 10 ** m) % 100 == 0:
            k, n = number // 10 ** (m + 2), number % 10 ** m
            out.append(ArithmeticStep(k * 10 ** m + n, 4, m, n, k))
    return out


def rules_agree(s: str) -> bool:
    """Return True when the arithmetical and typographical rules agree on ``s``.

    They agree when, rule by rule and in order, the numbers produced from
    ``miu_number(s)`` are the numbers of the strings produced from ``s``.
    ``s`` must begin with M, as every MIU theorem does.
    """
    if not s.startswith("M"):
        raise ValueError("the comparison is made on strings that begin with M")
    typographical = [(step.rule, miu_number(step.string)) for step in successors(s)]
    arithmetical = [(step.rule, step.number) for step in arithmetic_successors(miu_number(s))]
    return typographical == arithmetical
