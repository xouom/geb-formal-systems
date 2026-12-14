"""Formal examples from "Godel, Escher, Bach", grouped by system and chapter.

Every example is plain data: a frozen dataclass that holds the chapter, a short
label, the formal text and the status the example is expected to have.  The
strings and numbers come from the book's chapters.  The labels and
descriptions, the derivations, the BlooP procedure bodies and the TNT formulas
for statements that the chapter poses as exercises are written for this
package, and the package itself checks each of them.

One function per system returns that system's examples:

* ``miu_examples`` (chapter I), ``pq_examples`` (chapter II) and
  ``tq_examples`` (chapter III, including the C-type theorems);
* ``propcalc_examples`` (chapter VII);
* ``tnt_examples`` (chapter VIII);
* ``godel_examples`` (chapter IX, with two numbers from chapter XIII);
* ``bloop_examples`` (chapter XIII).

``check`` runs one example through the package and ``check_all`` runs every
example, returning ``(label, ok, detail)`` for each.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Dict, List, Optional, Tuple, Union

from . import bloop, godel, propcalc, strings, tnt

# Expected statuses of a string.
THEOREM = "theorem"
NON_THEOREM = "non-theorem"
AXIOM = "axiom"
WELL_FORMED = "well-formed"
ILL_FORMED = "ill-formed"

# Kinds of TNT example.
NUMERAL = "numeral"
TERM = "term"
FORMULA = "formula"

# Systems named in the ``system`` field.
MIU, PQ, TQ, C_TYPE, PROPCALC, TNT = "MIU", "pq", "tq", "C", "PC", "TNT"

Value = Union[int, bool]


@dataclass(frozen=True)
class StringExample:
    """A string of one of the string systems or of the Propositional Calculus.

    ``status`` is one of THEOREM, NON_THEOREM, AXIOM, WELL_FORMED and
    ILL_FORMED.  WELL_FORMED claims only that the string belongs to the
    system's alphabet and grammar, not that it is or is not a theorem.
    """

    system: str
    chapter: str
    label: str
    text: str
    status: str


@dataclass(frozen=True)
class RuleExample:
    """One application of a rule of production: ``after`` follows from ``before``.

    ``rule`` is the MIU rule number (1 to 4); the other systems have one rule
    each and leave it 0.
    """

    system: str
    chapter: str
    label: str
    before: str
    after: str
    rule: int = 0


@dataclass(frozen=True)
class DerivationExample:
    """A derivation, one line per string or formula, ending in ``conclusion``.

    For the Propositional Calculus and TNT, each line may carry a rule name
    after two spaces, and ``[`` and ``]`` open and close a fantasy.  When
    ``refused_at`` is a line number, the checker is expected to refuse the
    derivation at that line, and ``conclusion`` is empty.
    """

    system: str
    chapter: str
    label: str
    text: str
    conclusion: str
    refused_at: int = 0


@dataclass(frozen=True)
class TNTExample:
    """A string of Typographical Number Theory.

    ``kind`` is NUMERAL, TERM, FORMULA or ILL_FORMED.  For a formula,
    ``free`` lists its free variables and ``description`` says in words what
    it states.  For a sentence, ``truth`` is its truth value under the
    standard reading; ``decided`` says whether ``tnt.evaluate`` with
    ``bound`` reaches that value (a value it cannot reach is reported as None).
    ``axiom`` is the axiom number when the formula is one of the five axioms.
    """

    chapter: str
    label: str
    text: str
    kind: str
    description: str = ""
    free: Tuple[str, ...] = ()
    truth: Optional[bool] = None
    decided: bool = False
    bound: int = 10
    axiom: Optional[int] = None


@dataclass(frozen=True)
class GodelExample:
    """A string together with its Godel number.

    ``system`` is TNT (codon numbering) or MIU (M, I, U read as 3, 1, 0).
    """

    system: str
    chapter: str
    label: str
    text: str
    number: int


@dataclass(frozen=True)
class ArithmeticExample:
    """An MIU derivation written as numbers, with the rule used for each later line."""

    chapter: str
    label: str
    text: str
    numbers: Tuple[int, ...]
    rules: Tuple[int, ...]


@dataclass(frozen=True)
class Call:
    """A call of a procedure and its expected value.

    ``expected`` is None when the call does not end; it is then expected to
    reach the program's step limit.
    """

    procedure: str
    args: Tuple[int, ...]
    expected: Optional[Value]


@dataclass(frozen=True)
class ProgramExample:
    """A BlooP or FlooP program with calls of its procedures."""

    chapter: str
    label: str
    text: str
    language: str
    calls: Tuple[Call, ...]
    max_steps: int = 200_000


Example = Union[StringExample, RuleExample, DerivationExample, TNTExample, GodelExample,
                ArithmeticExample, ProgramExample]


# ---------------------------------------------------------------------------
# Chapter I: the MIU-system
# ---------------------------------------------------------------------------


def miu_examples() -> List[Example]:
    """Return the MIU-system examples of chapter I."""
    s = lambda label, text, status: StringExample(MIU, "I", label, text, status)  # noqa: E731
    r = lambda label, before, after, rule: RuleExample(  # noqa: E731
        MIU, "I", label, before, after, rule)
    return [
        s("MIU: the single axiom", "MI", AXIOM),
        s("MIU: the target string of the puzzle", "MU", NON_THEOREM),
        s("MIU: a string not starting with M", "UIM", NON_THEOREM),
        s("MIU: a string with no I at all", "MUUMUU", NON_THEOREM),
        r("MIU rule 1 on MI", "MI", "MIU", 1),
        r("MIU rule 2 on MIU", "MIU", "MIUIU", 2),
        r("MIU rule 2 on MUM", "MUM", "MUMUM", 2),
        r("MIU rule 2 on MU", "MU", "MUU", 2),
        r("MIU rule 3 inside UMIIIMU", "UMIIIMU", "UMUMU", 3),
        r("MIU rule 3 on MIIII, leftmost triple", "MIIII", "MUI", 3),
        r("MIU rule 3 on MIIII, rightmost triple", "MIIII", "MIU", 3),
        r("MIU rule 3 on MIII", "MIII", "MU", 3),
        r("MIU rule 4 on UUU", "UUU", "U", 4),
        r("MIU rule 4 on MUUUIII", "MUUUIII", "MUIII", 4),
        DerivationExample(MIU, "I", "MIU: a derivation of MUIIU",
                          "MI\nMII\nMIIII\nMIIIIU\nMUIU\nMUIUUIU\nMUIIU", "MUIIU"),
        s("MIU: one step from the axiom, by rule 1", "MIU", THEOREM),
        s("MIU: one step from the axiom, by rule 2", "MII", THEOREM),
        s("MIU: two steps, MII then rule 1", "MIIU", THEOREM),
        s("MIU: two steps, MIU then rule 2", "MIUIU", THEOREM),
        s("MIU: two steps, MII then rule 2", "MIIII", THEOREM),
        s("MIU: three steps ending in rule 1", "MIIIIU", THEOREM),
        s("MIU: three steps ending in rule 2 on MIIU", "MIIUIIU", THEOREM),
        s("MIU: three steps ending in rule 2 on MIUIU", "MIUIUIUIU", THEOREM),
        s("MIU: three steps ending in rule 2 on MIIII", "MIIIIIIII", THEOREM),
        s("MIU: three steps ending in rule 3", "MUI", THEOREM),
    ]


# ---------------------------------------------------------------------------
# Chapter II: the pq-system
# ---------------------------------------------------------------------------


def pq_examples() -> List[Example]:
    """Return the pq-system examples of chapter II."""
    s = lambda label, text, status: StringExample(PQ, "II", label, text, status)  # noqa: E731
    return [
        s("pq: an axiom (2 + 1 = 3)", "--p-q---", AXIOM),
        s("pq: the smallest axiom (1 + 1 = 2)", "-p-q--", AXIOM),
        RuleExample(PQ, "II", "pq: the rule applied to a string of the right shape",
                    "--p---q-", "--p----q--"),
        s("pq: a string that is not a theorem (2 + 3 = 1)", "--p---q-", NON_THEOREM),
        s("pq: a theorem (2 + 2 = 4)", "--p--q----", THEOREM),
        s("pq: a non-theorem (2 + 2 = 1)", "--p--q-", NON_THEOREM),
        s("pq: a theorem (2 + 3 = 5)", "--p---q-----", THEOREM),
        s("pq: a non-theorem (2 + 3 = 4)", "--p---q----", NON_THEOREM),
        s("pq: a non-theorem (2 + 3 = 3)", "--p---q---", NON_THEOREM),
        s("pq: a non-theorem (2 + 3 = 2)", "--p---q--", NON_THEOREM),
        s("pq: a string with two p signs", "--p--p--", ILL_FORMED),
        DerivationExample(PQ, "II", "pq: a derivation of 2 + 3 = 5",
                          "--p-q---\n--p--q----\n--p---q-----", "--p---q-----"),
    ]


# ---------------------------------------------------------------------------
# Chapter III: the tq-system and the C-type theorems
# ---------------------------------------------------------------------------


def tq_examples() -> List[Example]:
    """Return the tq-system and C-type examples of chapter III."""
    s = lambda label, text, status: StringExample(TQ, "III", label, text, status)  # noqa: E731
    out: List[Example] = [
        s("tq: a theorem (2 x 3 = 6)", "--t---q------", THEOREM),
        s("tq: a non-theorem (2 x 2 = 3)", "--t--q---", NON_THEOREM),
        s("tq: an axiom (2 x 1 = 2)", "--t-q--", AXIOM),
        DerivationExample(TQ, "III", "tq: a derivation of 2 x 3 = 6",
                          "--t-q--\n--t--q----\n--t---q------", "--t---q------"),
        RuleExample(C_TYPE, "III", "C: the C rule on 2 x 3 = 6", "--t---q------", "C------"),
    ]
    for n in (4, 6, 8, 9, 10, 12, 14, 15, 16, 18):
        out.append(StringExample(C_TYPE, "III", f"C: {n} is composite", "C" + "-" * n, THEOREM))
    return out


# ---------------------------------------------------------------------------
# Chapter VII: the Propositional Calculus
# ---------------------------------------------------------------------------

_PC_P_IMPLIES_NOT_NOT_P = """\
[
    P  premise
    ~~P  double-tilde
]
<P⊃~~P>  fantasy rule
"""

_PC_AND_COMMUTES = """\
[
    <P∧Q>  premise
    P  separation
    Q  separation
    <Q∧P>  joining
]
<<P∧Q>⊃<Q∧P>>  fantasy rule
"""

_PC_NESTED = """\
[
    P  premise
    [
        Q  premise
        P  carry-over
        <P∧Q>  joining
    ]
    <Q⊃<P∧Q>>  fantasy rule
]
<P⊃<Q⊃<P∧Q>>>  fantasy rule
"""

_PC_EXCLUDED_MIDDLE = """\
[
    P  premise
    ~~P  double-tilde
]
<P⊃~~P>  fantasy rule
<~~~P⊃~P>  contrapositive
<~P⊃~P>  double-tilde
<P∨~P>  switcheroo
"""

_PC_CONTRADICTION = """\
[
    <P∧~P>  premise
    P  separation
    ~P  separation
    [
        ~Q  premise
        ~P  carry-over
    ]
    <~Q⊃~P>  fantasy rule
    <P⊃Q>  contrapositive
    Q  detachment
]
<<P∧~P>⊃Q>  fantasy rule
"""

_PC_GANTO = """\
[
    <<P⊃Q>∧<~P⊃Q>>  premise
    <P⊃Q>  separation
    <~P⊃Q>  separation
    <~Q⊃~P>  contrapositive
    <~Q⊃~~P>  contrapositive
    [
        ~Q  premise
        <~Q⊃~P>  carry-over
        ~P  detachment
        <~Q⊃~~P>  carry-over
        ~~P  detachment
        <~P∧~~P>  joining
        ~<P∨~P>  De Morgan
    ]
    <~Q⊃~<P∨~P>>  fantasy rule
    <<P∨~P>⊃Q>  contrapositive
    [
        ~P  premise
    ]
    <~P⊃~P>  fantasy rule
    <P∨~P>  switcheroo
    Q  detachment
]
<<<P⊃Q>∧<~P⊃Q>>⊃Q>  fantasy rule
"""

def propcalc_examples() -> List[Example]:
    """Return the Propositional Calculus examples of chapter VII."""
    s = lambda label, text, status: StringExample(  # noqa: E731
        PROPCALC, "VII", label, text, status)
    d = lambda label, text, conclusion: DerivationExample(  # noqa: E731
        PROPCALC, "VII", label, text, conclusion)
    return [
        s("PC: an atom", "P", WELL_FORMED),
        s("PC: a negated atom", "~P", WELL_FORMED),
        s("PC: a doubly negated atom", "~~P", WELL_FORMED),
        s("PC: a primed atom", "Q'", WELL_FORMED),
        s("PC: a negated primed atom", "~Q'", WELL_FORMED),
        s("PC: a conjunction", "<P∧~Q'>", WELL_FORMED),
        s("PC: a negated conjunction", "~<P∧~Q'>", WELL_FORMED),
        s("PC: a doubly negated implication", "~~<P⊃~Q'>", WELL_FORMED),
        s("PC: a disjunction of the last two", "<~<P∧~Q'>∨~~<P⊃~Q'>>", WELL_FORMED),
        s("PC: brackets around a lone atom", "<P>", ILL_FORMED),
        s("PC: brackets around a negated atom", "<~P>", ILL_FORMED),
        s("PC: three atoms in one pair of brackets", "<P∧Q∧R>", ILL_FORMED),
        s("PC: a plain conjunction", "<P∧Q>", WELL_FORMED),
        s("PC: a tilde placed before a connective", "<<P∧Q>∧<Q~∧P>>", ILL_FORMED),
        s("PC: a conjunction of a formula and its negation", "<P∧~P>", WELL_FORMED),
        s("PC: a nested compound with a primed atom", "<<P∨<Q⊃R>>∧<~P∨~R'>>", WELL_FORMED),
        s("PC: two compounds joined without outer brackets", "<P∧Q>∧<Q∧P>", ILL_FORMED),
        d("PC: an atom implies its double negation", _PC_P_IMPLIES_NOT_NOT_P, "<P⊃~~P>"),
        d("PC: conjunction can be reversed", _PC_AND_COMMUTES, "<<P∧Q>⊃<Q∧P>>"),
        d("PC: a fantasy inside a fantasy", _PC_NESTED, "<P⊃<Q⊃<P∧Q>>>"),
        d("PC: every formula or its negation", _PC_EXCLUDED_MIDDLE, "<P∨~P>"),
        d("PC: a contradiction implies anything", _PC_CONTRADICTION, "<<P∧~P>⊃Q>"),
        d("PC: Q follows when both P and not-P imply it", _PC_GANTO,
          "<<<P⊃Q>∧<~P⊃Q>>⊃Q>"),
    ]


# ---------------------------------------------------------------------------
# Chapter VIII: Typographical Number Theory
# ---------------------------------------------------------------------------

_TNT_NOT_S0_IS_0 = """\
∀a:~Sa=0  axiom 1
~S0=0  specification
"""

_TNT_NO_PREDECESSOR_OF_0 = """\
∀a:~Sa=0  axiom 1
~∃a:Sa=0  interchange
"""

_TNT_ONE_PLUS_ONE = """\
∀a:∀b:(a+Sb)=S(a+b)  axiom 3
∀b:(S0+Sb)=S(S0+b)  specification
(S0+S0)=S(S0+0)  specification
∀a:(a+0)=a  axiom 2
(S0+0)=S0  specification
S(S0+0)=SS0  add S
(S0+S0)=SS0  transitivity
"""

_TNT_ONE_TIMES_ONE = """\
∀a:∀b:(a·Sb)=((a·b)+a)  axiom 5
∀b:(S0·Sb)=((S0·b)+S0)  specification
(S0·S0)=((S0·0)+S0)  specification
∀a:∀b:(a+Sb)=S(a+b)  axiom 3
∀b:((S0·0)+Sb)=S((S0·0)+b)  specification
((S0·0)+S0)=S((S0·0)+0)  specification
∀a:(a+0)=a  axiom 2
((S0·0)+0)=(S0·0)  specification
∀a:(a·0)=0  axiom 4
(S0·0)=0  specification
((S0·0)+0)=0  transitivity
S((S0·0)+0)=S0  add S
((S0·0)+S0)=S0  transitivity
(S0·S0)=S0  transitivity
"""

_TNT_EQUALITY_AND_SUCCESSOR = """\
∀a:(a+0)=a  axiom 2
(a+0)=a  specification
a=(a+0)  symmetry
a=a  transitivity
∀a:a=a  generalization
Sa=Sa  specification
∃b:b=Sa  existence
∀a:∃b:b=Sa  generalization
"""

_TNT_BAD_GENERALIZATION = """\
[
    a=0  premise
    ∀a:a=0  generalization
]
"""

_TNT_BAD_SPECIFICATION = """\
∀a:(a+0)=a  axiom 2
(a+0)=a  specification
a=(a+0)  symmetry
a=a  transitivity
∀a:a=a  generalization
Sa=Sa  specification
∃b:b=Sa  existence
∀a:∃b:b=Sa  generalization
∃b:b=Sb  specification
"""

_TNT_INDUCTION = """\
∀a:∀b:(a+Sb)=S(a+b)  axiom 3
∀b:(0+Sb)=S(0+b)  specification
(0+Sb)=S(0+b)  specification
[
    (0+b)=b  premise
    S(0+b)=Sb  add S
    (0+Sb)=S(0+b)  carry-over
    (0+Sb)=Sb  transitivity
]
<(0+b)=b⊃(0+Sb)=Sb>  fantasy rule
∀b:<(0+b)=b⊃(0+Sb)=Sb>  generalization
∀a:(a+0)=a  axiom 2
(0+0)=0  specification
∀b:(0+b)=b  induction
"""


def tnt_examples() -> List[Example]:
    """Return the Typographical Number Theory examples of chapter VIII."""
    def f(label: str, text: str, description: str, free: Tuple[str, ...] = (),
          truth: Optional[bool] = None, decided: bool = False, bound: int = 10,
          axiom: Optional[int] = None) -> TNTExample:
        return TNTExample("VIII", label, text, FORMULA, description, free, truth, decided,
                          bound, axiom)

    def d(label: str, text: str, conclusion: str, refused_at: int = 0) -> DerivationExample:
        return DerivationExample(TNT, "VIII", label, text, conclusion, refused_at)

    out: List[Example] = [
        TNTExample("VIII", "TNT: the numeral for zero", "0", NUMERAL),
        TNTExample("VIII", "TNT: the numeral for one", "S0", NUMERAL),
        TNTExample("VIII", "TNT: the numeral for two", "SS0", NUMERAL),
        TNTExample("VIII", "TNT: the numeral for three", "SSS0", NUMERAL),
        TNTExample("VIII", "TNT: a plain variable", "e", TERM),
        TNTExample("VIII", "TNT: a variable with one prime", "d'", TERM),
        TNTExample("VIII", "TNT: a variable with two primes", "c''", TERM),
        TNTExample("VIII", "TNT: a variable with three primes", "b'''", TERM),
        TNTExample("VIII", "TNT: a variable with four primes", "a''''", TERM),
        TNTExample("VIII", "TNT: a sum of two variables", "(b+c)", TERM),
        TNTExample("VIII", "TNT: a product of two variables", "(b·c)", TERM),
        TNTExample("VIII", "TNT: a nested sum of numerals", "((S0+SS0)+SSS0)", TERM),
        TNTExample("VIII", "TNT: a product of a numeral and a variable", "(SS0·e)", TERM),
        TNTExample("VIII", "TNT: a variable plus a successor", "(d+Se)", TERM),
        f("TNT: one plus one equals two", "(S0+S0)=SS0", "1 + 1 = 2", (), True, True),
        f("TNT: open, b plus one is two", "(b+S0)=SS0", "b + 1 = 2", ("b",)),
        f("TNT: every number plus one is two", "∀b:(b+S0)=SS0",
          "for every b, b + 1 = 2", (), False, True),
        f("TNT: the same with c in place of b", "∀c:(c+S0)=SS0",
          "for every c, c + 1 = 2", (), False, True),
        f("TNT: open, b squared is two", "(b·b)=SS0", "b times b is 2", ("b",)),
        f("TNT: open, one plus one is b", "(S0+S0)=b", "b is 2", ("b",)),
        f("TNT: open, twice e is six", "(SS0·e)=SSSSSS0", "e is 3", ("e",)),
        f("TNT: six is even", "∃e:(SS0·e)=SSSSSS0",
          "some number doubled gives 6", (), True, True),
        f("TNT: two is not a square", "∀b:~(b·b)=SS0",
          "no number times itself gives 2", (), True),
        f("TNT: five is prime", "~∃b:∃c:SSSSS0=(SSb·SSc)",
          "5 is not a product of two numbers that are each at least 2", (), True),
        f("TNT: open, d plus e plus one is prime", "~∃b:∃c:(d+Se)=(SSb·SSc)",
          "d + e + 1 is not a product of two numbers each at least 2", ("d", "e")),
        f("TNT: infinitely many primes", "∀d:∃e:~∃b:∃c:(d+Se)=(SSb·SSc)",
          "above every d lies a number that is not a product of two numbers each "
          "at least 2", (), True),
        f("TNT: seven is not a sum of two positive cubes",
          "~∃b:∃c:SSSSSSS0=(((Sb·Sb)·Sb)+((Sc·Sc)·Sc))",
          "no two positive cubes add up to 7", (), True),
        f("TNT: no sum of two positive cubes is a cube",
          "~∃a:∃b:∃c:(((Sa·Sa)·Sa)+((Sb·Sb)·Sb))=((c·c)·c)",
          "the cube case of Fermat's last theorem", (), True),
        f("TNT: not every number is even", "~∀c:∃b:(SS0·b)=c",
          "some c is not twice any number", (), True),
        f("TNT: no number is even", "∀c:~∃b:(SS0·b)=c",
          "every c fails to be twice a number", (), False, True),
        f("TNT: every number differs from some double", "∀c:∃b:~(SS0·b)=c",
          "for each c some b has 2b different from c", (), True),
        f("TNT: no number doubles to every number", "~∃b:∀c:(SS0·b)=c",
          "there is no b whose double equals every c", (), True),
        f("TNT: some double is not every number", "∃b:~∀c:(SS0·b)=c",
          "some b has a double that differs from some c", (), True, True),
        f("TNT: some double equals no number", "∃b:∀c:~(SS0·b)=c",
          "some b has a double equal to no number at all", (), False),
        f("TNT: a false premise implies anything", "<S0=0⊃∀c:~∃b:(b+b)=c>",
          "if 1 were 0, every number would be odd", (), True, True),
        f("TNT: one is or is not zero", "<S0=0∨~S0=0>",
          "either 1 is 0 or it is not", (), True, True),
        f("TNT: every number equals four", "∀a:a=SSSS0",
          "all natural numbers are 4", (), False, True),
        f("TNT: no number equals its own square", "~∃a:a=(a·a)",
          "no a with a = a times a (false: 0 and 1 are such numbers)", (), False, True),
        f("TNT: different numbers have different successors", "∀a:∀b:<~a=b⊃~Sa=Sb>",
          "the successor function is one-to-one", (), True),
        f("TNT: if one equals zero then every number is odd",
          "<S0=0⊃∀a:~∃b:a=(SS0·b)>", "a conditional with a false premise", (), True, True),
        f("TNT: open, b is a power of two",
          "<~b=0∧∀c:<∃d:b=(c·d)⊃<c=S0∨∃e:c=(SS0·e)>>>",
          "b is positive and every divisor of b is 1 or even", ("b",)),
        f("TNT: axiom 1", "∀a:~Sa=0", "zero is not a successor", (), True, axiom=1),
        f("TNT: axiom 2", "∀a:(a+0)=a", "adding zero changes nothing", (), True, axiom=2),
        f("TNT: axiom 3", "∀a:∀b:(a+Sb)=S(a+b)", "how addition meets successor", (), True,
          axiom=3),
        f("TNT: axiom 4", "∀a:(a·0)=0", "times zero is zero", (), True, axiom=4),
        f("TNT: axiom 5", "∀a:∀b:(a·Sb)=((a·b)+a)", "how multiplication meets successor",
          (), True, axiom=5),
    ]
    for n in range(5):
        k = "S" * n + "0"
        out.append(f(f"TNT: zero plus {n} equals {n}", f"(0+{k})={k}",
                     f"0 + {n} = {n}", (), True, True))
    out += [
        f("TNT: zero plus any number is that number", "∀a:(0+a)=a",
          "0 + a = a for every a", (), True),
        f("TNT: the negation of the last", "~∀a:(0+a)=a",
          "some a has 0 + a different from a", (), False),
        d("TNT: one is not zero", _TNT_NOT_S0_IS_0, "~S0=0"),
        d("TNT: zero is no number's successor", _TNT_NO_PREDECESSOR_OF_0, "~∃a:Sa=0"),
        d("TNT: one plus one equals two, derived", _TNT_ONE_PLUS_ONE, "(S0+S0)=SS0"),
        d("TNT: one times one equals one, derived", _TNT_ONE_TIMES_ONE, "(S0·S0)=S0"),
        d("TNT: every number has a successor", _TNT_EQUALITY_AND_SUCCESSOR, "∀a:∃b:b=Sa"),
        d("TNT: generalizing a variable free in a premise", _TNT_BAD_GENERALIZATION, "",
          refused_at=3),
        d("TNT: specifying with a variable that gets captured", _TNT_BAD_SPECIFICATION, "",
          refused_at=9),
        d("TNT: zero plus b is b, by induction", _TNT_INDUCTION, "∀b:(0+b)=b"),
    ]
    return out


# ---------------------------------------------------------------------------
# Chapter IX: Godel numbering
# ---------------------------------------------------------------------------


def godel_examples() -> List[Example]:
    """Return the Godel numbering examples of chapter IX (and two from chapter XIII)."""
    def m(label: str, text: str, number: int) -> GodelExample:
        return GodelExample(MIU, "IX", label, text, number)

    return [
        GodelExample(TNT, "IX", "Godel: axiom 1 as codons", "∀a:~Sa=0",
                     626262636223123262111666),
        GodelExample(TNT, "IX", "Godel: axiom 3 in austere form as codons",
                     "∀a:∀a':(a+Sa')=S(a+a')",
                     626262636626262163636362262112123262163323111123362262112262163323),
        GodelExample(TNT, "XIII", "Godel: zero equals zero", "0=0", 666111666),
        GodelExample(TNT, "XIII", "Godel: one equals zero", "S0=0", 123666111666),
        m("Godel: MI as a number", "MI", 31),
        m("Godel: MU as a number", "MU", 30),
        m("Godel: MIIU as a number", "MIIU", 3110),
        m("Godel: MIII as a number", "MIII", 3111),
        ArithmeticExample("IX", "Godel: a derivation of MUIIU in numbers",
                          "MI\nMII\nMIIII\nMUI\nMUIU\nMUIUUIU\nMUIIU",
                          (31, 311, 31111, 301, 3010, 3010010, 30110),
                          (2, 2, 3, 1, 2, 4)),
    ]


# ---------------------------------------------------------------------------
# Chapter XIII: BlooP and FlooP
# ---------------------------------------------------------------------------

_POWER = """\
DEFINE PROCEDURE "TWO-TO-THE-THREE-TO-THE" [N]:
BLOCK 0: BEGIN
    CELL(0) <= 1;
    LOOP N TIMES:
    BLOCK 1: BEGIN
        CELL(0) <= 3 × CELL(0);
    BLOCK 1: END;
    OUTPUT <= 1;
    LOOP CELL(0) TIMES:
    BLOCK 2: BEGIN
        OUTPUT <= 2 × OUTPUT;
    BLOCK 2: END;
BLOCK 0: END.
"""

_FACTORIAL = """\
DEFINE PROCEDURE "FACTORIAL" [N]:
BLOCK 0: BEGIN
    OUTPUT <= 1;
    CELL(0) <= 1;
    LOOP N TIMES:
    BLOCK 1: BEGIN
        OUTPUT <= OUTPUT × CELL(0);
        CELL(0) <= CELL(0) + 1;
    BLOCK 1: END;
BLOCK 0: END.
"""

_ARITHMETIC = """\
DEFINE PROCEDURE "MINUS" [M,N]:
BLOCK 0: BEGIN
    LOOP M TIMES:
    BLOCK 1: BEGIN
        IF CELL(0) < N, THEN:
        BLOCK 2: BEGIN
            CELL(0) <= CELL(0) + 1;
            QUIT BLOCK 1;
        BLOCK 2: END
        OUTPUT <= OUTPUT + 1;
    BLOCK 1: END;
BLOCK 0: END.

DEFINE PROCEDURE "QUOTIENT" [M,N]:
BLOCK 0: BEGIN
    IF N = 0, THEN:
    QUIT BLOCK 0;
    LOOP AT MOST M TIMES:
    BLOCK 1: BEGIN
        IF (OUTPUT + 1) × N > M, THEN:
        ABORT LOOP 1;
        OUTPUT <= OUTPUT + 1;
    BLOCK 1: END;
BLOCK 0: END.

DEFINE PROCEDURE "REMAINDER" [M,N]:
BLOCK 0: BEGIN
    CELL(0) <= QUOTIENT [M,N] × N;
    LOOP AT MOST M + 1 TIMES:
    BLOCK 1: BEGIN
        IF CELL(0) + OUTPUT = M, THEN:
        ABORT LOOP 1;
        OUTPUT <= OUTPUT + 1;
    BLOCK 1: END;
BLOCK 0: END.
"""

_PRIME = """\
DEFINE PROCEDURE "PRIME?" [N]:
BLOCK 0: BEGIN
    IF N < 2, THEN:
    QUIT BLOCK 0;
    CELL(0) <= 2;
    LOOP AT MOST N TIMES:
    BLOCK 1: BEGIN
        IF CELL(0) × CELL(0) > N, THEN:
        BLOCK 2: BEGIN
            OUTPUT <= YES;
            QUIT BLOCK 0;
        BLOCK 2: END
        IF REMAINDER [N,CELL(0)] = 0, THEN:
        QUIT BLOCK 0;
        CELL(0) <= CELL(0) + 1;
    BLOCK 1: END;
BLOCK 0: END.
"""

_GOLDBACH = """\
DEFINE PROCEDURE "GOLDBACH?" [N]:
BLOCK 0: BEGIN
    CELL(0) <= 2;
    LOOP AT MOST N TIMES:
    BLOCK 1: BEGIN
        IF CELL(0) > N, THEN:
        ABORT LOOP 1;
        IF {PRIME? [CELL(0)] AND PRIME? [MINUS [N,CELL(0)]]}, THEN:
        BLOCK 2: BEGIN
            OUTPUT <= YES;
            QUIT BLOCK 0;
        BLOCK 2: END
        CELL(0) <= CELL(0) + 1;
    BLOCK 1: END;
BLOCK 0: END.
"""

_PERFECT = """\
DEFINE PROCEDURE "PERFECT?" [N]:
BLOCK 0: BEGIN
    IF N = 0, THEN:
    QUIT BLOCK 0;
    CELL(0) <= 1;
    LOOP MINUS [N,1] TIMES:
    BLOCK 1: BEGIN
        IF REMAINDER [N,CELL(0)] = 0, THEN:
        CELL(1) <= CELL(1) + CELL(0);
        CELL(0) <= CELL(0) + 1;
    BLOCK 1: END;
    IF CELL(1) = N, THEN:
    OUTPUT <= YES;
BLOCK 0: END.
"""

_PRIME_BEYOND = """\
DEFINE PROCEDURE "PRIME-BEYOND" [N]:
BLOCK 0: BEGIN
    CELL(0) <= N + 1;
    LOOP AT MOST N + 2 TIMES:
    BLOCK 1: BEGIN
        IF PRIME? [CELL(0)], THEN:
        ABORT LOOP 1;
        CELL(0) <= CELL(0) + 1;
    BLOCK 1: END;
    OUTPUT <= CELL(0);
BLOCK 0: END.
"""

_TORTOISE_PAIR = """\
DEFINE PROCEDURE "TORTOISE-PAIR?" [M,N]:
BLOCK 0: BEGIN
    IF {PRIME? [M] AND PRIME? [M + N]}, THEN:
    OUTPUT <= YES;
BLOCK 0: END.
"""

_TORTOISE = """\
DEFINE PROCEDURE "TORTOISE?" [N]:
BLOCK 0: BEGIN
    CELL(0) <= 2;
    MU-LOOP:
    BLOCK 1: BEGIN
        IF TORTOISE-PAIR? [CELL(0),N], THEN:
        ABORT LOOP 1;
        CELL(0) <= CELL(0) + 1;
    BLOCK 1: END;
    OUTPUT <= YES;
BLOCK 0: END.
"""

_MIU_WELL_FORMED = """\
DEFINE PROCEDURE "MIU-WELL-FORMED?" [N]:
BLOCK 0: BEGIN
    IF N = 0, THEN:
    QUIT BLOCK 0;
    CELL(0) <= N;
    LOOP AT MOST N TIMES:
    BLOCK 1: BEGIN
        IF CELL(0) = 0, THEN:
        ABORT LOOP 1;
        CELL(1) <= REMAINDER [CELL(0),10];
        IF NOT {CELL(1) = 0 OR CELL(1) = 1 OR CELL(1) = 3}, THEN:
        QUIT BLOCK 0;
        CELL(0) <= QUOTIENT [CELL(0),10];
    BLOCK 1: END;
    OUTPUT <= YES;
BLOCK 0: END.
"""


def bloop_examples() -> List[Example]:
    """Return the BlooP and FlooP examples of chapter XIII.

    The procedures carry the names the chapter gives them; their bodies are
    written for this package.  Procedures that others call are repeated in
    each program that needs them, so every program stands alone.
    """
    def p(label: str, text: str, calls: Tuple[Call, ...], language: str = bloop.BLOOP,
          max_steps: int = 200_000) -> ProgramExample:
        return ProgramExample("XIII", label, text, language, calls, max_steps)

    with_prime = _ARITHMETIC + _PRIME
    return [
        p("BlooP: two to the power three to the power N", _POWER,
          tuple(Call("TWO-TO-THE-THREE-TO-THE", (n,), 2 ** 3 ** n) for n in range(3))),
        p("BlooP: factorial", _FACTORIAL,
          (Call("FACTORIAL", (4,), 24), Call("FACTORIAL", (0,), 1),
           Call("FACTORIAL", (6,), 720))),
        p("BlooP: subtraction, quotient and remainder", _ARITHMETIC,
          (Call("REMAINDER", (24, 7), 3), Call("MINUS", (7, 2), 5), Call("MINUS", (2, 7), 0),
           Call("QUOTIENT", (24, 7), 3))),
        p("BlooP: primality test", with_prime,
          tuple(Call("PRIME?", (n,), n in (2, 3, 5, 7, 11, 13)) for n in range(15))),
        p("BlooP: sum of two primes", with_prime + _GOLDBACH,
          (Call("GOLDBACH?", (4,), True), Call("GOLDBACH?", (28,), True),
           Call("GOLDBACH?", (11,), False))),
        p("BlooP: perfect numbers", _ARITHMETIC + _PERFECT,
          (Call("PERFECT?", (6,), True), Call("PERFECT?", (28,), True),
           Call("PERFECT?", (12,), False))),
        p("BlooP: the first prime above a number", with_prime + _PRIME_BEYOND,
          (Call("PRIME-BEYOND", (33,), 37), Call("PRIME-BEYOND", (0,), 2))),
        p("BlooP: a prime M with M + N also prime", with_prime + _TORTOISE_PAIR,
          (Call("TORTOISE-PAIR?", (5, 1742), True), Call("TORTOISE-PAIR?", (5, 100), False))),
        p("FlooP: N is a difference of two primes", with_prime + _TORTOISE_PAIR + _TORTOISE,
          (Call("TORTOISE?", (1742,), True), Call("TORTOISE?", (7,), None)),
          bloop.FLOOP),
        p("BlooP: a number whose digits spell an MIU string", _ARITHMETIC + _MIU_WELL_FORMED,
          (Call("MIU-WELL-FORMED?", (310,), True), Call("MIU-WELL-FORMED?", (415,), False))),
    ]


# ---------------------------------------------------------------------------
# Checking
# ---------------------------------------------------------------------------

SYSTEMS: Dict[str, Callable[[], List[Example]]] = {
    "MIU": miu_examples,
    "pq": pq_examples,
    "tq": tq_examples,
    "Propositional Calculus": propcalc_examples,
    "TNT": tnt_examples,
    "Godel numbering": godel_examples,
    "BlooP and FlooP": bloop_examples,
}
"""Each system's name and the function that returns its examples."""


def all_examples() -> List[Example]:
    """Return every example, system by system, in chapter order."""
    return [example for get in SYSTEMS.values() for example in get()]


_STRING_TESTS: Dict[str, Tuple[Callable[[str], bool], Callable[[str], bool],
                               Callable[[str], bool]]] = {
    # system: (well-formed, theorem, axiom)
    PQ: (strings.pq_is_well_formed, strings.pq_is_theorem, strings.pq_is_axiom),
    TQ: (strings.tq_is_well_formed, strings.tq_is_theorem, strings.tq_is_axiom),
    C_TYPE: (strings.c_is_well_formed, strings.c_is_theorem, lambda s: False),
}

_RULES: Dict[str, Callable[[str], Optional[str]]] = {
    PQ: strings.pq_rule,
    TQ: strings.tq_rule,
    C_TYPE: strings.c_rule,
}


def _check_string(ex: StringExample) -> Tuple[bool, str]:
    if ex.system == PROPCALC:
        formed = propcalc.is_well_formed(ex.text)
        return formed == (ex.status == WELL_FORMED), f"well-formed: {formed}"
    if ex.system == MIU:
        formed = strings.is_well_formed(ex.text)
        if ex.status == AXIOM:
            return ex.text == strings.MIU_AXIOM, "the axiom is MI"
        if ex.status == THEOREM:
            found = strings.derive(ex.text, max_steps=8, max_length=16)
            steps = "none found" if found is None else f"{len(found) - 1} steps"
            return found is not None, f"derivation: {steps}"
        if ex.status == NON_THEOREM:
            reason = strings.explain_unreachable(ex.text)
            return formed and reason is not None, reason or "no invariant excludes it"
        return formed == (ex.status == WELL_FORMED), f"well-formed: {formed}"
    well_formed, theorem, axiom = _STRING_TESTS[ex.system]
    formed = well_formed(ex.text)
    if ex.status == ILL_FORMED:
        return not formed, f"well-formed: {formed}"
    if ex.status == AXIOM:
        return axiom(ex.text), f"axiom: {axiom(ex.text)}"
    is_theorem = theorem(ex.text)
    return formed and is_theorem == (ex.status == THEOREM), f"theorem: {is_theorem}"


def _check_rule(ex: RuleExample) -> Tuple[bool, str]:
    if ex.system == MIU:
        found = [s for s in strings.successors(ex.before)
                 if s.string == ex.after and s.rule == ex.rule]
        return bool(found), f"rule {ex.rule} gives {ex.after}: {bool(found)}"
    result = _RULES[ex.system](ex.before)
    return result == ex.after, f"the rule gives {result}"


def _check_string_derivation(ex: DerivationExample) -> Tuple[bool, str]:
    lines = ex.text.splitlines()
    if lines[-1] != ex.conclusion:
        return False, "the last line is not the conclusion"
    if ex.system == MIU:
        verdicts = strings.check_derivation(lines)
        bad = [v for v in verdicts if not v.ok]
        rules = " ".join(str(v.rule) for v in verdicts)
        return not bad, f"rules used: {rules}" if not bad else f"refused: {bad[0].line}"
    axiom = _STRING_TESTS[ex.system][2]
    if not axiom(lines[0]):
        return False, "the first line is not an axiom"
    for before, after in zip(lines, lines[1:]):
        if _RULES[ex.system](before) != after:
            return False, f"{after} does not follow from {before}"
    return True, f"{len(lines)} lines, axiom then the rule"


def _check_formal_derivation(ex: DerivationExample) -> Tuple[bool, str]:
    module = propcalc if ex.system == PROPCALC else tnt
    try:
        checked = module.check_derivation(ex.text)
    except propcalc.DerivationError as error:
        return error.line == ex.refused_at, f"refused at line {error.line}: {error.reason}"
    if ex.refused_at:
        return False, "accepted, but it should be refused"
    conclusion = module.parse(ex.conclusion)
    ok = checked.conclusion == conclusion
    return ok, f"{len(checked.steps)} lines, conclusion {checked.conclusion}"


def _check_tnt(ex: TNTExample) -> Tuple[bool, str]:
    if ex.kind == NUMERAL:
        return tnt.is_numeral(ex.text), f"numeral: {tnt.is_numeral(ex.text)}"
    if ex.kind == TERM:
        return tnt.is_term(ex.text), f"term: {tnt.is_term(ex.text)}"
    if ex.kind == ILL_FORMED:
        formed = tnt.is_well_formed(ex.text) or tnt.is_term(ex.text)
        return not formed, f"well-formed: {formed}"
    if not tnt.is_well_formed(ex.text):
        return False, "not well-formed"
    free = tuple(sorted(tnt.free_variables(ex.text)))
    if free != tuple(sorted(ex.free)):
        return False, f"free variables {free}"
    if ex.axiom is not None and tnt.axiom_number(ex.text) != ex.axiom:
        return False, f"axiom number {tnt.axiom_number(ex.text)}"
    if free:
        return True, f"open, free: {', '.join(free)}"
    result = tnt.evaluate(ex.text, max_bound=ex.bound)
    if ex.decided:
        return result == ex.truth, f"evaluates to {result}"
    return result in (None, ex.truth), f"evaluates to {result} (expected {ex.truth})"


def _check_godel(ex: GodelExample) -> Tuple[bool, str]:
    if ex.system == MIU:
        number, back = godel.miu_number(ex.text), godel.miu_string(ex.number)
    else:
        number, back = godel.encode(ex.text), godel.decode(ex.number)
    return number == ex.number and back == ex.text, f"{ex.text} <-> {number}"


def _check_arithmetic(ex: ArithmeticExample) -> Tuple[bool, str]:
    words = ex.text.splitlines()
    if [godel.miu_number(w) for w in words] != list(ex.numbers):
        return False, "the numbers do not match the strings"
    for before, after, rule in zip(ex.numbers, ex.numbers[1:], ex.rules):
        found = [s for s in godel.arithmetic_successors(before)
                 if s.number == after and s.rule == rule]
        if not found:
            return False, f"rule {rule} does not take {before} to {after}"
    return True, " -> ".join(str(n) for n in ex.numbers)


def _check_program(ex: ProgramExample) -> Tuple[bool, str]:
    program = bloop.parse(ex.text, language=ex.language)
    shown = []
    for call in ex.calls:
        try:
            got: Optional[Value] = bloop.run(program, call.procedure, call.args,
                                             max_steps=ex.max_steps)
        except bloop.StepLimit:
            got = None
        if got != call.expected:
            return False, f"{call.procedure} {list(call.args)} gave {got}"
        shown.append(f"{call.procedure} {list(call.args)} = "
                     f"{'no result within the step limit' if got is None else got}")
    return True, "; ".join(shown)


def check(example: Example) -> Tuple[bool, str]:
    """Run one example through the package and return whether it behaves as expected."""
    if isinstance(example, StringExample):
        return _check_string(example)
    if isinstance(example, RuleExample):
        return _check_rule(example)
    if isinstance(example, DerivationExample):
        if example.system in (PROPCALC, TNT):
            return _check_formal_derivation(example)
        return _check_string_derivation(example)
    if isinstance(example, TNTExample):
        return _check_tnt(example)
    if isinstance(example, GodelExample):
        return _check_godel(example)
    if isinstance(example, ArithmeticExample):
        return _check_arithmetic(example)
    if isinstance(example, ProgramExample):
        return _check_program(example)
    raise TypeError(f"not an example: {example!r}")


def check_all(examples: Optional[List[Example]] = None) -> List[Tuple[str, bool, str]]:
    """Return ``(label, ok, detail)`` for every example, or for the ones given."""
    chosen = all_examples() if examples is None else examples
    return [(ex.label, *check(ex)) for ex in chosen]
