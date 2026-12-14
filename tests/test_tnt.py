"""Tests for Typographical Number Theory (chapters VIII and IX)."""

import unittest

from geb_systems import tnt
from geb_systems.propcalc import DerivationError, NotWellFormed, RuleError

# The book's derivation of 1+1=2, with its own justifications.
ONE_PLUS_ONE = """
(1) ∀a:∀b:(a+Sb)=S(a+b)    axiom 3
(2) ∀b:(S0+Sb)=S(S0+b)     specification (S0 for a)
(3) (S0+S0)=S(S0+0)        specification (0 for b)
(4) ∀a:(a+0)=a             axiom 2
(5) (S0+0)=S0              specification (S0 for a)
(6) S(S0+0)=SS0            add S
(7) (S0+S0)=SS0            transitivity (lines 3,6)
"""

# The book's derivation of 1·1=1.
ONE_TIMES_ONE = """
∀a:∀b:(a·Sb)=((a·b)+a)        axiom 5
∀b:(S0·Sb)=((S0·b)+S0)        specification
(S0·S0)=((S0·0)+S0)           specification
∀a:∀b:(a+Sb)=S(a+b)           axiom 3
∀b:((S0·0)+Sb)=S((S0·0)+b)    specification
((S0·0)+S0)=S((S0·0)+0)       specification
∀a:(a+0)=a                    axiom 2
((S0·0)+0)=(S0·0)             specification
∀a:(a·0)=0                    axiom 4
(S0·0)=0                      specification
((S0·0)+0)=0                  transitivity
S((S0·0)+0)=S0                add S
((S0·0)+S0)=S0                transitivity
(S0·S0)=S0                    transitivity
"""

# The book's proof that 0+b=b for every b: the fantasy, then induction.
ZERO_PLUS = """
(1)  ∀a:∀b:(a+Sb)=S(a+b)        axiom 3
(2)  ∀b:(0+Sb)=S(0+b)           specification
(3)  (0+Sb)=S(0+b)              specification
(4)  [                          push
(5)    (0+b)=b                  premise
(6)    S(0+b)=Sb                add S
(7)    (0+Sb)=S(0+b)            carry over line 3
(8)    (0+Sb)=Sb                transitivity
(9)  ]                          pop
(10) <(0+b)=b⊃(0+Sb)=Sb>        fantasy rule
(11) ∀b:<(0+b)=b⊃(0+Sb)=Sb>     generalization
(12) ∀a:(a+0)=a                 axiom 2
(13) (0+0)=0                    specification
(14) ∀b:(0+b)=b                 induction (lines 11,13)
"""

# The first 28 lines of the book's long derivation: S slides across a sum.
S_SLIDES = """
(1)  ∀a:∀b:(a+Sb)=S(a+b)                    axiom 3
(2)  ∀b:(d+Sb)=S(d+b)                       specification
(3)  (d+SSc)=S(d+Sc)                        specification
(4)  ∀b:(Sd+Sb)=S(Sd+b)                     specification (line 1)
(5)  (Sd+Sc)=S(Sd+c)                        specification
(6)  S(Sd+c)=(Sd+Sc)                        symmetry
(7)  [                                      push
(8)    ∀d:(d+Sc)=(Sd+c)                     premise
(9)    (d+Sc)=(Sd+c)                        specification
(10)   S(d+Sc)=S(Sd+c)                      add S
(11)   (d+SSc)=S(d+Sc)                      carry over 3
(12)   (d+SSc)=S(Sd+c)                      transitivity
(13)   S(Sd+c)=(Sd+Sc)                      carry over 6
(14)   (d+SSc)=(Sd+Sc)                      transitivity
(15)   ∀d:(d+SSc)=(Sd+Sc)                   generalization
(16) ]                                      pop
(17) <∀d:(d+Sc)=(Sd+c)⊃∀d:(d+SSc)=(Sd+Sc)>  fantasy rule
(18) ∀c:<∀d:(d+Sc)=(Sd+c)⊃∀d:(d+SSc)=(Sd+Sc)>  generalization
(19) (d+S0)=S(d+0)                          specification (line 2)
(20) ∀a:(a+0)=a                             axiom 2
(21) (d+0)=d                                specification
(22) S(d+0)=Sd                              add S
(23) (d+S0)=Sd                              transitivity (lines 19,22)
(24) (Sd+0)=Sd                              specification (line 20)
(25) Sd=(Sd+0)                              symmetry
(26) (d+S0)=(Sd+0)                          transitivity (lines 23,25)
(27) ∀d:(d+S0)=(Sd+0)                       generalization
(28) ∀c:∀d:(d+Sc)=(Sd+c)                    induction (lines 18,27)
"""


def strip_justifications(text: str) -> str:
    return "\n".join(line.split("  ")[0] for line in text.splitlines())


class TestFormation(unittest.TestCase):
    WELL_FORMED = [
        "0=0", "S0=0", "a=b", "a'''=b''", "(SS0+SS0)=SSSS0", "S(b+c)=((c·d)·e)",
        "~S0=0", "~∃b:(b+b)=S0", "~<0=0⊃S0=0>", "~b=S0",
        "<0=0∧~0=0>", "<b=b∨~∃c:c=b>", "<S0=0⊃∀c:~∃b:(b+b)=c>",
        "∀b:<b=b∨~∃c:c=b>", "∀c:~∃b:(b+b)=c", "~∃c:Sc=d",
        "∃c:<∀b:b=b∧~c=c>", "<∀a:a=a∧∀a:Sa=Sa>",
    ]
    ILL_FORMED = [
        "", "0", "S0", "a", "(a+b)", "=0", "a=b=c", "(a+b+c)=0", "f=0", "A=0",
        "0=0∧0=0", "<0=0>", "<0=0∧0=0", "~", "∀a~a=0", "∀:a=a", "∀S0:0=0",
        "(a.b)=0", "Sa=", "~~", "a=0⊃b=0",
    ]

    def test_well_formed_strings(self):
        for text in self.WELL_FORMED:
            with self.subTest(text=text):
                self.assertTrue(tnt.is_well_formed(text))

    def test_ill_formed_strings(self):
        for text in self.ILL_FORMED:
            with self.subTest(text=text):
                self.assertFalse(tnt.is_well_formed(text))

    def test_quantifier_must_bind_a_free_variable(self):
        self.assertFalse(tnt.is_well_formed("∀a:0=0"))
        self.assertFalse(tnt.is_well_formed("∃b:a=a"))
        with self.assertRaisesRegex(NotWellFormed, "already quantified"):
            tnt.parse("∀a:∀a:a=a")
        with self.assertRaisesRegex(NotWellFormed, "already quantified"):
            tnt.parse("∃b:~∃b:b=0")

    def test_compound_halves_may_not_clash(self):
        with self.assertRaisesRegex(NotWellFormed, "free in one half"):
            tnt.parse("<a=0∧∀a:a=a>")
        self.assertFalse(tnt.is_well_formed("<∃b:b=0⊃b=S0>"))
        self.assertFalse(tnt.is_well_formed("∀b:<b=0∨∃b:b=0>"))

    def test_ascii_aliases_print_as_unicode(self):
        f = tnt.parse("Aa:Eb:<(a*b)=S0 -> ~a=0>")
        self.assertEqual(str(f), "∀a:∃b:<(a·b)=S0⊃~a=0>")
        self.assertEqual(str(tnt.parse("<0=0 & 0=0>")), "<0=0∧0=0>")
        self.assertEqual(str(tnt.parse("<0=0|0=0>")), "<0=0∨0=0>")
        self.assertEqual(tnt.parse("∀a:~Sa=0"), tnt.parse("Aa:~Sa=0"))

    def test_terms_and_numerals(self):
        for text in ["0", "b", "SSa'", "(S0·(SS0+c))", "S(Sa·(Sb·Sc))"]:
            with self.subTest(text=text):
                self.assertTrue(tnt.is_term(text))
        for text in ["", "S", "a=a", "(a+b", "Sf"]:
            with self.subTest(text=text):
                self.assertFalse(tnt.is_term(text))
        for text in ["0", "S0", "SSSSS0"]:
            self.assertTrue(tnt.is_numeral(text))
        for text in ["Sa", "(S0+S0)", "S", "0=0"]:
            self.assertFalse(tnt.is_numeral(text))
        self.assertEqual(str(tnt.numeral(3)), "SSS0")
        self.assertEqual(str(tnt.numeral(0)), "0")
        with self.assertRaises(ValueError):
            tnt.numeral(-1)

    def test_free_variables_and_sentences(self):
        self.assertEqual(tnt.free_variables("S(b+c)=((c·d)·e)"), {"b", "c", "d", "e"})
        self.assertEqual(tnt.free_variables("∀c:~∃b:(b+b)=c"), set())
        self.assertEqual(tnt.free_variables("~∃c:Sc=d"), {"d"})
        self.assertEqual(tnt.quantified_variables("~∃c:Sc=d"), {"c"})
        for text in ["~c=c", "b=b", "<∀b:b=b∧~c=c>"]:
            self.assertTrue(tnt.is_open(text))
            self.assertFalse(tnt.is_closed(text))
        for text in ["S0=0", "~∀d:d=0", "∃c:<∀b:b=b∧~c=c>"]:
            self.assertTrue(tnt.is_closed(text))
            self.assertFalse(tnt.is_open(text))

    def test_axioms(self):
        self.assertEqual(len(tnt.AXIOMS), 5)
        for text in tnt.AXIOM_STRINGS:
            self.assertTrue(tnt.is_closed(text))
        self.assertEqual(str(tnt.AXIOMS[2]), "∀a:∀b:(a+Sb)=S(a+b)")
        self.assertEqual(tnt.axiom_number("∀a:∀b:(a·Sb)=((a·b)+a)"), 5)
        self.assertEqual(tnt.axiom_number("Aa:(a*0)=0"), 4)
        self.assertIsNone(tnt.axiom_number("∀a:a=a"))


class TestRules(unittest.TestCase):
    def test_specification(self):
        self.assertEqual(str(tnt.specification("∀a:~Sa=0", "0")), "~S0=0")
        self.assertEqual(str(tnt.specification("∀a:~Sa=0", "S(c+SS0)")), "~SS(c+SS0)=0")
        self.assertEqual(str(tnt.specification("∀a:∀b:(a+Sb)=S(a+b)", "S0")),
                         "∀b:(S0+Sb)=S(S0+b)")
        with self.assertRaisesRegex(RuleError, "quantified"):
            tnt.specification("∀a:∃b:b=Sa", "Sb")
        with self.assertRaisesRegex(RuleError, "universal"):
            tnt.specification("~Sa=0", "0")

    def test_generalization(self):
        self.assertEqual(str(tnt.generalization("~S(c+SS0)=0", "c")), "∀c:~S(c+SS0)=0")
        with self.assertRaisesRegex(RuleError, "not free"):
            tnt.generalization("0=0", "a")
        with self.assertRaisesRegex(RuleError, "fantasy premise"):
            tnt.generalization("a=0", "a", fantasy_premises=["a=0"])
        self.assertEqual(str(tnt.generalization("Sb=Sb", "b", fantasy_premises=["a=0"])),
                         "∀b:Sb=Sb")

    def test_interchange_both_ways(self):
        self.assertEqual(str(tnt.interchange("∀a:~Sa=0")), "~∃a:Sa=0")
        self.assertEqual(str(tnt.interchange("~∃a:Sa=0", reverse=True)), "∀a:~Sa=0")
        self.assertEqual(str(tnt.interchange("<0=0∧∀a:~Sa=0>", path=(1,))),
                         "<0=0∧~∃a:Sa=0>")
        with self.assertRaises(RuleError):
            tnt.interchange("∀a:Sa=Sa")
        with self.assertRaises(RuleError):
            tnt.interchange("∀a:~Sa=0", reverse=True)

    def test_existence(self):
        self.assertEqual(str(tnt.existence("∀a:~Sa=0", "0", "b")), "∃b:∀a:~Sa=b")
        self.assertEqual(str(tnt.existence("(S0+S0)=SS0", "S0", "b")), "∃b:(b+b)=Sb")
        self.assertEqual(str(tnt.existence("(S0+S0)=SS0", "S0", "b", occurrences=[1])),
                         "∃b:(S0+b)=SS0")
        self.assertEqual(str(tnt.existence("Sa=Sa", "Sa", "b")), "∃b:b=b")
        with self.assertRaisesRegex(RuleError, "already occurs"):
            tnt.existence("Sa=Sa", "Sa", "a")
        with self.assertRaisesRegex(RuleError, "quantified"):
            tnt.existence("∀a:(a+0)=a", "a", "b")
        with self.assertRaisesRegex(RuleError, "does not appear"):
            tnt.existence("0=0", "S0", "b")
        with self.assertRaises(RuleError):
            tnt.existence("(S0+S0)=SS0", "S0", "b", occurrences=[5])

    def test_equality_and_successorship(self):
        self.assertEqual(str(tnt.symmetry("(S0+0)=S0")), "S0=(S0+0)")
        self.assertEqual(str(tnt.transitivity("a=(b+0)", "(b+0)=b")), "a=b")
        with self.assertRaisesRegex(RuleError, "middle"):
            tnt.transitivity("a=b", "c=d")
        self.assertEqual(str(tnt.add_s("(S0+0)=S0")), "S(S0+0)=SS0")
        self.assertEqual(str(tnt.drop_s("S(S0+0)=SS0")), "(S0+0)=S0")
        with self.assertRaises(RuleError):
            tnt.drop_s("(S0+0)=S0")
        with self.assertRaises(RuleError):
            tnt.symmetry("~0=S0")

    def test_induction(self):
        step = "∀b:<(0+b)=b⊃(0+Sb)=Sb>"
        self.assertEqual(str(tnt.induction(step, "(0+0)=0")), "∀b:(0+b)=b")
        with self.assertRaisesRegex(RuleError, "with 0"):
            tnt.induction(step, "(0+S0)=S0")
        with self.assertRaisesRegex(RuleError, "with Sb"):
            tnt.induction("∀b:<(0+b)=b⊃(0+SSb)=SSb>", "(0+0)=0")
        self.assertEqual(tuple(map(str, tnt.induction_premises("∀b:(0+b)=b"))),
                         (step, "(0+0)=0"))

    def test_propositional_rules_over_tnt(self):
        self.assertEqual(str(tnt.joining("0=0", "~S0=0")), "<0=0∧~S0=0>")
        with self.assertRaisesRegex(RuleError, "not well-formed"):
            tnt.joining("a=0", "∀a:~Sa=0")
        with self.assertRaisesRegex(RuleError, "not well-formed"):
            tnt.fantasy_rule("a=0", "∀a:a=a")
        self.assertEqual(str(tnt.double_tilde("∀a:~Sa=0", path=(0,), insert=True)),
                         "∀a:~~~Sa=0")
        self.assertEqual(str(tnt.contrapositive("<a=0⊃Sa=S0>")), "<~Sa=S0⊃~a=0>")
        self.assertEqual(str(tnt.detachment("0=0", "<0=0⊃∀a:~Sa=0>")), "∀a:~Sa=0")
        self.assertEqual(str(tnt.switcheroo("<0=0∨S0=0>")), "<~0=0⊃S0=0>")
        self.assertEqual(str(tnt.de_morgan("<~0=0∧~S0=0>")), "~<0=0∨S0=0>")
        self.assertEqual(tuple(map(str, tnt.separation("<0=0∧~S0=0>"))), ("0=0", "~S0=0"))
        self.assertEqual(str(tnt.carry_over("0=0")), "0=0")


class TestDerivations(unittest.TestCase):
    def rules(self, text):
        return [(s.rule, s.uses) for s in tnt.check_derivation(text).steps]

    def test_one_plus_one(self):
        checked = tnt.check_derivation(ONE_PLUS_ONE)
        self.assertEqual([(s.rule, s.uses) for s in checked.steps], [
            ("axiom", ()), ("specification", (2,)), ("specification", (3,)),
            ("axiom", ()), ("specification", (5,)), ("add S", (6,)),
            ("transitivity", (4, 7)),
        ])
        self.assertEqual(str(checked.conclusion), "(S0+S0)=SS0")

    def test_justifications_are_optional(self):
        bare = tnt.check_derivation(strip_justifications(ONE_PLUS_ONE))
        self.assertEqual([s.rule for s in bare.steps],
                         [s.rule for s in tnt.check_derivation(ONE_PLUS_ONE).steps])

    def test_one_times_one(self):
        self.assertEqual(str(tnt.check_derivation(ONE_TIMES_ONE).conclusion), "(S0·S0)=S0")

    def test_induction_derivation(self):
        checked = tnt.check_derivation(ZERO_PLUS)
        last = checked.steps[-1]
        self.assertEqual((last.rule, last.uses), ("induction", (12, 14)))
        self.assertEqual(str(checked.conclusion), "∀b:(0+b)=b")
        rules = [s.rule for s in checked.steps]
        self.assertIn("carry-over", rules)
        self.assertIn("fantasy rule", rules)

    def test_long_derivation_with_nested_quantifiers(self):
        checked = tnt.check_derivation(S_SLIDES)
        self.assertEqual(str(checked.conclusion), "∀c:∀d:(d+Sc)=(Sd+c)")
        self.assertEqual(checked.steps[-1].rule, "induction")

    def test_wrong_axiom_number(self):
        with self.assertRaisesRegex(DerivationError, "axiom 2, not axiom 1") as ctx:
            tnt.check_derivation("∀a:(a+0)=a    axiom 1")
        self.assertEqual(ctx.exception.line, 1)
        with self.assertRaisesRegex(DerivationError, "not an axiom"):
            tnt.check_derivation("∀a:a=a    axiom 1")

    def test_generalization_restricted_in_fantasy(self):
        text = "[\n  a=0\n  ∀a:a=0    generalization\n]"
        with self.assertRaisesRegex(DerivationError, "free in the premise") as ctx:
            tnt.check_derivation(text)
        self.assertEqual(ctx.exception.line, 3)
        nested = "[\n a=0\n [\n  Sb=Sb\n  a=0  carry over\n  ∀a:a=0  generalization\n ]\n]"
        with self.assertRaisesRegex(DerivationError, "free in the premise"):
            tnt.check_derivation(nested)

    def test_specification_restricted(self):
        text = "∀a:∀b:(a+Sb)=S(a+b)  axiom 3\n∀b:(b+Sb)=S(b+b)  specification"
        with self.assertRaisesRegex(DerivationError, "quantified") as ctx:
            tnt.check_derivation(text)
        self.assertEqual(ctx.exception.line, 2)

    def test_quantifier_rules_in_derivations(self):
        text = """
        ∀a:~Sa=0        axiom 1
        ~∃a:Sa=0        interchange
        ∀a:~Sa=0        interchange
        ∃b:∀a:~Sa=b     existence
        ~S0=0           specification
        ∀a:~~~Sa=0      double-tilde
        """
        self.assertEqual([s.rule for s in tnt.check_derivation(text).steps], [
            "axiom", "interchange", "interchange", "existence", "specification",
            "double-tilde"])
        with self.assertRaises(DerivationError):
            tnt.check_derivation("∀a:~Sa=0  axiom 1\n∃a:∀a:~Sa=a  existence")
        reused = "∀a:(a+0)=a  axiom 2\n(a+0)=a  specification\n∃a:(a+0)=a  existence"
        with self.assertRaises(DerivationError) as ctx:
            tnt.check_derivation(reused)
        self.assertEqual(ctx.exception.line, 3)
        captured = "∀a:(a+0)=a  axiom 2\n∃b:∀a:(b+0)=a  existence"
        with self.assertRaises(DerivationError) as ctx:
            tnt.check_derivation(captured)
        self.assertEqual(ctx.exception.line, 2)

    def test_equality_rules_in_derivations(self):
        text = """
        ∀a:(a+0)=a      axiom 2
        (S0+0)=S0       specification
        S0=(S0+0)       symmetry
        SS0=S(S0+0)     add S
        S0=(S0+0)       drop S
        """
        self.assertEqual([s.rule for s in tnt.check_derivation(text).steps], [
            "axiom", "specification", "symmetry", "add S", "drop S"])
        with self.assertRaises(DerivationError):
            tnt.check_derivation("∀a:(a+0)=a  axiom 2\n(S0+0)=S0\nS0=0  drop S")

    def test_propositional_rules_in_derivations(self):
        text = """
        (1)  ∀a:(a+0)=a                axiom 2
        (2)  (0+0)=0                   specification
        (3)  ∀a:~Sa=0                  axiom 1
        (4)  ~S0=0                     specification
        (5)  <(0+0)=0∧~S0=0>           joining
        (6)  ~S0=0                     separation
        (7)  [
        (8)    (0+0)=0                 premise
        (9)    ~S0=0                   carry over
        (10) ]
        (11) <(0+0)=0⊃~S0=0>           fantasy rule
        (12) ~S0=0                     detachment
        (13) <~~S0=0⊃~(0+0)=0>         contrapositive
        (14) <~S0=0∨~(0+0)=0>          switcheroo
        (15) <~~(0+0)=0∧~S0=0>         double-tilde
        (16) ~<~(0+0)=0∨S0=0>          De Morgan
        """
        steps = tnt.check_derivation(text).steps
        by_line = {s.line: (s.rule, s.uses) for s in steps}
        self.assertEqual(by_line[13], ("detachment", (3, 12)))
        self.assertEqual([s.rule for s in steps if s.kind == "formula"], [
            "axiom", "specification", "axiom", "specification", "joining", "separation",
            "premise", "carry-over", "fantasy rule", "detachment", "contrapositive",
            "switcheroo", "double-tilde", "De Morgan"])

    def test_pop_refused_when_implication_ill_formed(self):
        text = "[\n  a=0\n  ∀a:~Sa=0    axiom 1\n]"
        with self.assertRaisesRegex(DerivationError, "not well-formed") as ctx:
            tnt.check_derivation(text)
        self.assertEqual(ctx.exception.line, 4)

    def test_errors_name_the_line(self):
        cases = [
            ("0=0", 1, "no rule yields"),
            ("∀a:(a+0)=a  axiom 2\n(0+0)=S0  specification", 2, "does not follow"),
            ("∀a:~Sa=0  axiom 1\nS0  specification", 2, "not well-formed"),
            ("∀a:~Sa=0  axiom 1\n~S0=0  guesswork", 2, "unknown rule"),
            ("∀a:~Sa=0  axiom 1\n~S0=0  premise", 2, "premise"),
            ("∀a:~Sa=0  axiom 1\n∀a:~Sa=0  carry over", 2, "carry-over"),
            ("]", 1, "no open fantasy"),
            ("[\n0=0", 1, "never closed"),
        ]
        for text, line, reason in cases:
            with self.subTest(text=text):
                with self.assertRaisesRegex(DerivationError, reason) as ctx:
                    tnt.check_derivation(text)
                self.assertEqual(ctx.exception.line, line)

    def test_illegal_shortcut_is_refused(self):
        text = "∀a:(a+0)=a  axiom 2\n∀a:a=(a+0)  symmetry"
        with self.assertRaises(DerivationError):
            tnt.check_derivation(text)


class TestEvaluate(unittest.TestCase):
    def test_quantifier_free_sentences(self):
        self.assertIs(tnt.evaluate("(S0+S0)=SS0"), True)
        self.assertIs(tnt.evaluate("(SS0·SS0)=SSS0"), False)
        self.assertIs(tnt.evaluate("~S0=0"), True)
        self.assertIs(tnt.evaluate("<0=0⊃S0=0>"), False)
        self.assertIs(tnt.evaluate("<S0=0⊃0=S0>"), True)
        self.assertIs(tnt.evaluate("<S0=0∨(S0·0)=0>"), True)
        self.assertIs(tnt.evaluate("<0=0∧S0=0>"), False)

    def test_bounded_search(self):
        self.assertIs(tnt.evaluate("∃a:(a·a)=SSSS0", max_bound=2), True)
        self.assertIsNone(tnt.evaluate("∃a:(a·a)=SSSS0", max_bound=1))
        self.assertIs(tnt.evaluate("∀a:(a+a)=a", max_bound=3), False)
        self.assertIsNone(tnt.evaluate("∀a:~Sa=0", max_bound=50))
        self.assertIsNone(tnt.evaluate("∃a:Sa=0", max_bound=50))
        self.assertIs(tnt.evaluate("~∃a:(a+a)=S0", max_bound=5), None)
        self.assertIs(tnt.evaluate("~∀a:(a+a)=a", max_bound=5), True)
        self.assertIs(tnt.evaluate("∀a:∃b:b=Sa", max_bound=5), None)
        self.assertIs(tnt.evaluate("∃a:∀b:(a·b)=b", max_bound=4), None)
        self.assertIs(tnt.evaluate("∃a:∃b:<~a=b∧(a+b)=SSS0>", max_bound=3), True)

    def test_no_search_without_a_bound(self):
        self.assertIsNone(tnt.evaluate("∃a:a=0"))
        self.assertIs(tnt.evaluate("<0=0∨∀a:a=0>"), True)
        self.assertIs(tnt.evaluate("<S0=0∧∃a:a=0>"), False)
        self.assertIsNone(tnt.evaluate("<0=0∧∃a:a=0>"))

    def test_open_formula_and_bad_bound_refused(self):
        with self.assertRaisesRegex(ValueError, "open"):
            tnt.evaluate("a=0")
        with self.assertRaises(ValueError):
            tnt.evaluate("∃a:a=0", max_bound=-1)

    def test_value(self):
        self.assertEqual(tnt.value("(SS0·SSS0)"), 6)
        self.assertEqual(tnt.value("S(a+b)", {"a": 2, "b": 3}), 6)


class TestTranslations(unittest.TestCase):
    def test_all_translations_are_well_formed(self):
        for name in tnt.TRANSLATIONS:
            with self.subTest(name=name):
                tnt.translation(name)

    def test_prime_has_one_free_variable(self):
        prime = tnt.translation("b is prime")
        self.assertEqual(tnt.free_variables(prime), {"b"})
        self.assertIs(tnt.evaluate(tnt.instantiate(prime, "b", 9), max_bound=3), False)
        self.assertIs(tnt.evaluate(tnt.instantiate(prime, "b", 1), max_bound=3), None)
        self.assertIs(tnt.evaluate(tnt.instantiate(prime, "b", 7), max_bound=7), None)

    def test_even(self):
        even = tnt.translation("b is even")
        self.assertIs(tnt.evaluate(tnt.instantiate(even, "b", 6), max_bound=3), True)
        self.assertIsNone(tnt.evaluate(tnt.instantiate(even, "b", 7), max_bound=10))
        with self.assertRaises(ValueError):
            tnt.instantiate(even, "e", 3)

    def test_sentences(self):
        self.assertIs(tnt.evaluate(tnt.translation("one plus one is two")), True)
        self.assertTrue(tnt.is_closed(tnt.translation("there is no largest prime")))
        self.assertEqual(tnt.translation("zero is not the successor of any number"),
                         tnt.AXIOMS[0])


if __name__ == "__main__":
    unittest.main()
