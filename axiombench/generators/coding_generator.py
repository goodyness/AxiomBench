"""Coding Generator for AxiomBench.

Generates code-tracing and output-prediction tasks across four patterns:
  - recursive              (factorial function)
  - iterative_accumulator  (sum of range)
  - list_comprehension     (squares of even numbers)
  - string_manipulation    (reverse and uppercase)

All code parameters are derived directly from the internal CodingStructure;
no values are invented during prompt rendering (Requirement 4.1).
"""

import random
from dataclasses import dataclass, field
from typing import Any, Literal

from axiombench.generators.base import BaseGenerator, InternalStructure

# Supported code patterns
CODE_PATTERNS = (
    "recursive",
    "iterative_accumulator",
    "list_comprehension",
    "string_manipulation",
    "matrix_pathfinder",
    "cellular_automata",
    "custom_vm",
    "stack_vm",
)

# Fixed word pool for string_manipulation pattern
_WORD_POOL = [
    "python",
    "benchmark",
    "axiom",
    "generator",
    "solver",
    "verifier",
    "dataset",
    "sandbox",
    "template",
    "structure",
]

# Code templates — use str.format() with named placeholders
_TEMPLATES: dict[str, str] = {
    "recursive": (
        "def factorial(n):\n"
        "    if n <= 1:\n"
        "        return 1\n"
        "    return n * factorial(n - 1)\n"
        "print(factorial({n}))"
    ),
    "iterative_accumulator": (
        "total = 0\n"
        "for i in range({start}, {end}):\n"
        "    total += i\n"
        "print(total)"
    ),
    "list_comprehension": (
        "result = [x**2 for x in range({n}) if x % 2 == 0]\n"
        "print(result)"
    ),
    "string_manipulation": (
        's = "{text}"\n'
        "print(s[::-1].upper())"
    ),
    "matrix_pathfinder": (
        "def solve_grid(grid, start, end, keys_needed):\n"
        "    rows, cols = len(grid), len(grid[0])\n"
        "    best_path = []\n"
        "    \n"
        "    def dfs(r, c, keys_held, path):\n"
        "        nonlocal best_path\n"
        "        if r < 0 or r >= rows or c < 0 or c >= cols or grid[r][c] == '#':\n"
        "            return\n"
        "        if (r, c) in path:\n"
        "            return\n"
        "        \n"
        "        cell = grid[r][c]\n"
        "        new_keys = set(keys_held)\n"
        "        if cell.islower():\n"
        "            new_keys.add(cell)\n"
        "        if cell.isupper() and cell not in ('S', 'E') and cell.lower() not in new_keys:\n"
        "            return\n"
        "            \n"
        "        new_path = path + [(r, c)]\n"
        "        if (r, c) == end:\n"
        "            if new_keys.issuperset(keys_needed):\n"
        "                if not best_path or len(new_path) < len(best_path):\n"
        "                    best_path = new_path\n"
        "            return\n"
        "            \n"
        "        for dr, dc in [(-1, 0), (1, 0), (0, -1), (0, 1)]:\n"
        "            dfs(r + dr, c + dc, new_keys, new_path)\n"
        "            \n"
        "    dfs(start[0], start[1], set(), [])\n"
        "    return best_path\n"
        "\n"
        "grid = {grid}\n"
        "start = {start}\n"
        "end = {end}\n"
        "keys = {keys}\n"
        "print(solve_grid(grid, start, end, keys))"
    ),
    "cellular_automata": (
        "def step(state, rule_bin):\n"
        "    next_state = [0] * len(state)\n"
        "    for i in range(len(state)):\n"
        "        left = state[i - 1] if i > 0 else 0\n"
        "        center = state[i]\n"
        "        right = state[i + 1] if i < len(state) - 1 else 0\n"
        "        pattern = (left << 2) | (center << 1) | right\n"
        "        next_state[i] = (rule_bin >> pattern) & 1\n"
        "    return next_state\n"
        "\n"
        "state = {initial_state}\n"
        "rule = {rule}\n"
        "for _ in range({steps}):\n"
        "    state = step(state, rule)\n"
        "print(state)"
    ),
    "custom_vm": (
        "class CollatzVM:\n"
        "    def __init__(self, program):\n"
        "        self.program = program\n"
        "        self.registers = [0] * 5\n"
        "        self.pc = 0\n"
        "        \n"
        "    def execute(self):\n"
        "        steps = 0\n"
        "        while self.pc < len(self.program) and steps < 1000:\n"
        "            inst, *args = self.program[self.pc]\n"
        "            if inst == 'LOAD':\n"
        "                self.registers[args[0]] = args[1]\n"
        "            elif inst == 'ADD_CONST':\n"
        "                self.registers[args[0]] += args[1]\n"
        "            elif inst == 'MUL_CONST':\n"
        "                self.registers[args[0]] *= args[1]\n"
        "            elif inst == 'DIV2':\n"
        "                self.registers[args[0]] = self.registers[args[1]] // 2\n"
        "            elif inst == 'MOD2':\n"
        "                self.registers[args[0]] = self.registers[args[1]] % 2\n"
        "            elif inst == 'JEQ':\n"
        "                if self.registers[args[0]] == self.registers[args[1]]:\n"
        "                    self.pc = args[2]\n"
        "                    continue\n"
        "            elif inst == 'JNZ':\n"
        "                if self.registers[args[0]] != 0:\n"
        "                    self.pc = args[1]\n"
        "                    continue\n"
        "            elif inst == 'JMP':\n"
        "                self.pc = args[0]\n"
        "                continue\n"
        "            self.pc += 1\n"
        "            steps += 1\n"
        "        return self.registers[1]\n"
        "\n"
        "program = [\n"
        "    ('LOAD', 2, 1),\n"
        "    ('LOAD', 3, {n}),\n"
        "    ('JEQ', 3, 2, 11),\n"
        "    ('ADD_CONST', 1, 1),\n"
        "    ('MOD2', 4, 3),\n"
        "    ('JNZ', 4, 8),\n"
        "    ('DIV2', 3, 3),\n"
        "    ('JMP', 2),\n"
        "    ('MUL_CONST', 3, 3),\n"
        "    ('ADD_CONST', 3, 1),\n"
        "    ('JMP', 2)\n"
        "]\n"
        "vm = CollatzVM(program)\n"
        "print(vm.execute())"
    ),
    "stack_vm": (
        "class StackVM:\n"
        "    def __init__(self, program, initial_stack):\n"
        "        self.program = program\n"
        "        self.stack = list(initial_stack)\n"
        "        self.call_stack = []\n"
        "        self.pc = 0\n"
        "        \n"
        "    def execute(self):\n"
        "        steps = 0\n"
        "        while self.pc < len(self.program) and steps < 1000:\n"
        "            inst, *args = self.program[self.pc]\n"
        "            if inst == 'PUSH':\n"
        "                self.stack.append(args[0])\n"
        "            elif inst == 'POP':\n"
        "                self.stack.pop()\n"
        "            elif inst == 'ADD':\n"
        "                b = self.stack.pop()\n"
        "                a = self.stack.pop()\n"
        "                self.stack.append(a + b)\n"
        "            elif inst == 'SUB':\n"
        "                b = self.stack.pop()\n"
        "                a = self.stack.pop()\n"
        "                self.stack.append(a - b)\n"
        "            elif inst == 'DUP':\n"
        "                self.stack.append(self.stack[-1])\n"
        "            elif inst == 'SWAP':\n"
        "                self.stack[-1], self.stack[-2] = self.stack[-2], self.stack[-1]\n"
        "            elif inst == 'JNZ':\n"
        "                val = self.stack.pop()\n"
        "                if val != 0:\n"
        "                    self.pc = args[0]\n"
        "                    continue\n"
        "            elif inst == 'CALL':\n"
        "                self.call_stack.append(self.pc + 1)\n"
        "                self.pc = args[0]\n"
        "                continue\n"
        "            elif inst == 'RET':\n"
        "                self.pc = self.call_stack.pop()\n"
        "                continue\n"
        "            elif inst == 'JMP':\n"
        "                self.pc = args[0]\n"
        "                continue\n"
        "            self.pc += 1\n"
        "            steps += 1\n"
        "        return self.stack\n"
        "\n"
        "program = [\n"
        "    ('CALL', 3),\n"
        "    ('JMP', 15),\n"
        "    ('JMP', 15),\n"
        "    ('DUP',),\n"
        "    ('PUSH', 1),\n"
        "    ('SUB',),\n"
        "    ('JNZ', 9),\n"
        "    ('RET',),\n"
        "    ('RET',),\n"
        "    ('DUP',),\n"
        "    ('PUSH', 1),\n"
        "    ('SUB',),\n"
        "    ('CALL', 3),\n"
        "    ('ADD',),\n"
        "    ('RET',)\n"
        "]\n"
        "vm = StackVM(program, [{n}])\n"
        "print(vm.execute())"
    ),
}

# Template IDs (one per pattern for Phase 1)
_TEMPLATE_IDS: dict[str, str] = {
    "recursive": "factorial_v1",
    "iterative_accumulator": "sum_of_range_v1",
    "list_comprehension": "squares_of_evens_v1",
    "string_manipulation": "reverse_uppercase_v1",
    "matrix_pathfinder": "grid_dfs_v1",
    "cellular_automata": "automata_1d_v1",
    "custom_vm": "collatz_vm_v1",
    "stack_vm": "recursive_stack_vm_v1",
}


@dataclass
class CodingStructure(InternalStructure):
    """Internal structure for a coding task."""

    pattern: Literal[
        "recursive",
        "iterative_accumulator",
        "list_comprehension",
        "string_manipulation",
        "matrix_pathfinder",
        "cellular_automata",
        "custom_vm",
        "stack_vm",
    ]
    template_id: str
    params: dict[str, Any] = field(default_factory=dict)
    rendered_code: str = field(default="")  # set after render_prompt is called


class CodingGenerator(BaseGenerator):
    """Generates coding benchmark tasks from parameterized templates."""

    category = "coding"

    def generate_structure(self, **params) -> CodingStructure:
        """Sample a code pattern and build the corresponding CodingStructure.

        An optional ``pattern`` keyword argument can pin the pattern for testing.
        All other parameters are sampled randomly.

        After building the structure, ``render_prompt`` is called internally so
        that ``rendered_code`` is populated before the structure is returned.
        """
        pattern: str = params.get("pattern") or random.choice(CODE_PATTERNS)

        if pattern == "recursive":
            structure = self._build_recursive()
        elif pattern == "iterative_accumulator":
            structure = self._build_iterative_accumulator()
        elif pattern == "list_comprehension":
            structure = self._build_list_comprehension()
        elif pattern == "string_manipulation":
            structure = self._build_string_manipulation()
        elif pattern == "matrix_pathfinder":
            structure = self._build_matrix_pathfinder()
        elif pattern == "cellular_automata":
            structure = self._build_cellular_automata()
        elif pattern == "custom_vm":
            structure = self._build_custom_vm()
        elif pattern == "stack_vm":
            structure = self._build_stack_vm()
        else:
            raise ValueError(f"Unknown pattern: {pattern!r}")

        # Populate rendered_code immediately so the structure is self-contained
        structure.rendered_code = self.render_prompt(structure)
        return structure

    # ------------------------------------------------------------------
    # Private builders — one per pattern
    # ------------------------------------------------------------------

    def _build_recursive(self) -> CodingStructure:
        """Build a recursive factorial structure.

        n ∈ [3, 10]
        """
        n = random.randint(3, 10)
        return CodingStructure(
            pattern="recursive",
            template_id=_TEMPLATE_IDS["recursive"],
            params={"n": n},
        )

    def _build_iterative_accumulator(self) -> CodingStructure:
        """Build an iterative accumulator (sum of range) structure.

        start ∈ [1, 20], end ∈ [start+5, start+50]
        """
        start = random.randint(1, 20)
        end = random.randint(start + 5, start + 50)
        return CodingStructure(
            pattern="iterative_accumulator",
            template_id=_TEMPLATE_IDS["iterative_accumulator"],
            params={"start": start, "end": end},
        )

    def _build_list_comprehension(self) -> CodingStructure:
        """Build a list comprehension (squares of even numbers) structure.

        n ∈ [5, 20]
        """
        n = random.randint(5, 20)
        return CodingStructure(
            pattern="list_comprehension",
            template_id=_TEMPLATE_IDS["list_comprehension"],
            params={"n": n},
        )

    def _build_string_manipulation(self) -> CodingStructure:
        """Build a string manipulation (reverse and uppercase) structure.

        text is a random word from the fixed pool.
        """
        text = random.choice(_WORD_POOL)
        return CodingStructure(
            pattern="string_manipulation",
            template_id=_TEMPLATE_IDS["string_manipulation"],
            params={"text": text},
        )

    def _build_matrix_pathfinder(self) -> CodingStructure:
        """Build a grid pathfinding structure."""
        grid_templates = [
            (
                [
                    "S.a.",
                    ".#.A",
                    ".#..",
                    "..bE"
                ],
                (0, 0),
                (3, 3),
                ["a"]
            ),
            (
                [
                    "S..a",
                    "##.A",
                    "E..b",
                    "##.."
                ],
                (0, 0),
                (2, 0),
                ["a", "b"]
            ),
            (
                [
                    "S.#.",
                    "a.#E",
                    ".A.b",
                    "...."
                ],
                (0, 0),
                (1, 3),
                ["a"]
            ),
            (
                [
                    "S.a.",
                    "##A#",
                    "E..b",
                    "...."
                ],
                (0, 0),
                (2, 0),
                ["a"]
            ),
        ]
        grid, start, end, keys = random.choice(grid_templates)
        return CodingStructure(
            pattern="matrix_pathfinder",
            template_id=_TEMPLATE_IDS["matrix_pathfinder"],
            params={"grid": grid, "start": start, "end": end, "keys": keys},
        )

    def _build_cellular_automata(self) -> CodingStructure:
        """Build a cellular automata structure."""
        rule = random.choice([30, 90, 110, 126])
        length = random.randint(6, 9)
        initial_state = [0] * length
        for _ in range(random.randint(1, 3)):
            initial_state[random.randint(0, length - 1)] = 1
        steps = random.randint(3, 5)
        return CodingStructure(
            pattern="cellular_automata",
            template_id=_TEMPLATE_IDS["cellular_automata"],
            params={"initial_state": initial_state, "rule": rule, "steps": steps},
        )

    def _build_custom_vm(self) -> CodingStructure:
        """Build a custom Collatz VM register-machine structure."""
        n = random.randint(6, 12)
        return CodingStructure(
            pattern="custom_vm",
            template_id=_TEMPLATE_IDS["custom_vm"],
            params={"n": n},
        )

    def _build_stack_vm(self) -> CodingStructure:
        """Build a custom recursive Stack VM structure."""
        n = random.randint(3, 7)
        return CodingStructure(
            pattern="stack_vm",
            template_id=_TEMPLATE_IDS["stack_vm"],
            params={"n": n},
        )

    # ------------------------------------------------------------------
    # Prompt rendering — the prompt IS the code for coding tasks
    # ------------------------------------------------------------------

    def render_prompt(self, structure: CodingStructure) -> str:  # type: ignore[override]
        """Render the code string from the template and params.

        For coding tasks the prompt IS the code snippet — the model is asked
        to predict the output of the code.  All parameters are derived from
        ``structure.params``; no value is invented here (Requirement 4.1).

        Also updates ``structure.rendered_code`` as a side-effect so the
        CodingStructure remains self-consistent after this call.
        """
        template = _TEMPLATES[structure.pattern]
        code = template.format(**structure.params)
        structure.rendered_code = code
        return code

    # ------------------------------------------------------------------
    # Difficulty inputs
    # ------------------------------------------------------------------

    def get_difficulty_inputs(self, structure: CodingStructure) -> dict[str, Any]:  # type: ignore[override]
        """Return raw inputs for the DifficultyScorerProtocol.

        Includes ``pattern`` and ``params`` so the scorer can derive call
        depth, operation count, and control-flow complexity (Requirement 4.10).
        """
        return {
            "pattern": structure.pattern,
            "params": structure.params,
        }
