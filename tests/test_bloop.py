"""Tests for the BlooP and FlooP interpreter (chapter XIII)."""

import unittest

from geb_systems import bloop
from geb_systems.bloop import (
    CheckError,
    ParseError,
    RunError,
    StepLimit,
    execute,
    loop_bound,
    parse,
    run,
    run_calls,
)

POWER = """
DEFINE PROCEDURE "TWO-TO-THE-THREE-TO-THE" [N]:
BLOCK 0: BEGIN
    CELL(0) <= 1;
    LOOP N TIMES:
    BLOCK 1: BEGIN
        CELL(0) <= 3 × CELL(0);
    BLOCK 1: END;
    CELL(1) <= 1;
    LOOP CELL(0) TIMES:
    BLOCK 2: BEGIN
        CELL(1) <= 2 × CELL(1);
    BLOCK 2: END;
    OUTPUT <= CELL(1);
BLOCK 0: END.
"""

MINUS = """
DEFINE PROCEDURE "MINUS" [M,N]:
BLOCK 0: BEGIN
    IF M < N, THEN:
    QUIT BLOCK 0;
    LOOP AT MOST M + 1 TIMES:
    BLOCK 1: BEGIN
        IF OUTPUT + N = M, THEN:
        ABORT LOOP 1;
        OUTPUT <= OUTPUT + 1;
    BLOCK 1: END;
BLOCK 0: END.
"""

REMAINDER = """
DEFINE PROCEDURE "REMAINDER" [M,N]:
BLOCK 0: BEGIN
    IF N = 0, THEN:
    QUIT BLOCK 0;
    OUTPUT <= M;
    LOOP AT MOST M TIMES:
    BLOCK 1: BEGIN
        IF OUTPUT < N, THEN:
        ABORT LOOP 1;
        OUTPUT <= MINUS [OUTPUT, N];
    BLOCK 1: END;
BLOCK 0: END.
"""

PRIME = """
DEFINE PROCEDURE "PRIME?" [N]:
BLOCK 0: BEGIN
    IF N < 2, THEN:
    QUIT BLOCK 0;
    CELL(0) <= 2;
    LOOP AT MOST MINUS [N,2] TIMES:
    BLOCK 1: BEGIN
        IF REMAINDER [N,CELL(0)] = 0, THEN:
        QUIT BLOCK 0;
        CELL(0) <= CELL(0) + 1;
    BLOCK 1: END;
    OUTPUT <= YES;
BLOCK 0: END.
"""

# The inner block after THEN is closed without a semicolon, as in the book.
GOLDBACH = """
DEFINE PROCEDURE "GOLDBACH?" [N]:
BLOCK 0: BEGIN
    CELL(0) <= 2;
    LOOP AT MOST N TIMES:
    BLOCK 1: BEGIN
        IF {PRIME? [CELL(0)]
            AND PRIME? [MINUS [N,CELL(0)]]},
        THEN:
        BLOCK 2: BEGIN
            OUTPUT <= YES;
            QUIT BLOCK 0;
        BLOCK 2: END
        CELL(0) <= CELL(0) + 1;
    BLOCK 1: END;
BLOCK 0: END.
"""

PERFECT = """
DEFINE PROCEDURE "PERFECT?" [N]:
BLOCK 0: BEGIN
    IF N = 0, THEN:
    QUIT BLOCK 0;
    CELL(0) <= 1;
    LOOP AT MOST MINUS [N,1] TIMES:
    BLOCK 1: BEGIN
        IF REMAINDER [N,CELL(0)] = 0, THEN:
        CELL(1) <= CELL(1) + CELL(0);
        CELL(0) <= CELL(0) + 1;
    BLOCK 1: END;
    IF CELL(1) = N, THEN:
    OUTPUT <= YES;
BLOCK 0: END.
"""

LIBRARY = POWER + MINUS + REMAINDER + PRIME + GOLDBACH + PERFECT

NEXT_PRIME = """
DEFINE PROCEDURE "NEXT-PRIME" [N]:
BLOCK 0: BEGIN
    CELL(0) <= N + 1;
    MU-LOOP:
    BLOCK 1: BEGIN
        IF PRIME? [CELL(0)], THEN:
        ABORT LOOP 1;
        CELL(0) <= CELL(0) + 1;
    BLOCK 1: END;
    OUTPUT <= CELL(0);
BLOCK 0: END.
"""

FOREVER = """
DEFINE PROCEDURE "FOREVER" [N]:
BLOCK 0: BEGIN
    MU-LOOP:
    BLOCK 1: BEGIN
        CELL(0) <= CELL(0) + 1;
    BLOCK 1: END;
BLOCK 0: END.
"""

JUMPS = """
DEFINE PROCEDURE "QUIT-PASSES" [N]:
BLOCK 0: BEGIN
    LOOP N TIMES:
    BLOCK 1: BEGIN
        CELL(0) <= CELL(0) + 1;
        IF CELL(0) > 2, THEN:
        QUIT BLOCK 1;
        CELL(1) <= CELL(1) + 1;
    BLOCK 1: END;
    OUTPUT <= CELL(0) × 10 + CELL(1);
BLOCK 0: END.

DEFINE PROCEDURE "ABORT-PASSES" [N]:
BLOCK 0: BEGIN
    LOOP N TIMES:
    BLOCK 1: BEGIN
        CELL(0) <= CELL(0) + 1;
        IF CELL(0) > 2, THEN:
        ABORT LOOP 1;
        CELL(1) <= CELL(1) + 1;
    BLOCK 1: END;
    OUTPUT <= CELL(0) × 10 + CELL(1);
BLOCK 0: END.

DEFINE PROCEDURE "QUIT-OUTER" [N]:
BLOCK 0: BEGIN
    LOOP N TIMES:
    BLOCK 1: BEGIN
        CELL(0) <= CELL(0) + 1;
        IF CELL(0) > 2, THEN:
        QUIT BLOCK 0;
    BLOCK 1: END;
    OUTPUT <= 99;
BLOCK 0: END.
"""


def is_prime(n):
    return n >= 2 and all(n % d for d in range(2, n))


def is_goldbach(n):
    return any(is_prime(p) and is_prime(n - p) for p in range(2, n + 1))


def is_perfect(n):
    return n > 0 and sum(d for d in range(1, n) if n % d == 0) == n


class BookProgramTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.program = parse(LIBRARY)

    def test_two_to_the_three_to_the(self):
        for n in range(4):
            self.assertEqual(run(self.program, "TWO-TO-THE-THREE-TO-THE", [n]), 2 ** (3 ** n))

    def test_minus_matches_truncated_subtraction(self):
        for m in range(8):
            for n in range(8):
                self.assertEqual(run(self.program, "MINUS", [m, n]), max(m - n, 0))

    def test_remainder(self):
        for m in range(15):
            for n in range(1, 6):
                self.assertEqual(run(self.program, "REMAINDER", [m, n]), m % n)

    def test_prime(self):
        for n in range(40):
            self.assertIs(run(self.program, "PRIME?", [n]), is_prime(n), n)

    def test_goldbach(self):
        for n in range(30):
            self.assertIs(run(self.program, "GOLDBACH?", [n]), is_goldbach(n), n)

    def test_perfect(self):
        for n in range(30):
            self.assertIs(run(self.program, "PERFECT?", [n]), is_perfect(n), n)

    def test_top_level_calls(self):
        program = parse(LIBRARY + "TWO-TO-THE-THREE-TO-THE [2]\nMINUS [7, 3];\nPRIME? [7]")
        self.assertEqual(run_calls(program), [512, 4, True])

    def test_grammar_is_exposed(self):
        self.assertIn("MU-LOOP", bloop.GRAMMAR)
        self.assertIn("BLOCK_BEGIN", bloop.GRAMMAR)


class NotationTests(unittest.TestCase):
    def wrap(self, statement):
        return (
            'DEFINE PROCEDURE "F" [N]:\nBLOCK 0: BEGIN\n'
            + statement
            + "\nBLOCK 0: END."
        )

    def test_unicode_arrow_and_star(self):
        program = parse(self.wrap("OUTPUT ⇐ N * 3 + 1"))
        self.assertEqual(run(program, "F", [4]), 13)

    def test_multiplication_binds_tighter_than_addition(self):
        program = parse(self.wrap("OUTPUT <= 1 + N × 2"))
        self.assertEqual(run(program, "F", [5]), 11)

    def test_parentheses_group_arithmetic(self):
        program = parse(self.wrap("OUTPUT <= (1 + N) × 2"))
        self.assertEqual(run(program, "F", [5]), 12)

    def test_and_or_not(self):
        source = (
            'DEFINE PROCEDURE "T?" [A,B]:\nBLOCK 0: BEGIN\n'
            "IF {NOT A = 0 AND B > 1} OR A = B, THEN: OUTPUT <= YES;\n"
            "BLOCK 0: END."
        )
        program = parse(source)
        self.assertIs(run(program, "T?", [1, 2]), True)
        self.assertIs(run(program, "T?", [1, 0]), False)
        self.assertIs(run(program, "T?", [0, 0]), True)
        self.assertIs(run(program, "T?", [0, 5]), False)

    def test_defaults_output_zero_and_no(self):
        program = parse(
            'DEFINE PROCEDURE "Z" [N]:\nBLOCK 0: BEGIN\nBLOCK 0: END.\n'
            'DEFINE PROCEDURE "Z?" [N]:\nBLOCK 0: BEGIN\nBLOCK 0: END.'
        )
        self.assertEqual(run(program, "Z", [3]), 0)
        self.assertIs(run(program, "Z?", [3]), False)

    def test_syntax_error_is_parse_error(self):
        with self.assertRaises(ParseError):
            parse(self.wrap("OUTPUT <= ;"))

    def test_mismatched_block_end(self):
        with self.assertRaises(CheckError):
            parse('DEFINE PROCEDURE "F" [N]:\nBLOCK 0: BEGIN\nBLOCK 1: END.')

    def test_test_output_must_be_yes_or_no(self):
        program = parse('DEFINE PROCEDURE "T?" [N]:\nBLOCK 0: BEGIN OUTPUT <= 3 BLOCK 0: END.')
        with self.assertRaises(RunError):
            run(program, "T?", [1])

    def test_unknown_language(self):
        with self.assertRaises(ValueError):
            parse(LIBRARY, language="gloop")


class JumpTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.program = parse(JUMPS)

    def test_quit_block_ends_the_pass_but_the_loop_goes_on(self):
        # Five passes run; the second counter stops at 2.
        self.assertEqual(run(self.program, "QUIT-PASSES", [5]), 52)

    def test_abort_loop_leaves_the_loop(self):
        # The third pass aborts, so the first counter stops at 3.
        self.assertEqual(run(self.program, "ABORT-PASSES", [5]), 32)

    def test_quit_outer_block_leaves_the_procedure_body(self):
        self.assertEqual(run(self.program, "QUIT-OUTER", [5]), 0)
        self.assertEqual(run(self.program, "QUIT-OUTER", [2]), 99)

    def test_quit_outside_its_block_is_rejected(self):
        source = (
            'DEFINE PROCEDURE "F" [N]:\nBLOCK 0: BEGIN\n'
            "BLOCK 1: BEGIN CELL(0) <= 1 BLOCK 1: END;\nQUIT BLOCK 1;\nBLOCK 0: END."
        )
        with self.assertRaises(CheckError):
            parse(source)

    def test_abort_of_a_block_that_is_not_a_loop_is_rejected(self):
        source = (
            'DEFINE PROCEDURE "F" [N]:\nBLOCK 0: BEGIN\n'
            "BLOCK 1: BEGIN ABORT LOOP 1 BLOCK 1: END;\nBLOCK 0: END."
        )
        with self.assertRaises(CheckError):
            parse(source)


class LanguageRuleTests(unittest.TestCase):
    def test_bloop_rejects_mu_loop(self):
        with self.assertRaises(CheckError) as caught:
            parse(FOREVER)
        self.assertIn("MU-LOOP", str(caught.exception))

    def test_floop_accepts_mu_loop(self):
        parse(FOREVER, language="floop")

    def test_bloop_rejects_recursion(self):
        source = (
            'DEFINE PROCEDURE "F" [N]:\nBLOCK 0: BEGIN\n'
            "OUTPUT <= F [N];\nBLOCK 0: END."
        )
        with self.assertRaises(CheckError):
            parse(source)

    def test_bloop_rejects_forward_call(self):
        with self.assertRaises(CheckError):
            parse(PRIME + MINUS + REMAINDER)

    def test_floop_keeps_the_call_order_rule(self):
        with self.assertRaises(CheckError):
            parse(PRIME + MINUS + REMAINDER, language="floop")

    def test_wrong_argument_count(self):
        with self.assertRaises(CheckError):
            parse(MINUS + 'DEFINE PROCEDURE "F" [N]:\nBLOCK 0: BEGIN OUTPUT <= MINUS [N] '
                  "BLOCK 0: END.")

    def test_unknown_parameter(self):
        with self.assertRaises(CheckError):
            parse('DEFINE PROCEDURE "F" [N]:\nBLOCK 0: BEGIN OUTPUT <= M BLOCK 0: END.')

    def test_repeated_block_number(self):
        source = (
            'DEFINE PROCEDURE "F" [N]:\nBLOCK 0: BEGIN\n'
            "BLOCK 1: BEGIN BLOCK 1: END; BLOCK 1: BEGIN BLOCK 1: END\nBLOCK 0: END."
        )
        with self.assertRaises(CheckError):
            parse(source)


class FlooPTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.program = parse(LIBRARY + NEXT_PRIME + FOREVER, language="floop")

    def test_unbounded_search_that_terminates(self):
        for n in range(20):
            expected = next(k for k in range(n + 1, 2 * n + 3) if is_prime(k))
            self.assertEqual(run(self.program, "NEXT-PRIME", [n]), expected)

    def test_step_limit_stops_a_run(self):
        with self.assertRaises(StepLimit) as caught:
            run(self.program, "FOREVER", [0], max_steps=1000)
        self.assertEqual(caught.exception.steps, 1001)
        self.assertEqual(caught.exception.max_steps, 1000)

    def test_step_limit_does_not_stop_a_short_run(self):
        steps = execute(self.program, "NEXT-PRIME", [7]).steps
        self.assertEqual(run(self.program, "NEXT-PRIME", [7], max_steps=steps), 11)
        with self.assertRaises(StepLimit):
            run(self.program, "NEXT-PRIME", [7], max_steps=steps - 1)

    def test_no_bound_for_mu_loop(self):
        result = loop_bound(self.program, "NEXT-PRIME", [7])
        self.assertIsNone(result.bound)
        self.assertIn("MU-LOOP", result.reason)


class CountingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.program = parse(LIBRARY)

    def test_steps_grow_with_the_input(self):
        small = execute(self.program, "TWO-TO-THE-THREE-TO-THE", [1]).steps
        large = execute(self.program, "TWO-TO-THE-THREE-TO-THE", [2]).steps
        self.assertGreater(large, small)

    def test_iterations_count_loop_passes(self):
        # N passes of the first loop, then 3 to the N passes of the second.
        self.assertEqual(execute(self.program, "TWO-TO-THE-THREE-TO-THE", [2]).iterations, 11)

    def test_bound_for_power_is_exact(self):
        self.assertEqual(loop_bound(self.program, "TWO-TO-THE-THREE-TO-THE", [2]).bound, 11)

    def test_bound_for_minus_uses_the_ceiling(self):
        self.assertEqual(execute(self.program, "MINUS", [5, 2]).iterations, 4)
        self.assertEqual(loop_bound(self.program, "MINUS", [5, 2]).bound, 6)

    def test_bound_is_never_below_the_actual_count(self):
        for name in ("PRIME?", "GOLDBACH?", "PERFECT?"):
            for n in range(16):
                actual = execute(self.program, name, [n]).iterations
                bound = loop_bound(self.program, name, [n]).bound
                self.assertIsNotNone(bound)
                self.assertGreaterEqual(bound, actual, (name, n))

    def test_bound_includes_called_procedures(self):
        # PRIME? [7]: five passes of its own loop, each calling REMAINDER.
        bound = loop_bound(self.program, "PRIME?", [7]).bound
        self.assertGreater(bound, 5)

    def test_bound_reports_why_it_cannot(self):
        source = MINUS + (
            'DEFINE PROCEDURE "SOMETIMES" [N]:\nBLOCK 0: BEGIN\n'
            "LOOP AT MOST N TIMES:\nBLOCK 1: BEGIN\n"
            "IF CELL(1) = 0, THEN: CELL(0) <= CELL(0) + 1;\n"
            "BLOCK 1: END;\n"
            "LOOP MINUS [CELL(0), 1] TIMES:\nBLOCK 2: BEGIN BLOCK 2: END;\n"
            "BLOCK 0: END."
        )
        program = parse(source)
        self.assertIsNotNone(loop_bound(program, "SOMETIMES", [6]).bound)
        result = loop_bound(program, "SOMETIMES", [6], enumeration_limit=3)
        self.assertIsNone(result.bound)
        self.assertIn("MINUS", result.reason)

    def test_bound_with_branch_dependent_ceiling(self):
        source = (
            'DEFINE PROCEDURE "BRANCHY" [N]:\nBLOCK 0: BEGIN\n'
            "CELL(0) <= N;\n"
            "IF N > 2, THEN: CELL(0) <= N × N;\n"
            "LOOP CELL(0) TIMES:\nBLOCK 1: BEGIN BLOCK 1: END;\n"
            "BLOCK 0: END."
        )
        program = parse(source)
        self.assertEqual(loop_bound(program, "BRANCHY", [1]).bound, 1)
        self.assertEqual(execute(program, "BRANCHY", [4]).iterations, 16)
        self.assertEqual(loop_bound(program, "BRANCHY", [4]).bound, 16)

    def test_bad_arguments(self):
        with self.assertRaises(ValueError):
            run(self.program, "MINUS", [1])
        with self.assertRaises(ValueError):
            run(self.program, "MINUS", [1, -2])


if __name__ == "__main__":
    unittest.main()
