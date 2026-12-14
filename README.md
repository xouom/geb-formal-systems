# geb-formal-systems

This project writes the formal systems of Douglas Hofstadter's book "Godel, Escher, Bach" as small Python modules, with their grammars written for the Lark parsing library.
A reader can check whether a string belongs to a system, replay and check a derivation line by line, and run the book's two programming languages.

## Systems covered

| System | Chapter | Module |
| --- | --- | --- |
| MIU-system | I | `geb_systems.strings` |
| pq-system | II | `geb_systems.strings` |
| tq-system and the C-type theorems | III | `geb_systems.strings` |
| Propositional Calculus (with the fantasy rule) | VII | `geb_systems.propcalc` |
| Typographical Number Theory (TNT) | VIII, IX | `geb_systems.tnt` |
| Godel numbering of MIU and TNT | IX | `geb_systems.godel` |
| BlooP and FlooP | XIII | `geb_systems.bloop` |

Every module exposes its Lark grammar as a module-level string (`MIU_GRAMMAR`, `GRAMMAR` and so on).
The shared formula tree is in `geb_systems.formula`.

## Open the notebook in Colab

[![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/xouom/geb-formal-systems/blob/main/GEB_formal_systems.ipynb)

`GEB_formal_systems.ipynb` installs Lark, writes the package to disk and demonstrates each system.
It is generated from the package sources by `python build_notebook.py`.

## Install and test locally

Python 3.10 or later is required.

```
python -m venv .venv
.venv/bin/pip install -e . nbclient ipykernel nbformat
.venv/bin/python -m unittest discover -s tests -v
```

The notebook test needs `nbclient`, `ipykernel` and `nbformat`; the other tests need only Lark.

```python
from geb_systems import strings, propcalc, tnt, godel, bloop

strings.derive("MIUIU")                  # shortest derivation found, as a list of steps
strings.explain_unreachable("MU")        # why MU is not a theorem
tnt.evaluate("(S0+S0)=SS0")              # True
godel.encode("S0=S0")                    # the Godel number of a TNT string
```

## Examples from the book

`geb_systems.examples` holds formal examples of chapters I, II, III, VII, VIII, IX and XIII as plain data: MIU, pq, tq and C-type strings, Propositional Calculus and TNT formulas, Godel numbers, derivations, and BlooP and FlooP procedures with sample calls.
Only formal strings, derivations and programs are included; no prose is taken from the book, and every label and description is written for this project.
Strings that are damaged in the source text were repaired from the sense of the system.
The derivations and the procedure bodies are written for this project, under the names the book uses, and the package checks each one.

```python
from geb_systems import examples

for label, ok, detail in examples.check_all():
    print(ok, label, detail)
```

## Prior art

This list comes from a web search and may be incomplete.
Entries whose pages could not be opened are left out.
The details below were read from each project's own page in December 2026 and are not a review of the code.

| Name | Author | Language | Licence | Link |
| --- | --- | --- | --- | --- |
| FormalSystems | alexprengere | Python | Apache-2.0 | https://github.com/alexprengere/FormalSystems |
| tnt | SymmetricChaos | Rust | not stated | https://github.com/SymmetricChaos/tnt |
| validtnt | kenny2github | Python | not stated | https://github.com/kenny2github/validtnt |
| tnt.lean | jorendorff | Lean | not stated | https://gist.github.com/jorendorff/8b6f3063800ff8dbc3e07b8fceae73d6 |
| bloop | death | Common Lisp | not stated | https://gist.github.com/death/ae7d5d10a46726474c1efe54b03a3a8b |
| goedel | RiskDataScience GmbH (maintainer: Dr. Dimitrios Geromichalos) | Python | Apache-2.0 | https://pypi.org/project/goedel/ |
| bloop | not stated | not stated | not stated | https://code.google.com/archive/p/bloop |

What each covers:

- FormalSystems: a Python tool for defining Hofstadter's formal systems and generating or deriving their theorems step by step; the MIU-system is the system it covers.
- tnt (Rust): runtime-validated proofs in number theory, with a deduction type that enforces the inference rules and outputs proofs as text, LaTeX, English annotations or integers; it touches Godel numbering loosely.
- validtnt: parses and validates Typographical Number Theory proofs, in Python.
- tnt.lean: a Lean formalisation of TNT (terms, formulas, substitution and inference rules as a proof type); it also covers the Propositional Calculus.
- bloop (Common Lisp): a BlooP-style bounded-loop language as Lisp macros and procedures, with number-theory functions such as primality, Goldbach checking, factorial and remainder.
- goedel: a Python library for arithmetic syntax, first-order and modal semantics, Godel numbering, proof checking, bounded proof search and a catalogue of metamathematical results.
- bloop (Google Code archive): a BlooP and FlooP compiler, listed as the only implementation in the External links of Wikipedia's article on the two languages.

Parts of this project repeat earlier work:

- The string systems (MIU, pq, tq) repeat what FormalSystems does in Python.
- BlooP and FlooP repeat the Common Lisp and Google Code implementations.
- A checker for the number-theory system repeats validtnt (Python), tnt (Rust) and tnt.lean (Lean).

Parts the search did not find in Python:

- The Propositional Calculus with the fantasy rule.
- The number-theory system in Python beyond proof validation (validtnt is the Python entry; the other number-theory entries are in Rust and Lean).
- The book's own Godel numbering joined to the number-theory system.

## Relation to the book

"Godel, Escher, Bach" is by Douglas R. Hofstadter (Basic Books, 1979).
This project contains none of its prose.
The tests use a few of the book's short formal derivations and example programs as test data, and `geb_systems.examples` holds the short formal strings and numbers of each chapter's examples, so that the code is checked against the book's own cases.
The formal systems are his.
Errors in this project's rules, grammars and programs are this project's own.

## Limits

- Whether a string is derivable in the number-theory system cannot be decided by any program.
  The checker verifies a derivation that is given; it does not search for one.
- `tnt.evaluate` examines quantifiers only up to a bound that the caller supplies.
  It returns a truth value only when that value is certain, and `None` otherwise.
- The full Godel sentence is not printed.
  The numbers and formulas it needs are far too large to write out.
- FlooP programs may never end, so `bloop.run` takes a step limit.

## Licence

MIT. See `LICENSE`.
