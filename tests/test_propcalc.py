"""Tests for the formula trees and the Propositional Calculus (chapter VII)."""

import dataclasses
import unittest
from dataclasses import dataclass
from typing import Sequence, Tuple

from geb_systems.formula import (
    And,
    Formula,
    Implies,
    Not,
    Or,
    atoms_of,
    positions,
    replace_at,
    subformula_at,
)
from geb_systems.propcalc import (
    GRAMMAR,
    CheckedDerivation,
    DerivationError,
    NotWellFormed,
    PropAtom,
    RuleError,
    carry_over,
    check_derivation,
    conclusion_is_tautology,
    contrapositive,
    de_morgan,
    detachment,
    double_tilde,
    evaluate,
    fantasy_rule,
    is_tautology,
    is_well_formed,
    joining,
    parse,
    rewrites_in_one_step,
    separation,
    switcheroo,
)

P, Q, R = PropAtom("P"), PropAtom("Q"), PropAtom("R")


@dataclass(frozen=True)
class Box(Formula):
    """A one-child node defined outside the package, to test extensibility."""

    body: Formula

    def children(self) -> Tuple[Formula, ...]:
        return (self.body,)

    def with_children(self, children: Sequence[Formula]) -> Formula:
        (body,) = children
        return Box(body)

    def render(self) -> str:
        return "#" + self.body.render()


# Book derivations, chapter VII, rewritten as test data.
P_IMPLIES_NOT_NOT_P = """\
[
    P
    ~~P\tdouble-tilde
]
"""

AND_COMMUTES = """\
[
    <P∧Q>\tpremise
    P\tseparation
    Q\tseparation
    <Q∧P>\tjoining
]
<<P∧Q>⊃<Q∧P>>\tfantasy rule
"""

NESTED_CARRY_OVER = """\
[
    P\tpremise of outer fantasy
    [
        Q\tpremise of inner fantasy
        P\tcarry-over of P into inner fantasy
        <P∧Q>\tjoining
    ]
    <Q⊃<P∧Q>>\tfantasy rule
]
<P⊃<Q⊃<P∧Q>>>\tfantasy rule
"""

EXCLUDED_MIDDLE = """\
[
    P
    ~~P\tdouble-tilde
]
<P⊃~~P>\tfantasy rule
<~~~P⊃~P>\tcontrapositive
<~P⊃~P>\tdouble-tilde
<P∨~P>\tswitcheroo
"""

GANTOS_AX = """\
[
  <<P⊃Q>∧<~P⊃Q>>      Ganto's axiom
  <P⊃Q>               separation
  <~Q⊃~P>             contrapositive
  <~P⊃Q>              separation
  <~Q⊃~~P>            contrapositive
  [
    ~Q                premise
    <~Q⊃~P>           carry-over of line 4
    ~P                detachment
    <~Q⊃~~P>          carry-over of line 6
    ~~P               detachment (lines 8 and 11)
    <~P∧~~P>          joining
    ~<P∨~P>           De Morgan
  ]
  <~Q⊃~<P∨~P>>        fantasy rule
  <<P∨~P>⊃Q>          contrapositive
  [
    ~P                premise (also outcome)
  ]
  <~P⊃~P>             fantasy rule
  <P∨~P>              switcheroo
  Q                   detachment (lines 22 and 17)
]
"""

GANTO_RULES = [
    "push", "premise", "separation", "contrapositive", "separation", "contrapositive",
    "push", "premise", "carry-over", "detachment", "carry-over", "detachment",
    "joining", "De Morgan", "fantasy rule", "fantasy rule", "contrapositive",
    "push", "premise", "fantasy rule", "fantasy rule", "switcheroo", "detachment",
    "fantasy rule",
]

BOOK_DERIVATIONS = [P_IMPLIES_NOT_NOT_P, AND_COMMUTES, NESTED_CARRY_OVER,
                    EXCLUDED_MIDDLE, GANTOS_AX]


def strip_justifications(text: str) -> str:
    """Return the derivation with every justification removed."""
    out = []
    for line in text.splitlines():
        body = line.strip().split("\t")[0].split("  ")[0]
        out.append(body)
    return "\n".join(out)


class FormulaTreeTests(unittest.TestCase):
    def test_printer_uses_book_notation(self):
        tree = Implies(And(P, Not(Q)), Or(Not(Not(P)), R))
        self.assertEqual(str(tree), "<<P∧~Q>⊃<~~P∨R>>")

    def test_nodes_are_immutable(self):
        with self.assertRaises(dataclasses.FrozenInstanceError):
            Not(P).body = Q  # type: ignore[misc]

    def test_connectives_with_same_operands_differ(self):
        self.assertNotEqual(And(P, Q), Or(P, Q))
        self.assertNotEqual(Or(P, Q), Implies(P, Q))
        self.assertEqual(And(P, Q), And(P, Q))
        self.assertEqual(hash(And(P, Q)), hash(And(P, Q)))

    def test_positions_subformula_and_replace(self):
        tree = parse("<P∧~Q>")
        paths = [path for path, _ in positions(tree)]
        self.assertEqual(paths, [(), (0,), (1,), (1, 0)])
        self.assertEqual(subformula_at(tree, (1, 0)), Q)
        self.assertEqual(str(replace_at(tree, (1, 0), R)), "<P∧~R>")
        with self.assertRaises(IndexError):
            subformula_at(tree, (0, 0))
        with self.assertRaises(IndexError):
            replace_at(tree, (2,), R)

    def test_atoms_in_order_of_first_appearance(self):
        self.assertEqual(atoms_of(parse("<<Q∧P>∨<Q⊃R'>>")), (Q, P, PropAtom("R'")))

    def test_new_node_kind_works_with_generic_functions(self):
        tree = Box(And(P, Q))
        self.assertEqual(str(tree), "#<P∧Q>")
        self.assertEqual(subformula_at(tree, (0, 1)), Q)
        self.assertEqual(str(double_tilde(tree, (0, 0), insert=True)), "#<~~P∧Q>")
        self.assertTrue(rewrites_in_one_step(Box(P), Box(Not(Not(P))), "double-tilde"))
        self.assertFalse(rewrites_in_one_step(Box(P), Not(Not(P)), "double-tilde"))
        with self.assertRaises(TypeError):
            evaluate(tree, {P: True, Q: True})


class GrammarTests(unittest.TestCase):
    def test_grammar_is_exposed(self):
        self.assertIn("ATOM", GRAMMAR)

    def test_round_trip_of_book_examples(self):
        for text in ["P", "~P", "~~P", "Q'", "~Q'", "<P∧~Q'>", "~<P∧~Q'>",
                     "~~<P⊃~Q'>", "<~<P∧~Q'>∨~~<P⊃~Q'>>", "R'''"]:
            with self.subTest(text=text):
                self.assertEqual(str(parse(text)), text)

    def test_well_formedness_exercise(self):
        # The strings whose positions are Fibonacci numbers are not well-formed.
        exercise = ["<P>", "<~P>", "<P∧Q∧R>", "<P∧Q>", "<<P∧Q>∧<Q~∧P>>",
                    "<P∧~P>", "<<P∨<Q⊃R>>∧<~P∨~R'>>", "<P∧Q>∧<Q∧P>"]
        verdicts = [is_well_formed(s) for s in exercise]
        self.assertEqual(verdicts, [False, False, False, True, False, True, True, False])

    def test_ascii_aliases_print_as_unicode(self):
        self.assertEqual(str(parse("<P&Q>")), "<P∧Q>")
        self.assertEqual(str(parse("<P|Q>")), "<P∨Q>")
        self.assertEqual(str(parse("<P->~Q>")), "<P⊃~Q>")
        self.assertEqual(parse("<<P&Q>->R>"), parse("<<P∧Q>⊃R>"))

    def test_spaces_inside_formula_are_ignored(self):
        self.assertEqual(parse("< P ∧ Q >"), And(P, Q))

    def test_rejects_other_letters_and_bad_primes(self):
        for text in ["S", "p", "'P", "P Q", "", "~", "<P⊃>", "(P∧Q)"]:
            with self.subTest(text=text):
                self.assertFalse(is_well_formed(text))
                with self.assertRaises(NotWellFormed):
                    parse(text)

    def test_atom_constructor_validates(self):
        with self.assertRaises(ValueError):
            PropAtom("S")


class RuleFunctionTests(unittest.TestCase):
    def test_joining(self):
        self.assertEqual(joining(P, Q), And(P, Q))

    def test_separation(self):
        self.assertEqual(separation(And(P, Q)), (P, Q))
        with self.assertRaises(RuleError):
            separation(Or(P, Q))

    def test_double_tilde_both_directions_and_inside(self):
        self.assertEqual(double_tilde(parse("~~P")), P)
        self.assertEqual(double_tilde(P, insert=True), parse("~~P"))
        self.assertEqual(double_tilde(parse("<P∧~~Q>"), (1,)), parse("<P∧Q>"))
        self.assertEqual(double_tilde(parse("<P∧Q>"), (0,), insert=True), parse("<~~P∧Q>"))
        with self.assertRaises(RuleError):
            double_tilde(parse("~P"))
        with self.assertRaises(RuleError):
            double_tilde(parse("<P∧~~Q>"), (0,))

    def test_fantasy_rule_and_carry_over(self):
        self.assertEqual(fantasy_rule(P, Q), Implies(P, Q))
        self.assertEqual(carry_over(P), P)

    def test_detachment(self):
        self.assertEqual(detachment(P, Implies(P, Q)), Q)
        with self.assertRaises(RuleError):
            detachment(Q, Implies(P, Q))
        with self.assertRaises(RuleError):
            detachment(P, And(P, Q))

    def test_contrapositive(self):
        self.assertEqual(contrapositive(parse("<P⊃Q>")), parse("<~Q⊃~P>"))
        self.assertEqual(contrapositive(parse("<~Q⊃~P>"), reverse=True), parse("<P⊃Q>"))
        self.assertEqual(contrapositive(parse("~<P⊃Q>"), (0,)), parse("~<~Q⊃~P>"))
        with self.assertRaises(RuleError):
            contrapositive(parse("<P∧Q>"))
        with self.assertRaises(RuleError):
            contrapositive(parse("<P⊃~Q>"), reverse=True)

    def test_de_morgan(self):
        self.assertEqual(de_morgan(parse("<~P∧~Q>")), parse("~<P∨Q>"))
        self.assertEqual(de_morgan(parse("~<P∨Q>"), reverse=True), parse("<~P∧~Q>"))
        self.assertEqual(de_morgan(parse("<R⊃<~P∧~Q>>"), (1,)), parse("<R⊃~<P∨Q>>"))
        with self.assertRaises(RuleError):
            de_morgan(parse("<~P∧Q>"))
        with self.assertRaises(RuleError):
            de_morgan(parse("~<P∧Q>"), reverse=True)

    def test_switcheroo(self):
        self.assertEqual(switcheroo(parse("<P∨Q>")), parse("<~P⊃Q>"))
        self.assertEqual(switcheroo(parse("<~P⊃Q>"), reverse=True), parse("<P∨Q>"))
        self.assertEqual(switcheroo(parse("~<P∨Q>"), (0,)), parse("~<~P⊃Q>"))
        with self.assertRaises(RuleError):
            switcheroo(parse("<P⊃Q>"))
        with self.assertRaises(RuleError):
            switcheroo(parse("<P⊃Q>"), reverse=True)

    def test_one_step_allows_one_rewrite_only(self):
        self.assertTrue(rewrites_in_one_step(parse("<P∧Q>"), parse("<~~P∧Q>"), "double-tilde"))
        self.assertFalse(
            rewrites_in_one_step(parse("<P∧Q>"), parse("<~~P∧~~Q>"), "double-tilde"))
        self.assertFalse(rewrites_in_one_step(parse("<P∧Q>"), parse("<P∨Q>"), "switcheroo"))


def wrapped(*lines: str) -> str:
    """Return a one-fantasy derivation whose inner lines are ``lines``."""
    return "\n".join(["["] + list(lines) + ["]"])


class DerivationRuleTests(unittest.TestCase):
    """Each rule is accepted on a right use and rejected on a wrong use."""

    def assert_accepts(self, text: str, line: int, rule: str, uses: Tuple[int, ...]):
        steps = {s.line: s for s in check_derivation(text).steps}
        self.assertEqual((steps[line].rule, steps[line].uses), (rule, uses))

    def assert_rejects(self, text: str, line: int, fragment: str = ""):
        with self.assertRaises(DerivationError) as caught:
            check_derivation(text)
        self.assertEqual(caught.exception.line, line)
        self.assertIn(fragment, caught.exception.reason)

    def test_joining(self):
        self.assert_accepts(wrapped("<P∧Q>", "P\tseparation", "<P∧P>\tjoining"),
                            4, "joining", (3, 3))
        self.assert_rejects(wrapped("P", "<P∧Q>\tjoining"), 3, "joining")

    def test_separation(self):
        self.assert_accepts(wrapped("<P∧Q>", "Q\tseparation"), 3, "separation", (2,))
        self.assert_rejects(wrapped("<P∧Q>", "R\tseparation"), 3, "separation")

    def test_double_tilde(self):
        self.assert_accepts(wrapped("<P∧Q>", "<~~P∧Q>\tdouble-tilde"),
                            3, "double-tilde", (2,))
        self.assert_accepts(wrapped("~~~P", "~P\tdouble-tilde"), 3, "double-tilde", (2,))
        self.assert_rejects(wrapped("P", "~P\tdouble-tilde"), 3, "double-tilde")
        self.assert_rejects(wrapped("<P∧Q>", "<~~P∧~~Q>\tdouble-tilde"), 3)

    def test_fantasy_rule(self):
        self.assert_accepts(P_IMPLIES_NOT_NOT_P + "<P⊃~~P>\tfantasy rule\n",
                            5, "fantasy rule", (2, 3))
        self.assert_rejects(P_IMPLIES_NOT_NOT_P + "<~~P⊃P>\tfantasy rule\n",
                            5, "fantasy rule")

    def test_pop_yields_implication(self):
        result = check_derivation(P_IMPLIES_NOT_NOT_P)
        pop = result.steps[-1]
        self.assertEqual((pop.kind, pop.rule, pop.uses), ("pop", "fantasy rule", (2, 3)))
        self.assertEqual(str(result.conclusion), "<P⊃~~P>")

    def test_one_line_fantasy_uses_premise_as_outcome(self):
        self.assertEqual(str(check_derivation("[\n~P\n]").conclusion), "<~P⊃~P>")

    def test_carry_over(self):
        self.assert_accepts(NESTED_CARRY_OVER, 5, "carry-over", (2,))
        self.assert_rejects(
            "[\nP\n[\nQ\nR\tcarry-over\n]\n]", 5, "carry-over")

    def test_detachment(self):
        self.assert_accepts(wrapped("<P∧<P⊃Q>>", "P\tseparation", "<P⊃Q>\tseparation",
                                    "Q\tdetachment"), 5, "detachment", (3, 4))
        self.assert_rejects(wrapped("<P⊃Q>", "Q\tdetachment"), 3, "detachment")

    def test_contrapositive(self):
        self.assert_accepts(wrapped("<P⊃Q>", "<~Q⊃~P>\tcontrapositive"),
                            3, "contrapositive", (2,))
        self.assert_accepts(wrapped("<~Q⊃~P>", "<P⊃Q>\tcontrapositive"),
                            3, "contrapositive", (2,))
        self.assert_accepts(wrapped("~<P⊃Q>", "~<~Q⊃~P>\tcontrapositive"),
                            3, "contrapositive", (2,))
        self.assert_rejects(wrapped("<P⊃Q>", "<~P⊃~Q>\tcontrapositive"), 3, "contrapositive")

    def test_de_morgan(self):
        self.assert_accepts(wrapped("<~P∧~Q>", "~<P∨Q>\tDe Morgan"), 3, "De Morgan", (2,))
        self.assert_accepts(wrapped("~<P∨Q>", "<~P∧~Q>\tDe Morgan's rule"),
                            3, "De Morgan", (2,))
        self.assert_rejects(wrapped("<~P∧~Q>", "~<P∧Q>\tDe Morgan"), 3, "De Morgan")

    def test_switcheroo(self):
        self.assert_accepts(wrapped("<P∨Q>", "<~P⊃Q>\tswitcheroo"), 3, "switcheroo", (2,))
        self.assert_accepts(wrapped("<~P⊃Q>", "<P∨Q>\tswitcheroo"), 3, "switcheroo", (2,))
        self.assert_rejects(wrapped("<P∨Q>", "<P⊃Q>\tswitcheroo"), 3, "switcheroo")

    def test_modus_ponens_is_an_alias_for_detachment(self):
        self.assert_accepts(wrapped("<P∧<P⊃Q>>", "P  separation", "<P⊃Q>  separation",
                                    "Q  modus ponens"), 5, "detachment", (3, 4))


class DerivationTests(unittest.TestCase):
    def test_book_derivations_check(self):
        expected = ["<P⊃~~P>", "<<P∧Q>⊃<Q∧P>>", "<P⊃<Q⊃<P∧Q>>>", "<P∨~P>",
                    "<<<P⊃Q>∧<~P⊃Q>>⊃Q>"]
        for text, conclusion in zip(BOOK_DERIVATIONS, expected):
            with self.subTest(conclusion=conclusion):
                self.assertEqual(str(check_derivation(text).conclusion), conclusion)

    def test_gantos_ax_rules_and_lines(self):
        steps = check_derivation(GANTOS_AX).steps
        self.assertEqual([s.rule for s in steps], GANTO_RULES)
        by_line = {s.line: s for s in steps}
        self.assertEqual(by_line[9].uses, (4,))
        self.assertEqual(by_line[12].uses, (8, 11))
        self.assertEqual(by_line[23].uses, (22, 17))
        self.assertEqual(by_line[8].depth, 2)
        self.assertEqual(by_line[24].depth, 0)

    def test_checker_finds_rules_without_justifications(self):
        stripped = check_derivation(strip_justifications(GANTOS_AX)).steps
        self.assertEqual([s.rule for s in stripped], GANTO_RULES)
        for text in BOOK_DERIVATIONS:
            with self.subTest(text=text):
                full = check_derivation(text)
                bare = check_derivation(strip_justifications(text))
                self.assertEqual(full.conclusion, bare.conclusion)

    def test_book_style_line_labels_are_ignored(self):
        text = "(1) [\n(2)   P\n(3)   ~~P  double-tilde\n(4) ]\n"
        self.assertEqual(str(check_derivation(text).conclusion), "<P⊃~~P>")

    def test_ascii_aliases_in_derivations(self):
        text = "[\n<P&Q>\nP  separation\n]\n<<P&Q>->P>  fantasy rule"
        self.assertEqual(str(check_derivation(text).conclusion), "<<P∧Q>⊃P>")

    def test_theorems_are_lines_outside_every_fantasy(self):
        result = check_derivation(EXCLUDED_MIDDLE)
        self.assertEqual([str(t) for t in result.theorems],
                         ["<P⊃~~P>", "<P⊃~~P>", "<~~~P⊃~P>", "<~P⊃~P>", "<P∨~P>"])


class ScopingTests(unittest.TestCase):
    def assert_rejects(self, text: str, line: int, fragment: str = ""):
        with self.assertRaises(DerivationError) as caught:
            check_derivation(text)
        self.assertEqual(caught.exception.line, line)
        self.assertIn(fragment, caught.exception.reason)

    def test_line_of_closed_fantasy_cannot_be_used_outside(self):
        self.assert_rejects("[\nP\n~~P\n]\n~~P", 5)
        self.assert_rejects("[\nP\n~~P\n]\n~~~~P\tdouble-tilde", 5, "double-tilde")

    def test_line_of_closed_fantasy_cannot_be_carried_into_a_sibling(self):
        self.assert_rejects("[\nP\n]\n[\nQ\nP\tcarry-over\n]", 6, "carry-over")

    def test_inner_line_cannot_be_exported_to_outer_fantasy(self):
        self.assert_rejects("[\nP\n[\nQ\n]\nQ\n]", 6)

    def test_outer_line_needs_carry_over_inside(self):
        self.assert_rejects("[\nP\n[\nQ\n<P∧Q>\tjoining\n]\n]", 5, "joining")

    def test_carry_over_reaches_one_level_only(self):
        self.assert_rejects("[\nP\n[\nQ\n[\nR\nP\tcarry-over\n]\n]\n]", 7, "carry-over")
        twice = "[\nP\n[\nQ\nP\tcarry-over\n[\nR\nP\tcarry-over\n]\n]\n]"
        self.assertEqual(str(check_derivation(twice).conclusion), "<P⊃<Q⊃<R⊃P>>>")

    def test_carry_over_outside_fantasy_is_rejected(self):
        self.assert_rejects("[\nP\n]\n<P⊃P>\tcarry-over", 4, "inside a fantasy")

    def test_no_axioms(self):
        self.assert_rejects("P", 1, "no rule")
        self.assert_rejects("P\tpremise", 1, "no axioms")

    def test_only_first_line_of_fantasy_is_premise(self):
        self.assert_rejects("[\nP\nQ\tpremise\n]", 3, "premise")

    def test_bracket_errors(self):
        self.assert_rejects("]", 1, "no open fantasy")
        self.assert_rejects("[\n]", 2, "premise")
        self.assert_rejects("[\n[\nP\n]\n]", 2, "premise")
        self.assert_rejects("[\nP\n[\nQ\n]", 1, "never closed")
        self.assert_rejects("[\nP\n[\nQ", 3, "never closed")

    def test_malformed_and_unknown_lines(self):
        self.assert_rejects("[\n<P∧Q\n]", 2, "well-formed")
        self.assert_rejects("[\nP\n~~P\told theorem\n]", 3, "unknown rule")

    def test_empty_derivation(self):
        self.assert_rejects("\n\n", 0, "empty")


class TruthTableTests(unittest.TestCase):
    def test_is_tautology(self):
        self.assertTrue(is_tautology(parse("<P∨~P>")))
        self.assertTrue(is_tautology(parse("<<<P⊃Q>∧<~P⊃Q>>⊃Q>")))
        self.assertFalse(is_tautology(P))
        self.assertFalse(is_tautology(parse("<P⊃Q>")))
        self.assertFalse(is_tautology(parse("<P∧~P>")))

    def test_evaluate(self):
        self.assertTrue(evaluate(parse("<P⊃Q>"), {P: False, Q: False}))
        self.assertFalse(evaluate(parse("<P⊃Q>"), {P: True, Q: False}))
        self.assertTrue(evaluate(parse("<P∨Q>"), {P: False, Q: True}))
        self.assertFalse(evaluate(parse("<P∧Q>"), {P: False, Q: True}))

    def test_every_book_derivation_is_sound(self):
        for text in BOOK_DERIVATIONS:
            with self.subTest(text=text):
                result = check_derivation(text)
                self.assertTrue(conclusion_is_tautology(result))
                self.assertTrue(all(is_tautology(t) for t in result.theorems))

    def test_conclusion_check_needs_a_conclusion(self):
        with self.assertRaises(ValueError):
            conclusion_is_tautology(CheckedDerivation(()))


if __name__ == "__main__":
    unittest.main()
