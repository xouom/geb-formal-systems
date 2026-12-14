"""BlooP and FlooP, the toy programming languages of chapter XIII.

A program is a chain of procedure definitions, optionally followed by calls.
Each procedure has a quoted name, a list of parameters and one outermost block::

    DEFINE PROCEDURE "DOUBLE" [N]:
    BLOCK 0: BEGIN
        OUTPUT <= N + N;
    BLOCK 0: END.

    DOUBLE [21]

The statements are:

* ``CELL(i) <= e`` and ``OUTPUT <= e``: assignment. The arrow may be written
  ``<=`` or as the Unicode double left arrow.
* ``LOOP e TIMES:`` or ``LOOP AT MOST e TIMES:`` followed by a block: the block
  runs at most ``e`` times, where ``e`` is evaluated once, before the loop starts.
* ``MU-LOOP:`` followed by a block (FlooP only): the block repeats with no ceiling.
* ``IF c, THEN: s``: runs the single statement ``s`` (often a block) when ``c`` is YES.
* ``QUIT BLOCK n``: jumps to the end of block ``n``; inside a loop whose body is
  block ``n`` this ends the current pass and the loop goes on.
* ``ABORT LOOP n``: leaves the loop whose body is block ``n``.
* ``BLOCK n: BEGIN ... BLOCK n: END``: a block. Semicolons between statements
  are optional.

Expressions are built from numerals, ``YES``, ``NO``, the parameters,
``CELL(i)``, ``OUTPUT``, calls ``NAME [e1, e2]``, ``+``, multiplication (written
with the multiplication sign or ``*``), the comparisons ``=``, ``<`` and ``>``,
and ``AND``, ``OR``, ``NOT``. Parentheses group arithmetic and braces group
conditions; either may be used for either.

A procedure whose name ends in ``?`` is a test: its OUTPUT starts as NO and it
returns YES or NO. Every other procedure returns a natural number and its
OUTPUT starts at 0. Cells start at 0 and hold natural numbers. YES and NO are
returned to Python as ``True`` and ``False``.

In both languages a procedure may call only procedures defined above it, so no
procedure can call itself. BlooP has no MU-LOOP, so every BlooP call ends.
FlooP adds MU-LOOP; whether a FlooP call ends is undecidable, so :func:`run`
takes a step limit.
"""

from __future__ import annotations

import itertools
import re
from dataclasses import dataclass, field, replace
from typing import Dict, List, Optional, Sequence, Tuple, Union

from lark import Lark, Token, Transformer, v_args
from lark.exceptions import LarkError, VisitError

GRAMMAR = r"""
start: _item*
_item: procedure | top_call | ";"

procedure: "DEFINE" "PROCEDURE" PROC_NAME "[" params? "]" ":" block "."
params: NAME ("," NAME)*
top_call: NAME "[" args? "]"

block: BLOCK_BEGIN _stmt_or_sep* BLOCK_END
_stmt_or_sep: _stmt | ";"
_stmt: assign | loop | muloop | if_stmt | quit | abort | block

assign: _target ARROW expr
_target: cell | output
loop: "LOOP" expr "TIMES" ":" block
    | "LOOP" "AT" "MOST" expr "TIMES" ":" block   -> loop_at_most
muloop: "MU-LOOP" ":" block
if_stmt: "IF" expr ","? "THEN" ":" _stmt
quit: "QUIT" "BLOCK" INT
abort: "ABORT" "LOOP" INT

?expr: expr "OR" conj                -> or_
     | conj
?conj: conj "AND" neg                -> and_
     | neg
?neg: "NOT" neg                      -> not_
    | cmp
?cmp: sum CMP sum                    -> compare
    | sum
?sum: sum "+" product                -> add
    | product
?product: product MUL atom           -> mul
        | atom
?atom: INT                           -> number
     | "YES"                         -> yes
     | "NO"                          -> no
     | cell
     | output
     | NAME                          -> param
     | NAME "[" args? "]"            -> call
     | "(" expr ")"
     | "{" expr "}"
args: expr ("," expr)*
cell: "CELL" "(" INT ")"
output: "OUTPUT"

BLOCK_BEGIN.3: /BLOCK\s+\d+\s*:\s*BEGIN\b/
BLOCK_END.3: /BLOCK\s+\d+\s*:\s*END\b/
ARROW.2: "<=" | "⇐"
CMP: "=" | "<" | ">"
MUL: "×" | "*"
PROC_NAME: /"[^"\n]+"/
NAME: /[A-Za-z][A-Za-z0-9-]*\??/

%import common.INT
%import common.WS
%ignore WS
"""

BLOOP = "bloop"
FLOOP = "floop"


class BlooPError(Exception):
    """Base class of every error this module raises about a program."""


class ParseError(BlooPError):
    """The source text does not follow the grammar."""


class CheckError(BlooPError):
    """The program follows the grammar but breaks a rule of its language."""


class RunError(BlooPError):
    """A call went wrong while running, for example a number used as YES or NO."""


class StepLimit(RunError):
    """A run used more steps than its ``max_steps`` allowed."""

    def __init__(self, max_steps: int, steps: int) -> None:
        super().__init__(f"run stopped after {steps} steps; the limit is {max_steps}")
        self.max_steps = max_steps
        self.steps = steps


# --------------------------------------------------------------------------- AST


@dataclass(frozen=True)
class Num:
    value: int


@dataclass(frozen=True)
class Bool:
    value: bool


@dataclass(frozen=True)
class Cell:
    index: int


@dataclass(frozen=True)
class Output:
    pass


@dataclass(frozen=True)
class Param:
    name: str


@dataclass(frozen=True)
class Call:
    name: str
    args: Tuple["Expr", ...]


@dataclass(frozen=True)
class BinOp:
    """A binary operation; ``op`` is one of ``+ * = < > AND OR``."""

    op: str
    left: "Expr"
    right: "Expr"


@dataclass(frozen=True)
class Not:
    operand: "Expr"


Expr = Union[Num, Bool, Cell, Output, Param, Call, BinOp, Not]


@dataclass(frozen=True)
class Assign:
    target: Union[Cell, Output]
    expr: Expr


@dataclass(frozen=True)
class Block:
    number: int
    body: Tuple["Stmt", ...]


@dataclass(frozen=True)
class Loop:
    """A bounded loop. ``at_most`` records whether the source said AT MOST."""

    ceiling: Expr
    block: Block
    at_most: bool = False


@dataclass(frozen=True)
class MuLoop:
    block: Block


@dataclass(frozen=True)
class If:
    condition: Expr
    then: "Stmt"


@dataclass(frozen=True)
class Quit:
    block: int


@dataclass(frozen=True)
class Abort:
    loop: int


Stmt = Union[Assign, Block, Loop, MuLoop, If, Quit, Abort]


@dataclass(frozen=True)
class Procedure:
    name: str
    params: Tuple[str, ...]
    block: Block

    @property
    def is_test(self) -> bool:
        """True when the procedure returns YES or NO, that is, its name ends in ``?``."""
        return self.name.endswith("?")


@dataclass(frozen=True)
class Program:
    """A checked program: its procedures in source order and its top-level calls."""

    procedures: Tuple[Procedure, ...]
    calls: Tuple[Call, ...]
    language: str

    def procedure(self, name: str) -> Procedure:
        """Return the procedure called ``name``; raise KeyError if there is none."""
        for proc in self.procedures:
            if proc.name == name:
                return proc
        raise KeyError(f"no procedure named {name!r}")


@dataclass(frozen=True)
class RunResult:
    """The value a call returned, the steps it took and the loop passes it made."""

    value: Union[int, bool]
    steps: int
    iterations: int


@dataclass(frozen=True)
class LoopBound:
    """An upper bound on the loop passes a call can make, or why none was found.

    ``bound`` is None exactly when no bound could be computed before running;
    ``reason`` then says why.
    """

    bound: Optional[int]
    reason: str


# ----------------------------------------------------------------------- parsing


def _block_number(token: Token) -> int:
    return int(re.search(r"\d+", str(token)).group())


@v_args(inline=True)
class _ToAst(Transformer):
    def start(self, *items):
        return list(items)

    def procedure(self, name, *rest):
        params: Tuple[str, ...] = ()
        if len(rest) == 2:
            params = rest[0]
        return Procedure(str(name)[1:-1], params, rest[-1])

    def params(self, *names):
        return tuple(str(n) for n in names)

    def top_call(self, name, args=()):
        return Call(str(name), tuple(args))

    def call(self, name, args=()):
        return Call(str(name), tuple(args))

    def args(self, *exprs):
        return tuple(exprs)

    def block(self, begin, *rest):
        end = rest[-1]
        first, last = _block_number(begin), _block_number(end)
        if first != last:
            raise CheckError(f"BLOCK {first}: BEGIN is closed by BLOCK {last}: END")
        return Block(first, tuple(rest[:-1]))

    def assign(self, target, _arrow, expr):
        return Assign(target, expr)

    def loop(self, ceiling, block):
        return Loop(ceiling, block, at_most=False)

    def loop_at_most(self, ceiling, block):
        return Loop(ceiling, block, at_most=True)

    def muloop(self, block):
        return MuLoop(block)

    def if_stmt(self, condition, then):
        return If(condition, then)

    def quit(self, number):
        return Quit(int(number))

    def abort(self, number):
        return Abort(int(number))

    def or_(self, left, right):
        return BinOp("OR", left, right)

    def and_(self, left, right):
        return BinOp("AND", left, right)

    def not_(self, operand):
        return Not(operand)

    def compare(self, left, op, right):
        return BinOp(str(op), left, right)

    def add(self, left, right):
        return BinOp("+", left, right)

    def mul(self, left, _op, right):
        return BinOp("*", left, right)

    def number(self, token):
        return Num(int(token))

    def yes(self):
        return Bool(True)

    def no(self):
        return Bool(False)

    def cell(self, index):
        return Cell(int(index))

    def output(self):
        return Output()

    def param(self, name):
        return Param(str(name))


_PARSER = Lark(GRAMMAR, parser="lalr", maybe_placeholders=False)


def parse(source: str, language: str = BLOOP) -> Program:
    """Parse and check ``source`` as a BlooP or FlooP program.

    ``language`` is ``"bloop"`` or ``"floop"`` (any case). Raises ParseError when
    the text does not follow the grammar and CheckError when the program breaks a
    rule of its language: MU-LOOP in BlooP, a call to a procedure that is not
    defined above the caller, a wrong number of arguments, an unknown parameter,
    a repeated block number, or a QUIT or ABORT that names no enclosing block or
    loop.
    """
    lang = language.lower()
    if lang not in (BLOOP, FLOOP):
        raise ValueError(f"language must be 'bloop' or 'floop', not {language!r}")
    try:
        tree = _PARSER.parse(source)
        items = _ToAst().transform(tree)
    except VisitError as exc:
        if isinstance(exc.orig_exc, BlooPError):
            raise exc.orig_exc from None
        raise
    except LarkError as exc:
        raise ParseError(str(exc)) from None
    procs = tuple(i for i in items if isinstance(i, Procedure))
    calls = tuple(i for i in items if isinstance(i, Call))
    program = Program(procs, calls, lang)
    _check(program)
    return program


# ---------------------------------------------------------------------- checking


def _check(program: Program) -> None:
    arity: Dict[str, int] = {}
    for proc in program.procedures:
        if proc.name in arity:
            raise CheckError(f"procedure {proc.name} is defined twice")
        if len(set(proc.params)) != len(proc.params):
            raise CheckError(f"procedure {proc.name} repeats a parameter name")
        _ProcChecker(program.language, proc, arity).check()
        arity[proc.name] = len(proc.params)
    for call in program.calls:
        _check_call(call, arity, "the top-level calls")
        for arg in call.args:
            for node in _walk_expr(arg):
                if isinstance(node, (Cell, Output, Param)):
                    raise CheckError(
                        f"a top-level call to {call.name} uses a cell, OUTPUT or a "
                        "parameter; top-level arguments must be constant"
                    )


def _check_call(call: Call, defined: Dict[str, int], where: str) -> None:
    if call.name not in defined:
        raise CheckError(
            f"{where} call {call.name}, which is not defined above; a procedure may "
            "call only procedures defined before it, so recursion is impossible"
        )
    if defined[call.name] != len(call.args):
        raise CheckError(
            f"{where} call {call.name} with {len(call.args)} arguments; it takes "
            f"{defined[call.name]}"
        )


def _walk_expr(expr: Expr):
    yield expr
    if isinstance(expr, Call):
        for arg in expr.args:
            yield from _walk_expr(arg)
    elif isinstance(expr, BinOp):
        yield from _walk_expr(expr.left)
        yield from _walk_expr(expr.right)
    elif isinstance(expr, Not):
        yield from _walk_expr(expr.operand)


@dataclass
class _ProcChecker:
    language: str
    proc: Procedure
    defined: Dict[str, int]
    numbers: set = field(default_factory=set)

    def check(self) -> None:
        self.block(self.proc.block, (), ())

    def where(self) -> str:
        return f"procedure {self.proc.name}"

    def expr(self, expr: Expr) -> None:
        for node in _walk_expr(expr):
            if isinstance(node, Param) and node.name not in self.proc.params:
                raise CheckError(f"{self.where()} uses {node.name}, which is not a parameter")
            if isinstance(node, Call):
                if node.name == self.proc.name:
                    raise CheckError(
                        f"{self.where()} calls itself; a procedure may call only "
                        "procedures defined before it"
                    )
                _check_call(node, self.defined, self.where())

    def block(self, block: Block, blocks: tuple, loops: tuple) -> None:
        if block.number in self.numbers:
            raise CheckError(f"{self.where()} uses BLOCK {block.number} twice")
        self.numbers.add(block.number)
        for stmt in block.body:
            self.stmt(stmt, blocks + (block.number,), loops)

    def stmt(self, stmt: Stmt, blocks: tuple, loops: tuple) -> None:
        if isinstance(stmt, Assign):
            self.expr(stmt.expr)
        elif isinstance(stmt, Block):
            self.block(stmt, blocks, loops)
        elif isinstance(stmt, Loop):
            self.expr(stmt.ceiling)
            self.block(stmt.block, blocks, loops + (stmt.block.number,))
        elif isinstance(stmt, MuLoop):
            if self.language == BLOOP:
                raise CheckError(
                    f"{self.where()} uses MU-LOOP, which BlooP forbids: every BlooP "
                    "loop needs a ceiling"
                )
            self.block(stmt.block, blocks, loops + (stmt.block.number,))
        elif isinstance(stmt, If):
            self.expr(stmt.condition)
            self.stmt(stmt.then, blocks, loops)
        elif isinstance(stmt, Quit):
            if stmt.block not in blocks:
                raise CheckError(
                    f"{self.where()} has QUIT BLOCK {stmt.block} outside BLOCK {stmt.block}"
                )
        elif isinstance(stmt, Abort):
            if stmt.loop not in loops:
                raise CheckError(
                    f"{self.where()} has ABORT LOOP {stmt.loop} outside any loop whose "
                    f"body is BLOCK {stmt.loop}"
                )


# ----------------------------------------------------------------------- running

_Signal = Optional[Tuple[str, int]]
Value = Union[int, bool]


def _check_args(proc: Procedure, args: Sequence[int]) -> Tuple[int, ...]:
    args = tuple(args)
    if len(args) != len(proc.params):
        raise ValueError(f"{proc.name} takes {len(proc.params)} arguments, not {len(args)}")
    for a in args:
        if isinstance(a, bool) or not isinstance(a, int) or a < 0:
            raise ValueError(f"arguments must be natural numbers, not {a!r}")
    return args


@dataclass
class _Frame:
    proc: Procedure
    params: Dict[str, int]
    cells: Dict[int, int]
    output: Value


class _Machine:
    """Runs procedures and counts steps and loop passes.

    One step is charged for each statement executed, each operator applied, each
    procedure call and each loop pass.
    """

    def __init__(self, program: Program, max_steps: Optional[int]) -> None:
        self.program = program
        self.max_steps = max_steps
        self.steps = 0
        self.iterations = 0

    def tick(self) -> None:
        self.steps += 1
        if self.max_steps is not None and self.steps > self.max_steps:
            raise StepLimit(self.max_steps, self.steps)

    def call(self, proc: Procedure, args: Tuple[int, ...]) -> Value:
        self.tick()
        frame = _Frame(proc, dict(zip(proc.params, args)), {}, False if proc.is_test else 0)
        self.block(proc.block, frame)
        return frame.output

    def block(self, block: Block, frame: _Frame) -> _Signal:
        for stmt in block.body:
            signal = self.stmt(stmt, frame)
            if signal is not None:
                return None if signal == ("QUIT", block.number) else signal
        return None

    def loop_body(self, block: Block, frame: _Frame) -> Tuple[bool, _Signal]:
        """Run one pass; return (stop the loop, signal to pass outward)."""
        self.tick()
        self.iterations += 1
        signal = self.block(block, frame)
        if signal is None:
            return False, None
        if signal == ("ABORT", block.number):
            return True, None
        return True, signal

    def stmt(self, stmt: Stmt, frame: _Frame) -> _Signal:
        self.tick()
        if isinstance(stmt, Assign):
            value = self.expr(stmt.expr, frame)
            if isinstance(stmt.target, Cell):
                if isinstance(value, bool):
                    raise RunError(f"{frame.proc.name} puts YES or NO into a cell")
                frame.cells[stmt.target.index] = value
            else:
                if frame.proc.is_test != isinstance(value, bool):
                    kind = "YES or NO" if frame.proc.is_test else "a number"
                    raise RunError(f"the OUTPUT of {frame.proc.name} must be {kind}")
                frame.output = value
            return None
        if isinstance(stmt, Block):
            return self.block(stmt, frame)
        if isinstance(stmt, Loop):
            count = self.number(stmt.ceiling, frame, "a loop ceiling")
            for _ in range(count):
                stop, signal = self.loop_body(stmt.block, frame)
                if stop:
                    return signal
            return None
        if isinstance(stmt, MuLoop):
            while True:
                stop, signal = self.loop_body(stmt.block, frame)
                if stop:
                    return signal
        if isinstance(stmt, If):
            if self.truth(stmt.condition, frame):
                return self.stmt(stmt.then, frame)
            return None
        if isinstance(stmt, Quit):
            return ("QUIT", stmt.block)
        if isinstance(stmt, Abort):
            return ("ABORT", stmt.loop)
        raise TypeError(f"unknown statement {stmt!r}")

    def number(self, expr: Expr, frame: _Frame, what: str) -> int:
        value = self.expr(expr, frame)
        if isinstance(value, bool):
            raise RunError(f"{frame.proc.name} uses YES or NO as {what}")
        return value

    def truth(self, expr: Expr, frame: _Frame) -> bool:
        value = self.expr(expr, frame)
        if not isinstance(value, bool):
            raise RunError(f"{frame.proc.name} uses a number as a condition")
        return value

    def expr(self, expr: Expr, frame: _Frame) -> Value:
        if isinstance(expr, Num):
            return expr.value
        if isinstance(expr, Bool):
            return expr.value
        if isinstance(expr, Cell):
            return frame.cells.get(expr.index, 0)
        if isinstance(expr, Output):
            return frame.output
        if isinstance(expr, Param):
            return frame.params[expr.name]
        if isinstance(expr, Call):
            args = tuple(self.number(a, frame, "an argument") for a in expr.args)
            return self.call(self.program.procedure(expr.name), args)
        if isinstance(expr, Not):
            value = self.truth(expr.operand, frame)
            self.tick()
            return not value
        if isinstance(expr, BinOp):
            if expr.op in ("AND", "OR"):
                left = self.truth(expr.left, frame)
                right = self.truth(expr.right, frame)
                self.tick()
                return (left and right) if expr.op == "AND" else (left or right)
            if expr.op == "=":
                left, right = self.expr(expr.left, frame), self.expr(expr.right, frame)
                if isinstance(left, bool) != isinstance(right, bool):
                    raise RunError(f"{frame.proc.name} compares a number with YES or NO")
                self.tick()
                return left == right
            left = self.number(expr.left, frame, f"an operand of {expr.op}")
            right = self.number(expr.right, frame, f"an operand of {expr.op}")
            self.tick()
            if expr.op == "+":
                return left + right
            if expr.op == "*":
                return left * right
            if expr.op == "<":
                return left < right
            return left > right
        raise TypeError(f"unknown expression {expr!r}")


def execute(
    program: Program, name: str, args: Sequence[int], max_steps: Optional[int] = None
) -> RunResult:
    """Call procedure ``name`` with ``args`` and report its value, steps and loop passes.

    Raises StepLimit when ``max_steps`` is given and the run needs more steps.
    """
    proc = program.procedure(name)
    machine = _Machine(program, max_steps)
    value = machine.call(proc, _check_args(proc, args))
    return RunResult(value, machine.steps, machine.iterations)


def run(
    program: Program, name: str, args: Sequence[int], max_steps: Optional[int] = None
) -> Value:
    """Call procedure ``name`` with ``args`` and return its OUTPUT.

    Tests return True for YES and False for NO. Raises StepLimit when
    ``max_steps`` is given and the run needs more steps.
    """
    return execute(program, name, args, max_steps).value


def run_calls(program: Program, max_steps: Optional[int] = None) -> List[Value]:
    """Evaluate the program's top-level calls in order and return their values.

    ``max_steps`` limits each call separately.
    """
    values: List[Value] = []
    for call in program.calls:
        machine = _Machine(program, max_steps)
        frame = _Frame(Procedure("", (), Block(0, ())), {}, {}, 0)
        values.append(machine.expr(call, frame))
    return values


# ------------------------------------------------------------------ loop bounds


@dataclass(frozen=True)
class _Range:
    """Every natural number from ``lo`` to ``hi``; ``hi`` None means no upper limit."""

    lo: int
    hi: Optional[int]

    @property
    def exact(self) -> bool:
        return self.lo == self.hi


_AbsValue = Union[_Range, frozenset, None]  # None: nothing is known
_BOTH = frozenset({True, False})


def _join_values(a: _AbsValue, b: _AbsValue) -> _AbsValue:
    if isinstance(a, _Range) and isinstance(b, _Range):
        hi = None if a.hi is None or b.hi is None else max(a.hi, b.hi)
        return _Range(min(a.lo, b.lo), hi)
    if isinstance(a, frozenset) and isinstance(b, frozenset):
        return a | b
    return None


@dataclass(frozen=True)
class _State:
    cells: Tuple[Tuple[int, _AbsValue], ...]
    output: _AbsValue
    iters: int

    def cell(self, index: int) -> _AbsValue:
        return dict(self.cells).get(index, _Range(0, 0))

    def set_cell(self, index: int, value: _AbsValue) -> "_State":
        cells = dict(self.cells)
        cells[index] = value
        return replace(self, cells=tuple(sorted(cells.items())))

    def values(self) -> tuple:
        return (self.cells, self.output)


def _join(a: Optional[_State], b: Optional[_State]) -> Optional[_State]:
    if a is None:
        return b
    if b is None:
        return a
    keys = set(dict(a.cells)) | set(dict(b.cells))
    cells = tuple(sorted((k, _join_values(a.cell(k), b.cell(k))) for k in keys))
    return _State(cells, _join_values(a.output, b.output), max(a.iters, b.iters))


@dataclass
class _Flow:
    normal: Optional[_State]
    signals: Dict[Tuple[str, int], _State] = field(default_factory=dict)

    def add_signals(self, signals: Dict[Tuple[str, int], _State]) -> None:
        for key, state in signals.items():
            self.signals[key] = _join(self.signals.get(key), state)


class _Unbounded(Exception):
    pass


def _more(state: Optional[_State], extra: int) -> Optional[_State]:
    return None if state is None else replace(state, iters=state.iters + extra)


class _BoundAnalyzer:
    """Computes loop-pass bounds from loop ceilings alone.

    Every IF is assumed able to go either way and every loop able to stop after
    any number of passes up to its ceiling, so the result holds whatever the
    conditions turn out to be. Cell values are tracked as ranges; a ceiling must
    have a finite upper end before its loop starts. Calls whose arguments are
    known exactly are evaluated by running them; calls whose arguments lie in
    small ranges are evaluated for every combination.
    """

    def __init__(self, program: Program, enumeration_limit: int, work_limit: int) -> None:
        self.program = program
        self.enumeration_limit = enumeration_limit
        self.work_limit = work_limit
        self.work = 0
        self.memo: Dict[Tuple[str, Tuple[int, ...]], Tuple[int, Value]] = {}

    def call_exact(self, name: str, args: Tuple[int, ...]) -> Tuple[int, Value]:
        key = (name, args)
        if key not in self.memo:
            proc = self.program.procedure(name)
            bound = self.procedure(proc, args)
            value = run(self.program, name, args)
            self.memo[key] = (bound, value)
        return self.memo[key]

    def procedure(self, proc: Procedure, args: Tuple[int, ...]) -> int:
        start = _State((), _Range(0, 0) if not proc.is_test else frozenset({False}), 0)
        params = {p: _Range(a, a) for p, a in zip(proc.params, args)}
        flow = self.block(proc.block, start, proc, params)
        best = 0 if flow.normal is None else flow.normal.iters
        for state in flow.signals.values():
            best = max(best, state.iters)
        return best

    def expr(self, expr: Expr, state: _State, proc: Procedure, params) -> Tuple[_AbsValue, int]:
        if isinstance(expr, Num):
            return _Range(expr.value, expr.value), 0
        if isinstance(expr, Bool):
            return frozenset({expr.value}), 0
        if isinstance(expr, Cell):
            return state.cell(expr.index), 0
        if isinstance(expr, Output):
            return state.output, 0
        if isinstance(expr, Param):
            return params[expr.name], 0
        if isinstance(expr, Not):
            _, extra = self.expr(expr.operand, state, proc, params)
            return _BOTH, extra
        if isinstance(expr, BinOp):
            left, e1 = self.expr(expr.left, state, proc, params)
            right, e2 = self.expr(expr.right, state, proc, params)
            if expr.op not in ("+", "*"):
                return _BOTH, e1 + e2
            if not (isinstance(left, _Range) and isinstance(right, _Range)):
                return None, e1 + e2
            if expr.op == "+":
                lo = left.lo + right.lo
                hi = None if left.hi is None or right.hi is None else left.hi + right.hi
            else:
                lo = left.lo * right.lo
                if left.hi == 0 or right.hi == 0:
                    hi = 0
                elif left.hi is None or right.hi is None:
                    hi = None
                else:
                    hi = left.hi * right.hi
            return _Range(lo, hi), e1 + e2
        if isinstance(expr, Call):
            return self.call(expr, state, proc, params)
        raise TypeError(f"unknown expression {expr!r}")

    def call(self, expr: Call, state: _State, proc: Procedure, params) -> Tuple[_AbsValue, int]:
        ranges = []
        extra = 0
        for arg in expr.args:
            value, more = self.expr(arg, state, proc, params)
            extra += more
            if not isinstance(value, _Range) or value.hi is None:
                raise _Unbounded(
                    f"in procedure {proc.name}, an argument of {expr.name} has no upper "
                    "limit that can be known before running"
                )
            ranges.append(value)
        size = 1
        for r in ranges:
            size *= r.hi - r.lo + 1
        if size > self.enumeration_limit:
            raise _Unbounded(
                f"in procedure {proc.name}, the arguments of {expr.name} can take {size} "
                f"combinations of values, more than the limit of {self.enumeration_limit}"
            )
        worst = 0
        result: _AbsValue = None
        first = True
        for combo in itertools.product(*(range(r.lo, r.hi + 1) for r in ranges)):
            bound, value = self.call_exact(expr.name, tuple(combo))
            worst = max(worst, bound)
            av = frozenset({value}) if isinstance(value, bool) else _Range(value, value)
            result = av if first else _join_values(result, av)
            first = False
        return result, extra + worst

    def block(self, block: Block, state: _State, proc: Procedure, params) -> _Flow:
        flow = _Flow(state)
        for stmt in block.body:
            if flow.normal is None:
                break
            step = self.stmt(stmt, flow.normal, proc, params)
            flow.normal = step.normal
            flow.add_signals(step.signals)
        quit_state = flow.signals.pop(("QUIT", block.number), None)
        flow.normal = _join(flow.normal, quit_state)
        return flow

    def stmt(self, stmt: Stmt, state: _State, proc: Procedure, params) -> _Flow:
        if isinstance(stmt, Assign):
            value, extra = self.expr(stmt.expr, state, proc, params)
            state = _more(state, extra)
            if isinstance(stmt.target, Cell):
                return _Flow(state.set_cell(stmt.target.index, value))
            return _Flow(replace(state, output=value))
        if isinstance(stmt, Block):
            return self.block(stmt, state, proc, params)
        if isinstance(stmt, If):
            _, extra = self.expr(stmt.condition, state, proc, params)
            state = _more(state, extra)
            taken = self.stmt(stmt.then, state, proc, params)
            return _Flow(_join(state, taken.normal), dict(taken.signals))
        if isinstance(stmt, Quit):
            return _Flow(None, {("QUIT", stmt.block): state})
        if isinstance(stmt, Abort):
            return _Flow(None, {("ABORT", stmt.loop): state})
        if isinstance(stmt, MuLoop):
            raise _Unbounded(
                f"in procedure {proc.name}, BLOCK {stmt.block.number} is the body of a "
                "MU-LOOP, which has no ceiling"
            )
        if isinstance(stmt, Loop):
            return self.loop(stmt, state, proc, params)
        raise TypeError(f"unknown statement {stmt!r}")

    def loop(self, stmt: Loop, state: _State, proc: Procedure, params) -> _Flow:
        ceiling, extra = self.expr(stmt.ceiling, state, proc, params)
        number = stmt.block.number
        if not isinstance(ceiling, _Range) or ceiling.hi is None:
            raise _Unbounded(
                f"in procedure {proc.name}, the ceiling of the loop over BLOCK {number} "
                "has no upper limit that can be known before the loop starts"
            )
        current = _more(state, extra)
        result = _Flow(current)
        passes = 0
        while passes < ceiling.hi:
            self.work += 1
            if self.work > self.work_limit:
                raise _Unbounded(
                    f"computing the bound needs more than {self.work_limit} loop passes "
                    "of analysis"
                )
            before = current
            body = self.block(stmt.block, _more(current, 1), proc, params)
            aborted = body.signals.pop(("ABORT", number), None)
            result.normal = _join(result.normal, aborted)
            result.add_signals(body.signals)
            if body.normal is None:
                break
            current = body.normal
            passes += 1
            result.normal = _join(result.normal, current)
            if current.values() == before.values() and passes < ceiling.hi:
                # Every later pass starts from the same values, so it costs the same.
                growth = (current.iters - before.iters) * (ceiling.hi - passes)
                result.normal = _more(result.normal, growth)
                result.signals = {k: _more(v, growth) for k, v in result.signals.items()}
                break
        return result


def loop_bound(
    program: Program,
    name: str,
    args: Sequence[int],
    enumeration_limit: int = 1000,
    work_limit: int = 100_000,
) -> LoopBound:
    """Bound the loop passes a call can make, using the loop ceilings only.

    The count covers the loops of the called procedure and of every procedure it
    calls, and is never less than the ``iterations`` that :func:`execute` reports
    for the same call. The bound is found without running the called procedure
    itself; procedures it calls with known arguments are run to learn their
    values. When no bound can be found, ``bound`` is None and ``reason`` names the
    obstacle: a MU-LOOP, a ceiling with no known upper limit, a call whose
    arguments take more than ``enumeration_limit`` combinations of values, or an
    analysis longer than ``work_limit`` loop passes.
    """
    proc = program.procedure(name)
    checked = _check_args(proc, args)
    analyzer = _BoundAnalyzer(program, enumeration_limit, work_limit)
    try:
        bound = analyzer.procedure(proc, checked)
    except _Unbounded as exc:
        return LoopBound(None, str(exc))
    return LoopBound(bound, "every loop ceiling has a known upper limit before its loop starts")
