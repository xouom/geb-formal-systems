"""Write GEB_formal_systems.ipynb, a Google Colab notebook for the geb_systems package.

The notebook installs Lark, writes every module of the package to disk from the
source files of this project, and then walks through each formal system with
its grammar and a few small demonstrations.  Run ``python build_notebook.py``
from the project folder to regenerate the notebook.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent
PACKAGE = "geb_systems"
NOTEBOOK = ROOT / "GEB_formal_systems.ipynb"
MODULES = ["__init__", "strings", "formula", "propcalc", "tnt", "godel", "bloop", "examples"]

Cell = dict[str, Any]


def _lines(text: str) -> list[str]:
    """Split ``text`` into notebook source lines, keeping line endings."""
    return text.rstrip("\n").splitlines(keepends=True)


def md(text: str) -> Cell:
    """Return a markdown cell."""
    return {"cell_type": "markdown", "metadata": {}, "source": _lines(text)}


def code(text: str) -> Cell:
    """Return a code cell with no stored output."""
    return {
        "cell_type": "code",
        "metadata": {},
        "execution_count": None,
        "outputs": [],
        "source": _lines(text),
    }


def module_source(name: str) -> str:
    """Return the text of one module of the package, as stored on disk."""
    return (ROOT / PACKAGE / f"{name}.py").read_text(encoding="utf-8")


def writefile_cell(name: str) -> Cell:
    """Return a cell whose %%writefile magic recreates one module on disk."""
    body = module_source(name)
    text = f"%%writefile {PACKAGE}/{name}.py\n{body}"
    return code(text)


def grammar_cell(module: str, attribute: str) -> Cell:
    """Return a cell that prints a module's Lark grammar."""
    return code(f"from geb_systems import {module}\nprint({module}.{attribute})")


def build_cells() -> list[Cell]:
    """Return every cell of the notebook, in order."""
    cells: list[Cell] = [
        md(
            "# Formal systems of Godel, Escher, Bach\n\n"
            "This notebook checks strings, replays derivations and runs programs for the "
            "formal systems that Douglas Hofstadter describes in his 1979 book. The "
            "grammars are written for the Lark parsing library. Run the cells from top "
            "to bottom."
        ),
        code('%pip install -q "lark>=1.2,<2"'),
        code(f"import os\nos.makedirs('{PACKAGE}', exist_ok=True)"),
    ]
    cells.extend(writefile_cell(name) for name in MODULES)
    cells.extend(_miu_cells())
    cells.extend(_examples_cells("miu_examples", "I"))
    cells.extend(_pq_cells())
    cells.extend(_examples_cells("pq_examples", "II"))
    cells.extend(_tq_cells())
    cells.extend(_examples_cells("tq_examples", "III"))
    cells.extend(_propcalc_cells())
    cells.extend(_examples_cells("propcalc_examples", "VII"))
    cells.extend(_tnt_cells())
    cells.extend(_examples_cells("tnt_examples", "VIII"))
    cells.extend(_godel_cells())
    cells.extend(_examples_cells("godel_examples", "IX"))
    cells.extend(_bloop_cells())
    cells.extend(_examples_cells("bloop_examples", "XIII"))
    cells.append(_things_to_try())
    return cells


def _examples_cells(getter: str, chapter: str) -> list[Cell]:
    """Return a heading and one cell that runs a system's examples from the book."""
    return [
        md(
            f"### Examples from the book (chapter {chapter})\n\n"
            "The formal strings, derivations and programs of the chapter, as kept in "
            "`geb_systems.examples`. Each line runs one example through the package and "
            "prints PASS when it behaves as expected, with the chapter in brackets."
        ),
        code(
            "from geb_systems import examples\n"
            f"for ex in examples.{getter}():\n"
            "    ok, detail = examples.check(ex)\n"
            "    print('PASS' if ok else 'FAIL', f'[{ex.chapter}]', ex.label, '|', detail)"
        ),
    ]


def _miu_cells() -> list[Cell]:
    return [
        md(
            "## The MIU-system (chapter I)\n\n"
            "Strings are made of the letters M, I and U. There is one starting string, "
            "MI, and four rules that lengthen, shorten or rewrite a string. The puzzle "
            "is whether MU can be reached."
        ),
        grammar_cell("strings", "MIU_GRAMMAR"),
        code(
            "from geb_systems import strings\n"
            "print(strings.is_well_formed('MIUI'), strings.is_well_formed('MAU'))\n"
            "for step in strings.successors('MIU'):\n"
            "    print(step)"
        ),
        code(
            "from lark import Lark\n"
            "print(Lark(strings.MIU_GRAMMAR).parse('MUI').pretty())"
        ),
        code(
            "steps = strings.derive('MIUIU')\n"
            "for step in steps:\n"
            "    print(step.rule, step.string)\n"
            "lines = [s.string for s in steps]\n"
            "print([check.ok for check in strings.check_derivation(lines)])\n"
            "bad = ['MI', 'MU']\n"
            "print([(c.ok, c.error) for c in strings.check_derivation(bad)])"
        ),
        code(
            "print(strings.derive('MU', max_steps=6, max_length=12))\n"
            "print(strings.explain_unreachable('MU'))\n"
            "print([strings.i_count_invariant(s.string) for s in strings.derive('MIIII')])"
        ),
    ]


def _pq_cells() -> list[Cell]:
    return [
        md(
            "## The pq-system (chapter II)\n\n"
            "Strings are hyphens split by one p and one q. Read p as plus and q as "
            "equals, and the theorems are the true additions."
        ),
        grammar_cell("strings", "PQ_GRAMMAR"),
        code(
            "from geb_systems import strings\n"
            "for s in ['--p---q-----', '--p---q----', '-p-q--']:\n"
            "    print(s, strings.pq_is_theorem(s), '|', strings.pq_interpretation(s))"
        ),
        code(
            "from lark import Lark\n"
            "print(Lark(strings.PQ_GRAMMAR).parse('--p-q---').pretty())\n"
            "print(strings.pq_is_axiom('--p-q---'))"
        ),
        code(
            "for line in strings.pq_derivation('--p---q-----'):\n"
            "    print(line)"
        ),
    ]


def _tq_cells() -> list[Cell]:
    return [
        md(
            "## The tq-system (chapter III)\n\n"
            "The same shape with a t in place of the p. Read t as times and the "
            "theorems are the true multiplications. A further rule yields strings "
            "starting with C for the composite numbers."
        ),
        grammar_cell("strings", "TQ_GRAMMAR"),
        code(
            "print(strings.tq_is_theorem('--t---q------'), strings.tq_is_theorem('--t---q-----'))\n"
            "print(strings.tq_interpretation('--t---q------'))\n"
            "for line in strings.tq_derivation('--t---q------'):\n"
            "    print(line)"
        ),
        code(
            "print(strings.C_GRAMMAR)\n"
            "for s in ['C----', 'C-----', 'C------']:\n"
            "    print(s, strings.c_is_theorem(s))"
        ),
    ]


def _propcalc_cells() -> list[Cell]:
    return [
        md(
            "## The Propositional Calculus (chapter VII)\n\n"
            "Formulas are built from the atoms P, Q and R with the tilde and the "
            "connectives and, or, implies. The system has no axioms. Every theorem "
            "comes from a fantasy: a bracketed stretch that assumes a premise and "
            "reports what follows from it."
        ),
        grammar_cell("propcalc", "GRAMMAR"),
        code(
            "from geb_systems import propcalc\n"
            "for text in ['<P&Q>', '<P&Q', '~~P', '<P->Q>']:\n"
            "    print(text, propcalc.is_well_formed(text))\n"
            "print(propcalc.parse('<P->~Q>'))"
        ),
        code(
            "from lark import Lark\n"
            "print(Lark(propcalc.GRAMMAR, parser='lalr').parse('<P&~Q>').pretty())"
        ),
        code(
            "PROOF = '''\n"
            "[\n"
            "    <P&Q>\\tpremise\n"
            "    P\\tseparation\n"
            "    Q\\tseparation\n"
            "    <Q&P>\\tjoining\n"
            "]\n"
            "<<P&Q>\\u2283<Q&P>>\\tfantasy rule\n"
            "'''\n"
            "checked = propcalc.check_derivation(PROOF)\n"
            "for step in checked.steps:\n"
            "    print(step.line, step.kind, step.formula, step.rule, step.uses)\n"
            "print('conclusion:', checked.conclusion)\n"
            "print('tautology:', propcalc.conclusion_is_tautology(checked))"
        ),
        code(
            "BAD = '''\n"
            "[\n"
            "    P\\tpremise\n"
            "    Q\\tseparation\n"
            "]\n"
            "'''\n"
            "try:\n"
            "    propcalc.check_derivation(BAD)\n"
            "except propcalc.DerivationError as error:\n"
            "    print(error)"
        ),
    ]


def _tnt_cells() -> list[Cell]:
    return [
        md(
            "## Typographical Number Theory (chapters VIII and IX)\n\n"
            "A formal language for statements about whole numbers: numerals such as "
            "SS0, sums and products, quantifiers, and five axioms. Its rules of "
            "inference include the Propositional Calculus rules, which are reused "
            "here, plus rules for specifying, generalising and induction."
        ),
        grammar_cell("tnt", "GRAMMAR"),
        code(
            "from geb_systems import tnt\n"
            "for text in ['(S0+S0)=SS0', 'Aa:~Sa=0', 'Aa:Aa:a=a', 'a=']:\n"
            "    print(text, tnt.is_well_formed(text))\n"
            "print(tnt.numeral(3), tnt.free_variables('a=b'), tnt.is_closed('Aa:a=a'))"
        ),
        code(
            "from lark import Lark\n"
            "print(Lark(tnt.GRAMMAR, parser='lalr', start='formula_start').parse('(S0+S0)=SS0').pretty())"
        ),
        code(
            "PROOF = '''\n"
            "(1) \\u2200a:\\u2200b:(a+Sb)=S(a+b)    axiom 3\n"
            "(2) \\u2200b:(S0+Sb)=S(S0+b)     specification (S0 for a)\n"
            "(3) (S0+S0)=S(S0+0)        specification (0 for b)\n"
            "(4) \\u2200a:(a+0)=a             axiom 2\n"
            "(5) (S0+0)=S0              specification (S0 for a)\n"
            "(6) S(S0+0)=SS0            add S\n"
            "(7) (S0+S0)=SS0            transitivity (lines 3,6)\n"
            "'''\n"
            "checked = tnt.check_derivation(PROOF)\n"
            "for step in checked.steps:\n"
            "    print(step.line, step.formula, '--', step.rule, step.uses)"
        ),
        code(
            "print(tnt.evaluate('(S0+S0)=SS0'))\n"
            "print(tnt.evaluate('Ea:(a+a)=SSSS0', max_bound=10))\n"
            "print(tnt.evaluate('Aa:(a+0)=a', max_bound=10))\n"
            "print(tnt.translation('b is prime'))"
        ),
    ]


def _godel_cells() -> list[Cell]:
    return [
        md(
            "## Godel numbering (chapter IX)\n\n"
            "Every string of symbols is replaced by one number, so that statements "
            "about strings become statements about numbers. The MIU-system gets a "
            "simple digit code, and TNT gets a three-digit code for each symbol."
        ),
        code(
            "from geb_systems import godel\n"
            "print(godel.CODONS)\n"
            "n = godel.encode('S0=S0')\n"
            "print(n, godel.decode(n))"
        ),
        code(
            "print(godel.miu_number('MIU'), godel.miu_string(3101))\n"
            "for a in godel.arithmetic_successors(31):\n"
            "    print(a)\n"
            "print(godel.rules_agree('MIIU'))"
        ),
        code(
            "print(godel.to_austere('Eb:b=SS0'))\n"
            "print(godel.encode(godel.to_austere('Eb:b=SS0')))\n"
            "try:\n"
            "    godel.decode(12)\n"
            "except ValueError as error:\n"
            "    print(error)"
        ),
    ]


BLOOP_PROGRAMS = '''
DEFINE PROCEDURE "DOUBLE" [N]:
BLOCK 0: BEGIN
    OUTPUT <= N + N;
BLOCK 0: END.

DEFINE PROCEDURE "SQUARE" [N]:
BLOCK 0: BEGIN
    LOOP N TIMES:
    BLOCK 1: BEGIN
        OUTPUT <= OUTPUT + N;
    BLOCK 1: END;
BLOCK 0: END.

DEFINE PROCEDURE "SMALL?" [N]:
BLOCK 0: BEGIN
    IF N < 10, THEN:
    OUTPUT <= YES;
BLOCK 0: END.

DOUBLE [21]
SQUARE [12]
SMALL? [4]
'''

FLOOP_PROGRAM = '''
DEFINE PROCEDURE "FIRST-ABOVE" [N]:
BLOCK 0: BEGIN
    CELL(0) <= N + 1;
    MU-LOOP:
    BLOCK 1: BEGIN
        IF CELL(0) > 99, THEN:
        ABORT LOOP 1;
        CELL(0) <= CELL(0) + 1;
    BLOCK 1: END;
    OUTPUT <= CELL(0);
BLOCK 0: END.

DEFINE PROCEDURE "FOREVER" [N]:
BLOCK 0: BEGIN
    MU-LOOP:
    BLOCK 1: BEGIN
        CELL(0) <= CELL(0) + 1;
    BLOCK 1: END;
BLOCK 0: END.
'''


def _bloop_cells() -> list[Cell]:
    return [
        md(
            "## BlooP and FlooP (chapter XIII)\n\n"
            "Two small programming languages. BlooP has loops that run at most a "
            "stated number of times, so every BlooP program ends. FlooP adds an "
            "unbounded loop, and whether a FlooP program ends cannot be decided in "
            "general, so the runner takes a step limit."
        ),
        grammar_cell("bloop", "GRAMMAR"),
        code(
            "from geb_systems import bloop\n"
            f"SOURCE = {BLOOP_PROGRAMS!r}\n"
            "program = bloop.parse(SOURCE)\n"
            "print(bloop.run_calls(program))"
        ),
        code(
            "for n in range(6):\n"
            "    print(n, bloop.run(program, 'SQUARE', [n]))\n"
            "result = bloop.execute(program, 'SQUARE', [12])\n"
            "print(result.value, 'steps:', result.steps, 'loop passes:', result.iterations)\n"
            "print(bloop.loop_bound(program, 'SQUARE', [12]))"
        ),
        code(
            f"FLOOP = {FLOOP_PROGRAM!r}\n"
            "try:\n"
            "    bloop.parse(FLOOP)\n"
            "except bloop.CheckError as error:\n"
            "    print('BlooP refuses:', error)\n"
            "floop = bloop.parse(FLOOP, language='floop')\n"
            "print(bloop.run(floop, 'FIRST-ABOVE', [5], max_steps=10000))\n"
            "try:\n"
            "    bloop.run(floop, 'FOREVER', [0], max_steps=1000)\n"
            "except bloop.StepLimit as error:\n"
            "    print('stopped by the step limit')\n"
            "print(bloop.loop_bound(floop, 'FOREVER', [0]))"
        ),
    ]


def _things_to_try() -> Cell:
    return md(
        "## Things to try\n\n"
        "* Search for a derivation of a longer MIU string and read its steps.\n"
        "* Find the smallest string of the pq-system that is well-formed but not a "
        "theorem.\n"
        "* Write a derivation of the Propositional Calculus that uses a fantasy "
        "inside a fantasy, and break it on purpose to see the error message.\n"
        "* Derive that 2 plus 2 is 4 in TNT, line by line, and check it.\n"
        "* Encode a short TNT string, change one digit and decode the result.\n"
        "* Write a BlooP procedure for the remainder of one number divided by another, "
        "then ask for its loop bound.\n"
        "* Write a FlooP procedure that never ends and watch the step limit stop it."
    )


def build_notebook() -> dict[str, Any]:
    """Return the notebook as a JSON-ready dictionary (nbformat 4)."""
    return {
        "nbformat": 4,
        "nbformat_minor": 5,
        "metadata": {
            "colab": {"name": "GEB_formal_systems.ipynb", "provenance": []},
            "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
            "language_info": {"name": "python"},
        },
        "cells": [_with_id(i, c) for i, c in enumerate(build_cells())],
    }


def _with_id(index: int, cell: Cell) -> Cell:
    cell = dict(cell)
    cell["id"] = f"cell{index:03d}"
    return cell


def main() -> None:
    """Write the notebook file next to this script."""
    NOTEBOOK.write_text(json.dumps(build_notebook(), indent=1, ensure_ascii=False) + "\n",
                        encoding="utf-8")
    print(f"wrote {NOTEBOOK}")


if __name__ == "__main__":
    main()
