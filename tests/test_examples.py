"""Every example in geb_systems.examples behaves as its expected status says."""

import unittest
from math import factorial
from typing import Callable, Dict, Union

from geb_systems import bloop, examples, godel, propcalc, strings, tnt
from geb_systems.examples import (
    ArithmeticExample,
    DerivationExample,
    GodelExample,
    ProgramExample,
    RuleExample,
    StringExample,
    TNTExample,
)

ROMAN = {"I", "II", "III", "VII", "VIII", "IX", "XIII"}


def _is_prime(n: int) -> bool:
    return n >= 2 and all(n % d for d in range(2, int(n ** 0.5) + 1))


def _tortoise(n: int):
    """Return True when some prime p has p + n prime, searching p up to a limit; else None."""
    return True if any(_is_prime(p) and _is_prime(p + n) for p in range(2, 10_000)) else None


REFERENCE: Dict[str, Callable[..., Union[int, bool, None]]] = {
    "TWO-TO-THE-THREE-TO-THE": lambda n: 2 ** 3 ** n,
    "FACTORIAL": factorial,
    "MINUS": lambda m, n: max(m - n, 0),
    "QUOTIENT": lambda m, n: m // n if n else 0,
    "REMAINDER": lambda m, n: m % n if n else m,
    "PRIME?": _is_prime,
    "GOLDBACH?": lambda n: any(_is_prime(p) and _is_prime(n - p) for p in range(2, n + 1)),
    "PERFECT?": lambda n: n > 0 and sum(d for d in range(1, n) if n % d == 0) == n,
    "PRIME-BEYOND": lambda n: next(k for k in range(n + 1, 2 * n + 3) if _is_prime(k)),
    "TORTOISE-PAIR?": lambda m, n: _is_prime(m) and _is_prime(m + n),
    "TORTOISE?": _tortoise,
    "MIU-WELL-FORMED?": lambda n: n > 0 and set(str(n)) <= {"0", "1", "3"},
}
"""Plain Python for each procedure; None marks a search that finds nothing."""


def _of(kind):
    return [ex for ex in examples.all_examples() if isinstance(ex, kind)]


class CatalogueTests(unittest.TestCase):
    def test_every_system_has_examples(self):
        for name, get in examples.SYSTEMS.items():
            self.assertTrue(get(), name)

    def test_labels_are_unique_and_chapters_known(self):
        everything = examples.all_examples()
        labels = [ex.label for ex in everything]
        self.assertEqual(len(labels), len(set(labels)))
        for ex in everything:
            self.assertIn(ex.chapter, ROMAN, ex.label)

    def test_examples_are_frozen(self):
        ex = examples.miu_examples()[0]
        with self.assertRaises(AttributeError):
            ex.label = "changed"  # type: ignore[misc]

    def test_check_all_passes(self):
        results = examples.check_all()
        self.assertEqual(len(results), len(examples.all_examples()))
        for label, ok, detail in results:
            self.assertTrue(ok, f"{label}: {detail}")

    def test_check_all_takes_a_subset(self):
        chosen = examples.pq_examples()
        self.assertEqual([r[0] for r in examples.check_all(chosen)], [e.label for e in chosen])


class StringTests(unittest.TestCase):
    def test_miu_strings(self):
        for ex in _of(StringExample):
            if ex.system != examples.MIU:
                continue
            with self.subTest(ex.label):
                self.assertTrue(strings.is_well_formed(ex.text))
                if ex.status == examples.THEOREM:
                    self.assertIsNotNone(strings.derive(ex.text, max_steps=8, max_length=16))
                elif ex.status == examples.NON_THEOREM:
                    self.assertIsNotNone(strings.explain_unreachable(ex.text))
                elif ex.status == examples.AXIOM:
                    self.assertEqual(ex.text, strings.MIU_AXIOM)

    def test_pq_tq_c_strings(self):
        tests = {
            examples.PQ: (strings.pq_is_well_formed, strings.pq_is_theorem,
                          strings.pq_is_axiom),
            examples.TQ: (strings.tq_is_well_formed, strings.tq_is_theorem,
                          strings.tq_is_axiom),
            examples.C_TYPE: (strings.c_is_well_formed, strings.c_is_theorem, None),
        }
        for ex in _of(StringExample):
            if ex.system not in tests:
                continue
            formed, theorem, axiom = tests[ex.system]
            with self.subTest(ex.label):
                if ex.status == examples.ILL_FORMED:
                    self.assertFalse(formed(ex.text))
                    continue
                self.assertTrue(formed(ex.text))
                if ex.status == examples.AXIOM:
                    self.assertTrue(axiom(ex.text))
                    self.assertTrue(theorem(ex.text))
                else:
                    self.assertEqual(theorem(ex.text), ex.status == examples.THEOREM)

    def test_c_strings_count_composites(self):
        for ex in _of(StringExample):
            if ex.system == examples.C_TYPE:
                n = len(ex.text) - 1
                self.assertEqual(ex.status == examples.THEOREM, not _is_prime(n) and n > 1)

    def test_propositional_strings(self):
        for ex in _of(StringExample):
            if ex.system == examples.PROPCALC:
                with self.subTest(ex.label):
                    self.assertEqual(propcalc.is_well_formed(ex.text),
                                     ex.status == examples.WELL_FORMED)

    def test_rule_applications(self):
        rules = {examples.PQ: strings.pq_rule, examples.TQ: strings.tq_rule,
                 examples.C_TYPE: strings.c_rule}
        for ex in _of(RuleExample):
            with self.subTest(ex.label):
                if ex.system == examples.MIU:
                    made = {(s.string, s.rule) for s in strings.successors(ex.before)}
                    self.assertIn((ex.after, ex.rule), made)
                else:
                    self.assertEqual(rules[ex.system](ex.before), ex.after)


class DerivationTests(unittest.TestCase):
    def test_string_derivations(self):
        for ex in _of(DerivationExample):
            if ex.system in (examples.PROPCALC, examples.TNT):
                continue
            lines = ex.text.splitlines()
            with self.subTest(ex.label):
                self.assertEqual(lines[-1], ex.conclusion)
                if ex.system == examples.MIU:
                    self.assertTrue(all(v.ok for v in strings.check_derivation(lines)))
                elif ex.system == examples.PQ:
                    self.assertEqual(strings.pq_derivation(ex.conclusion), lines)
                else:
                    self.assertEqual(strings.tq_derivation(ex.conclusion), lines)

    def test_formal_derivations(self):
        for ex in _of(DerivationExample):
            if ex.system not in (examples.PROPCALC, examples.TNT):
                continue
            module = propcalc if ex.system == examples.PROPCALC else tnt
            with self.subTest(ex.label):
                if ex.refused_at:
                    with self.assertRaises(propcalc.DerivationError) as caught:
                        module.check_derivation(ex.text)
                    self.assertEqual(caught.exception.line, ex.refused_at)
                    continue
                checked = module.check_derivation(ex.text)
                self.assertEqual(checked.conclusion, module.parse(ex.conclusion))
                if module is propcalc:
                    self.assertTrue(propcalc.conclusion_is_tautology(checked))

    def test_every_tnt_axiom_line_names_its_number(self):
        for ex in _of(DerivationExample):
            if ex.system != examples.TNT or ex.refused_at:
                continue
            checked = tnt.check_derivation(ex.text)
            for step in checked.steps:
                if step.rule == "axiom":
                    self.assertIsNotNone(tnt.axiom_number(step.formula))


class TNTTests(unittest.TestCase):
    def test_kinds(self):
        for ex in _of(TNTExample):
            with self.subTest(ex.label):
                if ex.kind == examples.NUMERAL:
                    self.assertTrue(tnt.is_numeral(ex.text))
                elif ex.kind == examples.TERM:
                    self.assertTrue(tnt.is_term(ex.text))
                    self.assertFalse(tnt.is_numeral(ex.text))
                else:
                    self.assertTrue(tnt.is_well_formed(ex.text))
                    self.assertTrue(ex.description)

    def test_free_variables(self):
        for ex in _of(TNTExample):
            if ex.kind == examples.FORMULA:
                with self.subTest(ex.label):
                    self.assertEqual(tnt.free_variables(ex.text), frozenset(ex.free))

    def test_sentences_get_their_truth_value(self):
        for ex in _of(TNTExample):
            if ex.kind != examples.FORMULA or ex.free:
                continue
            with self.subTest(ex.label):
                self.assertIsNotNone(ex.truth)
                result = tnt.evaluate(ex.text, max_bound=ex.bound)
                if ex.decided:
                    self.assertEqual(result, ex.truth)
                else:
                    self.assertIn(result, (None, ex.truth))

    def test_axioms(self):
        numbers = sorted(ex.axiom for ex in _of(TNTExample) if ex.axiom is not None)
        self.assertEqual(numbers, [1, 2, 3, 4, 5])
        for ex in _of(TNTExample):
            if ex.axiom is not None:
                self.assertEqual(tnt.axiom_number(ex.text), ex.axiom)


class GodelTests(unittest.TestCase):
    def test_codons_round_trip(self):
        for ex in _of(GodelExample):
            with self.subTest(ex.label):
                if ex.system == examples.TNT:
                    self.assertEqual(godel.encode(ex.text), ex.number)
                    self.assertEqual(godel.decode(ex.number), ex.text)
                else:
                    self.assertEqual(godel.miu_number(ex.text), ex.number)
                    self.assertEqual(godel.miu_string(ex.number), ex.text)

    def test_arithmetic_derivations(self):
        for ex in _of(ArithmeticExample):
            words = ex.text.splitlines()
            self.assertEqual(tuple(godel.miu_number(w) for w in words), ex.numbers)
            self.assertTrue(all(v.ok for v in strings.check_derivation(words)))
            for before, after, rule in zip(ex.numbers, ex.numbers[1:], ex.rules):
                made = {(s.number, s.rule) for s in godel.arithmetic_successors(before)}
                self.assertIn((after, rule), made)


class ProgramTests(unittest.TestCase):
    def test_programs_parse_in_their_language(self):
        for ex in _of(ProgramExample):
            with self.subTest(ex.label):
                program = bloop.parse(ex.text, language=ex.language)
                for call in ex.calls:
                    self.assertIn(call.procedure, [p.name for p in program.procedures])

    def test_expected_values_match_python(self):
        for ex in _of(ProgramExample):
            for call in ex.calls:
                with self.subTest(f"{call.procedure} {call.args}"):
                    self.assertEqual(REFERENCE[call.procedure](*call.args), call.expected)

    def test_programs_return_the_expected_values(self):
        for ex in _of(ProgramExample):
            program = bloop.parse(ex.text, language=ex.language)
            for call in ex.calls:
                with self.subTest(f"{call.procedure} {call.args}"):
                    if call.expected is None:
                        with self.assertRaises(bloop.StepLimit):
                            bloop.run(program, call.procedure, call.args,
                                      max_steps=ex.max_steps)
                    else:
                        got = bloop.run(program, call.procedure, call.args,
                                        max_steps=ex.max_steps)
                        self.assertEqual(got, call.expected)

    def test_helpers_agree_with_python_on_a_range(self):
        source = next(ex for ex in _of(ProgramExample) if "PRIME?" in ex.text).text
        program = bloop.parse(source)
        for m in range(0, 30):
            for n in range(0, 8):
                for name in ("MINUS", "QUOTIENT", "REMAINDER"):
                    self.assertEqual(bloop.run(program, name, [m, n]),
                                     REFERENCE[name](m, n), (name, m, n))
            self.assertEqual(bloop.run(program, "PRIME?", [m]), _is_prime(m), m)

    def test_bloop_programs_have_a_loop_bound(self):
        for ex in _of(ProgramExample):
            if ex.language != bloop.BLOOP:
                continue
            program = bloop.parse(ex.text)
            call = ex.calls[0]
            result = bloop.loop_bound(program, call.procedure, list(call.args))
            if result.bound is None:
                self.assertTrue(result.reason, ex.label)
                continue
            passes = bloop.execute(program, call.procedure, call.args).iterations
            self.assertGreaterEqual(result.bound, passes, ex.label)


if __name__ == "__main__":
    unittest.main()
