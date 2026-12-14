"""Tests for the Godel numbering of chapter IX."""

import itertools
import unittest

from geb_systems import godel, tnt
from geb_systems.strings import successors


def miu_theorems(max_length: int):
    """Return every MIU theorem of at most ``max_length`` letters reachable that way."""
    seen = {"MI"}
    frontier = ["MI"]
    while frontier:
        nxt = []
        for s in frontier:
            for step in successors(s):
                if len(step.string) <= max_length and step.string not in seen:
                    seen.add(step.string)
                    nxt.append(step.string)
        frontier = nxt
    return sorted(seen)


class TestCodons(unittest.TestCase):
    def test_codon_table(self):
        expected = {
            "0": "666", "S": "123", "=": "111", "+": "112", "·": "236",
            "(": "362", ")": "323", "<": "212", ">": "213", "[": "312", "]": "313",
            "a": "262", "'": "163", "∧": "161", "∨": "616", "⊃": "633", "~": "223",
            "∃": "333", "∀": "626", ":": "636",
        }
        self.assertEqual(godel.CODONS, expected)
        self.assertEqual(godel.PUNCTUATION_CODON, "611")
        self.assertEqual(len(set(godel.CODONS.values()) | {"611"}), 21)

    def test_axiom_one(self):
        self.assertEqual(godel.encode("∀a:~Sa=0"), 626262636223123262111666)
        self.assertEqual(godel.decode(626262636223123262111666), "∀a:~Sa=0")

    def test_theorem_of_one_plus_one(self):
        self.assertEqual(godel.encode("(S0+S0)=SS0"), 362123666112123666323111123123666)

    def test_ascii_aliases_and_spaces(self):
        self.assertEqual(godel.encode("Aa: ~Sa=0"), godel.encode("∀a:~Sa=0"))
        self.assertEqual(godel.encode("<a=0->Ea':a'=a>"), godel.encode("<a=0⊃∃a':a'=a>"))
        self.assertEqual(godel.encode("(a*0)"), godel.encode("(a·0)"))

    def test_round_trip(self):
        samples = [godel.to_austere(a) for a in tnt.AXIOM_STRINGS] + [
            "<0=0∧~S0=0>", "<0=0∨S0=0>", "[\n(a+0)=a\n]", "~∃a:∀a':(a·a')=a",
        ]
        for text in samples:
            with self.subTest(text=text):
                self.assertEqual(godel.decode(godel.encode(text)), text)

    def test_newline_is_punctuation(self):
        self.assertEqual(godel.encode("0=0\n0=0"), 666111666611666111666)
        self.assertEqual(godel.decode(666111666611666111666), "0=0\n0=0")

    def test_refusals(self):
        for bad in ["", "b=b", "x", "0=0?"]:
            with self.subTest(text=bad):
                with self.assertRaises(ValueError):
                    godel.encode(bad)
        for bad in [0, 66, 666999, 1234]:
            with self.subTest(number=bad):
                with self.assertRaises(ValueError):
                    godel.decode(bad)

    def test_to_austere(self):
        self.assertEqual(godel.to_austere("∀b:(b+c)=c"), "∀a:(a+a')=a'")
        self.assertEqual(godel.to_austere("∀a':∃a:a=a'"), "∀a:∃a':a'=a")
        renamed = godel.to_austere(tnt.AXIOM_STRINGS[2])
        self.assertEqual(renamed, "∀a:∀a':(a+Sa')=S(a+a')")
        self.assertTrue(tnt.is_well_formed(renamed))
        self.assertEqual(godel.decode(godel.encode(renamed)), renamed)


class TestArithmeticMIU(unittest.TestCase):
    def test_letters_as_digits(self):
        self.assertEqual(godel.miu_number("MU"), 30)
        self.assertEqual(godel.miu_number("MIIU"), 3110)
        self.assertEqual(godel.miu_string(3010010), "MUIUUIU")
        with self.assertRaises(ValueError):
            godel.miu_number("UM")
        with self.assertRaises(ValueError):
            godel.miu_number("MX")
        with self.assertRaises(ValueError):
            godel.miu_string(32)

    def test_book_derivation_in_numbers(self):
        chain = [
            (31, 311, 2, dict(m=1, n=1)),
            (311, 31111, 2, dict(m=2, n=11)),
            (31111, 301, 3, dict(m=1, n=1, k=3)),
            (301, 3010, 1, dict(m=30)),
            (3010, 3010010, 2, dict(m=3, n=10)),
            (3010010, 30110, 4, dict(m=2, n=10, k=301)),
        ]
        for source, result, rule, params in chain:
            with self.subTest(source=source):
                found = [s for s in godel.arithmetic_successors(source)
                         if s.number == result and s.rule == rule]
                self.assertEqual(len(found), 1)
                for name, value in params.items():
                    self.assertEqual(getattr(found[0], name), value)

    def test_each_rule_separately(self):
        self.assertEqual([(s.rule, s.number) for s in godel.arithmetic_successors(31)],
                         [(1, 310), (2, 311)])
        self.assertEqual([(s.rule, s.number) for s in godel.arithmetic_successors(31111)],
                         [(1, 311110), (2, 311111111), (3, 301), (3, 310)])
        self.assertEqual([(s.rule, s.number) for s in godel.arithmetic_successors(3000)],
                         [(2, 3000000), (4, 30), (4, 30)])

    def test_rule_four_needs_written_zeros(self):
        self.assertNotIn(4, [s.rule for s in godel.arithmetic_successors(31)])
        self.assertNotIn(4, [s.rule for s in godel.arithmetic_successors(301)])

    def test_rules_agree_on_theorems(self):
        theorems = miu_theorems(12)
        self.assertGreater(len(theorems), 80)
        for s in theorems:
            with self.subTest(s=s):
                self.assertTrue(godel.rules_agree(s))

    def test_rules_agree_on_all_short_strings(self):
        for length in range(0, 7):
            for letters in itertools.product("MIU", repeat=length):
                s = "M" + "".join(letters)
                with self.subTest(s=s):
                    self.assertTrue(godel.rules_agree(s))

    def test_rules_agree_requires_leading_m(self):
        with self.assertRaises(ValueError):
            godel.rules_agree("IIIU")


if __name__ == "__main__":
    unittest.main()
