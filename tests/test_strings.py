"""Tests for the MIU, pq, tq and C systems."""
import unittest

from geb_systems import strings as g


class MiuWellFormedTest(unittest.TestCase):
    def test_accepts_letters_m_i_u(self):
        for s in ["MI", "MU", "UMIIIMU", "I"]:
            self.assertTrue(g.is_well_formed(s), s)

    def test_rejects_other_letters_and_empty(self):
        for s in ["", "MX", "mi", "M I", "MIp"]:
            self.assertFalse(g.is_well_formed(s), repr(s))

    def test_grammar_is_exposed_as_string(self):
        self.assertIsInstance(g.MIU_GRAMMAR, str)
        self.assertIn("start", g.MIU_GRAMMAR)


class MiuSuccessorsTest(unittest.TestCase):
    def pairs(self, s):
        return [(x.string, x.rule, x.position) for x in g.successors(s)]

    def test_rule_one_adds_u_after_final_i(self):
        self.assertIn(("MIU", 1, 1), self.pairs("MI"))
        self.assertNotIn(1, [r for _, r, _ in self.pairs("MU")])

    def test_rule_two_doubles_after_m(self):
        self.assertIn(("MIUIU", 2, 0), self.pairs("MIU"))
        self.assertIn(("MUU", 2, 0), self.pairs("MU"))
        self.assertIn(("M", 2, 0), self.pairs("M"))
        self.assertNotIn(2, [r for _, r, _ in self.pairs("IM")])

    def test_rule_three_replaces_each_iii_with_u(self):
        self.assertEqual(
            [p for p in self.pairs("MIIIII") if p[1] == 3],
            [("MUII", 3, 1), ("MIUI", 3, 2), ("MIIU", 3, 3)],
        )

    def test_rule_three_needs_three_adjacent_i(self):
        self.assertEqual([p for p in self.pairs("IIMII") if p[1] == 3], [])

    def test_rule_four_drops_each_uu(self):
        self.assertEqual(
            [p for p in self.pairs("MUUUU") if p[1] == 4],
            [("MUU", 4, 1), ("MUU", 4, 2), ("MUU", 4, 3)],
        )

    def test_ill_formed_raises(self):
        with self.assertRaises(ValueError):
            g.successors("MX")

    def test_book_examples(self):
        self.assertIn(("UMUMU", 3, 2), self.pairs("UMIIIMU"))
        self.assertIn(("MUMUM", 2, 0), self.pairs("MUM"))


class MiuDerivationCheckTest(unittest.TestCase):
    BOOK = ["MI", "MII", "MIIII", "MIIIIU", "MUIU", "MUIUUIU", "MUIIU"]

    def test_book_derivation_is_valid(self):
        res = g.check_derivation(self.BOOK)
        self.assertTrue(all(r.ok for r in res))
        self.assertEqual([r.rule for r in res], [0, 2, 2, 1, 3, 2, 4])
        self.assertEqual([r.source for r in res], [None, 0, 1, 2, 3, 4, 5])

    def test_position_is_reported(self):
        res = g.check_derivation(["MI", "MII", "MIIII", "MIIIIU", "MUIU"])
        self.assertEqual(res[4].position, 1)

    def test_unjustified_line_has_error(self):
        res = g.check_derivation(["MI", "MU"])
        self.assertTrue(res[0].ok)
        self.assertFalse(res[1].ok)
        self.assertIsNone(res[1].rule)
        self.assertIn("no rule", res[1].error)

    def test_line_must_follow_from_an_earlier_line_not_a_later_one(self):
        res = g.check_derivation(["MI", "MIUIU", "MIU"])
        self.assertFalse(res[1].ok)
        self.assertTrue(res[2].ok)

    def test_ill_formed_line_has_error(self):
        res = g.check_derivation(["MI", "MX"])
        self.assertEqual(res[1].error, "not well-formed")

    def test_axiom_may_open_with_no_source(self):
        res = g.check_derivation(["MI"])
        self.assertEqual((res[0].rule, res[0].source), (0, None))

    def test_ill_formed_earlier_line_is_skipped(self):
        res = g.check_derivation(["MI", "XX", "MII"])
        self.assertFalse(res[1].ok)
        self.assertEqual(res[2].source, 0)


class MiuDeriveTest(unittest.TestCase):
    def test_finds_short_theorem(self):
        d = g.derive("MIU")
        self.assertEqual([s.string for s in d], ["MI", "MIU"])
        self.assertEqual(d[0].rule, 0)

    def test_derivation_passes_the_checker(self):
        d = g.derive("MUIIU", max_steps=6)
        self.assertIsNotNone(d)
        self.assertLessEqual(len(d), 7)
        self.assertTrue(all(r.ok for r in g.check_derivation([s.string for s in d])))

    def test_axiom_target(self):
        self.assertEqual([s.string for s in g.derive("MI")], ["MI"])

    def test_mu_is_not_found(self):
        self.assertIsNone(g.derive("MU", max_steps=8, max_length=12))

    def test_step_limit_applies(self):
        self.assertIsNone(g.derive("MIUIU", max_steps=1))
        self.assertIsNotNone(g.derive("MIUIU", max_steps=2))

    def test_length_limit_applies(self):
        self.assertIsNone(g.derive("MIIII", max_length=4))
        self.assertIsNotNone(g.derive("MIIII", max_length=5))

    def test_ill_formed_target(self):
        self.assertIsNone(g.derive("MX"))


class MiuInvariantTest(unittest.TestCase):
    def test_count_modulo_three(self):
        self.assertEqual(g.i_count_invariant("MI"), 1)
        self.assertEqual(g.i_count_invariant("MIIII"), 1)
        self.assertEqual(g.i_count_invariant("MIII"), 0)
        self.assertEqual(g.i_count_invariant("MU"), 0)

    def test_invariant_holds_on_every_reachable_string(self):
        seen = {"MI"}
        frontier = ["MI"]
        for _ in range(6):
            nxt = []
            for s in frontier:
                for step in g.successors(s):
                    if len(step.string) <= 14 and step.string not in seen:
                        seen.add(step.string)
                        nxt.append(step.string)
            frontier = nxt
        self.assertGreater(len(seen), 20)
        self.assertTrue(all(g.i_count_invariant(s) != 0 for s in seen))

    def test_explains_mu(self):
        text = g.explain_unreachable("MU")
        self.assertIn("multiple of 3", text)
        self.assertIn("rule 3", text)

    def test_explains_missing_initial_m(self):
        self.assertIn("begins with M", g.explain_unreachable("IM"))

    def test_no_explanation_for_theorem(self):
        self.assertIsNone(g.explain_unreachable("MIU"))

    def test_ill_formed_explanation(self):
        self.assertIn("not a well-formed", g.explain_unreachable("MX"))


class PqTest(unittest.TestCase):
    def test_well_formed(self):
        self.assertTrue(g.pq_is_well_formed("--p---q-----"))
        for s in ["", "p-q-", "-p-q", "-pq-", "-q-p-", "--p-q-p-", "-p-q-x"]:
            self.assertFalse(g.pq_is_well_formed(s), s)

    def test_grammar_string(self):
        self.assertIn('"p"', g.PQ_GRAMMAR)

    def test_axiom(self):
        self.assertTrue(g.pq_is_axiom("-p-q--"))
        self.assertTrue(g.pq_is_axiom("---p-q----"))
        self.assertFalse(g.pq_is_axiom("-p-q-"))
        self.assertFalse(g.pq_is_axiom("-p--q---"))

    def test_rule(self):
        self.assertEqual(g.pq_rule("-p-q--"), "-p--q---")
        self.assertIsNone(g.pq_rule("-p-q"))

    def test_theorem_by_counts(self):
        self.assertTrue(g.pq_is_theorem("--p---q-----"))
        self.assertFalse(g.pq_is_theorem("--p--q-----"))
        self.assertFalse(g.pq_is_theorem("--p---"))

    def test_derivation_runs_from_axiom_by_rule(self):
        d = g.pq_derivation("--p---q-----")
        self.assertEqual(d, ["--p-q---", "--p--q----", "--p---q-----"])
        self.assertTrue(g.pq_is_axiom(d[0]))
        for a, b in zip(d, d[1:]):
            self.assertEqual(g.pq_rule(a), b)

    def test_derivation_of_axiom_is_single_line(self):
        self.assertEqual(g.pq_derivation("-p-q--"), ["-p-q--"])

    def test_derivation_of_nontheorem_is_none(self):
        self.assertIsNone(g.pq_derivation("--p--q-----"))

    def test_every_derived_string_is_a_theorem(self):
        for x in range(1, 5):
            for y in range(1, 5):
                s = "-" * x + "p" + "-" * y + "q" + "-" * (x + y)
                self.assertEqual(len(g.pq_derivation(s)), y)

    def test_interpretation(self):
        self.assertEqual(g.pq_interpretation("--p---q-----"), "2 plus 3 equals 5")
        self.assertEqual(g.pq_interpretation("-p-q-"), "1 plus 1 equals 1")
        with self.assertRaises(ValueError):
            g.pq_interpretation("-p-")


class TqTest(unittest.TestCase):
    def test_well_formed(self):
        self.assertTrue(g.tq_is_well_formed("--t---q------"))
        self.assertFalse(g.tq_is_well_formed("--p---q------"))
        self.assertFalse(g.tq_is_well_formed("t-q-"))

    def test_axiom(self):
        self.assertTrue(g.tq_is_axiom("--t-q--"))
        self.assertFalse(g.tq_is_axiom("--t-q---"))
        self.assertFalse(g.tq_is_axiom("--t--q--"))

    def test_rule_appends_x_to_z(self):
        self.assertEqual(g.tq_rule("--t-q--"), "--t--q----")
        self.assertEqual(g.tq_rule("--t--q----"), "--t---q------")
        self.assertIsNone(g.tq_rule("--t-"))

    def test_theorem_by_counts(self):
        self.assertTrue(g.tq_is_theorem("--t---q------"))
        self.assertFalse(g.tq_is_theorem("--t--q---"))
        self.assertFalse(g.tq_is_theorem("--t---q-----"))

    def test_book_derivation(self):
        self.assertEqual(
            g.tq_derivation("--t---q------"),
            ["--t-q--", "--t--q----", "--t---q------"],
        )

    def test_derivation_none_for_nontheorem(self):
        self.assertIsNone(g.tq_derivation("--t--q---"))

    def test_derivation_steps_follow_the_rule(self):
        for x in range(1, 5):
            for y in range(1, 5):
                s = "-" * x + "t" + "-" * y + "q" + "-" * (x * y)
                d = g.tq_derivation(s)
                self.assertEqual(len(d), y)
                self.assertEqual(d[-1], s)
                for a, b in zip(d, d[1:]):
                    self.assertEqual(g.tq_rule(a), b)

    def test_interpretation(self):
        self.assertEqual(g.tq_interpretation("--t---q------"), "2 times 3 equals 6")
        with self.assertRaises(ValueError):
            g.tq_interpretation("--t---")


class CompositeTest(unittest.TestCase):
    def test_well_formed(self):
        self.assertTrue(g.c_is_well_formed("C----"))
        for s in ["C", "----", "Cp-", "C--q"]:
            self.assertFalse(g.c_is_well_formed(s), s)

    def test_rule_needs_both_factors_above_one(self):
        self.assertEqual(g.c_rule("--t--q----"), "C----")
        self.assertEqual(g.c_rule("--t---q------"), "C------")
        self.assertIsNone(g.c_rule("-t---q---"))
        self.assertIsNone(g.c_rule("---t-q---"))
        self.assertIsNone(g.c_rule("--t--q-----"))  # not a tq theorem
        self.assertIsNone(g.c_rule("not a string"))

    def test_theorems_are_composite_counts(self):
        composite = {4, 6, 8, 9, 10, 12, 14, 15}
        for n in range(1, 16):
            self.assertEqual(g.c_is_theorem("C" + "-" * n), n in composite, n)
        self.assertFalse(g.c_is_theorem("----"))

    def test_derivation_ends_in_theorem_by_the_rule(self):
        for n in [4, 6, 9, 15]:
            s = "C" + "-" * n
            d = g.c_derivation(s)
            self.assertEqual(d[-1], s)
            self.assertEqual(g.c_rule(d[-2]), s)
            self.assertTrue(g.tq_is_axiom(d[0]))
            for a, b in zip(d[:-2], d[1:-1]):
                self.assertEqual(g.tq_rule(a), b)

    def test_derivation_none_for_prime(self):
        for n in [1, 2, 3, 5, 7, 11, 13]:
            self.assertIsNone(g.c_derivation("C" + "-" * n))


if __name__ == "__main__":
    unittest.main()
