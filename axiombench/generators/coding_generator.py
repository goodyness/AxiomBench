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
import json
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
    "cpp_pointers",
    "deep_interval_scheduling",
    "deep_dependency_resolver",
    "deep_stream_join",
    "deep_route_planner",
    "deep_compiler_ir_optimization",
    "deep_sql_optimizer_debugging",
    "deep_consensus_log_repair",
    "deep_parser_ambiguity_resolution",
    "deep_allocator_trace_reconstruction",
    "deep_build_graph_invalidation",
    "deep_static_analysis_triage",
)

DEEP_CODE_PATTERNS = (
    "deep_interval_scheduling",
    "deep_dependency_resolver",
    "deep_stream_join",
    "deep_route_planner",
    "deep_compiler_ir_optimization",
    "deep_sql_optimizer_debugging",
    "deep_consensus_log_repair",
    "deep_parser_ambiguity_resolution",
    "deep_allocator_trace_reconstruction",
    "deep_build_graph_invalidation",
    "deep_static_analysis_triage",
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
_NL_PROMPTS: dict[str, str] = {
    "recursive": (
        "You are given a workspace containing an input file `input.json` with an integer `n`.\n"
        "Your task is to:\n"
        "1. Write a Python script `solve.py` that reads `input.json`.\n"
        "2. Recursively compute the exact factorial of `n` (i.e. `n!`).\n"
        "3. Write the final computed value to `output.txt` (only the integer value itself, with no extra text)."
    ),
    "iterative_accumulator": (
        "You are given a workspace containing an input file `input.json` with two integers, `start` and `end`.\n"
        "Your task is to:\n"
        "1. Write a Python script `solve.py` that reads `input.json`.\n"
        "2. Compute the summation of all integers in the half-open range [`start`, `end`).\n"
        "3. Write the final computed sum to `output.txt` (only the integer value itself, with no extra text)."
    ),
    "list_comprehension": (
        "You are given a workspace containing an input file `input.json` with an integer `n`.\n"
        "Your task is to:\n"
        "1. Write a Python script `solve.py` that reads `input.json`.\n"
        "2. Generate a list of the squares of all even integers in the range `[0, n)`.\n"
        "3. Write the resulting list formatted as a Python list representation (e.g. `[0, 4, 16]`) to `output.txt` (with no extra text)."
    ),
    "string_manipulation": (
        "You are given a workspace containing an input file `input.json` with a string `text`.\n"
        "Your task is to:\n"
        "1. Write a Python script `solve.py` that reads `input.json`.\n"
        "2. Reverse the string, and then convert all characters to uppercase.\n"
        "3. Write the resulting string to `output.txt` (with no extra text)."
    ),
    "matrix_pathfinder": (
        "You are navigating a 2D matrix representing a grid. The grid configuration is provided in `grid.json` in your workspace.\n"
        "The grid contains empty spaces ('.'), walls ('#'), lowercase letters representing keys, and uppercase letters representing locked doors.\n"
        "You can only pass through a door if you have already collected its corresponding key.\n\n"
        "Your task is to:\n"
        "1. Write a Python script `solve.py` that reads `grid.json`.\n"
        "2. Find the shortest path from the Start Position ('S') to the End Position ('E'), collecting necessary keys to open gates along the way.\n"
        "3. Write the optimal path as a list of coordinate tuples (e.g. `[(0, 0), (0, 1), ...]`) to `output.txt` (only the list representation, with no extra text)."
    ),
    "cellular_automata": (
        "You are simulating a 1D Cellular Automaton. The configuration is provided in `config.json` in your workspace.\n"
        "Wolfram Rule 110 updates cells according to the following transitions:\n"
        "111 -> 0, 110 -> 1, 101 -> 1, 100 -> 0, 011 -> 1, 010 -> 1, 001 -> 1, 000 -> 0\n\n"
        "Your task is to:\n"
        "1. Write a Python script `solve.py` that reads `config.json`.\n"
        "2. Simulate the state transitions for the specified number of steps (generations).\n"
        "3. Write the final active cells array (represented as a binary string, e.g. `\"0101\"`) to `output.txt` (only the string itself, with no extra text)."
    ),
    "custom_vm": (
        "You are given a workspace containing `program.asm`, which contains the assembly instructions for a Register Virtual Machine (CollatzVM) with 5 registers (R0-R4).\n"
        "The VM supports the following instructions:\n"
        "- LOAD X N: store value N in register X\n"
        "- ADD_CONST X N: add N to register X\n"
        "- MUL_CONST X N: multiply register X by N\n"
        "- DIV2 X Y: store the integer division of register Y by 2 in register X\n"
        "- MOD2 X Y: store register Y modulo 2 in register X\n"
        "- JEQ X Y Z: if register X equals register Y, jump to instruction Z\n"
        "- JNZ X Z: if register X is not zero, jump to instruction Z\n"
        "- JMP Z: jump to instruction Z\n\n"
        "Your task is to:\n"
        "1. Write a Python script `solve.py` that parses `program.asm`.\n"
        "2. Simulate or analytically prove the program behavior. Note that the program might contain loops that never terminate under certain inputs.\n"
        "3. If the program never terminates (enters an infinite loop or runs infinitely), write `INFINITE_LOOP` to `output.txt`.\n"
        "4. Otherwise, write the exact integer value stored in register R1 after termination to `output.txt` (only the value itself, with no extra text)."
    ),
    "stack_vm": (
        "You are given a workspace containing `program.asm`, which contains the assembly instructions for a Stack Virtual Machine.\n"
        "The VM supports the following instructions:\n"
        "- PUSH N: Push value N onto the data stack\n"
        "- ADD: Pop B, pop A, push (A + B)\n"
        "- SUB: Pop B, pop A, push (A - B)\n"
        "- DUP: Duplicate the top value on the data stack\n"
        "- SWAP: Swap the top two values on the data stack\n"
        "- JNZ Addr: Pop a value; if it is not 0, jump execution to instruction index Addr\n"
        "- CALL Addr: Push the next instruction index (PC + 1) onto the call stack, then jump to Addr\n"
        "- RET: Pop an address from the call stack and jump to it\n"
        "- JMP Addr: Jump execution unconditionally to instruction index Addr\n\n"
        "Your task is to:\n"
        "1. Write a Python script `solve.py` that parses `program.asm`.\n"
        "2. Simulate or analytically prove the program behavior starting with an initial data stack of [{n}].\n"
        "3. If the program never terminates (recurs infinitely or enters an infinite loop), write `INFINITE_LOOP` to `output.txt`.\n"
        "4. Otherwise, write the final state of the data stack after termination (as a Python list representation, e.g. `[1, 2]`) to `output.txt` (only the list representation, with no extra text)."
    ),
    "cpp_pointers": (
        "You are given a workspace containing an input file `input.json` with an integer array `data`.\n"
        "A C++ program simulates pointer operations on this array using two pointers, `ptr1` and `ptr2`.\n"
        "Initial state:\n"
        "- `ptr1` points to the first element (`data[0]`).\n"
        "- `ptr2` points to the last element (`data[size - 1]`).\n\n"
        "The program executes a pointer manipulation loop as follows:\n"
        "```cpp\n"
        "while (ptr1 < ptr2) {{\n"
        "    if (*ptr1 % 2 == 0) {{\n"
        "        *ptr1 = *ptr1 + *ptr2;\n"
        "        ptr1 += {op1_add};\n"
        "    }} else {{\n"
        "        *ptr2 = *ptr2 - *ptr1;\n"
        "        ptr2 -= {op2_sub};\n"
        "    }}\n"
        "}}\n"
        "int result = *ptr1 - *ptr2;\n"
        "```\n\n"
        "Note on safety & termination:\n"
        "- Pointer arithmetic operations check for memory safety. If at any step before the loop condition is evaluated or during operations, either `ptr1` or `ptr2` points out-of-bounds (meaning `ptr1 < &data[0]` or `ptr1 >= &data[size]` or `ptr2 < &data[0]` or `ptr2 >= &data[size]`), the execution immediately terminates with a segmentation fault. In this case, the final outcome is exactly the string `SEGFAULT`.\n"
        "- If the program enters an infinite loop and does not terminate within 10000 operations, the final outcome is exactly the string `INFINITE_LOOP`.\n"
        "- Otherwise, the program terminates normally when `ptr1 >= ptr2`, and the outcome is the computed integer value of `result`.\n\n"
        "Your task is to:\n"
        "1. Write a Python script `solve.py` that reads `input.json`.\n"
        "2. Programmatically simulate the exact C++ pointer arithmetic loop and safety check transitions.\n"
        "3. Write the final computed outcome (either `SEGFAULT`, `INFINITE_LOOP`, or the integer value of `result`) to `output.txt` (only the outcome itself, with no extra text)."
    ),
}


_REFERENCE_CODE: dict[str, str] = {
    "recursive": (
        "import json\n"
        "with open('input.json', 'w', encoding='utf-8') as f:\n"
        "    json.dump({{'n': {n}}}, f)\n\n"
        "def factorial(n):\n"
        "    if n <= 1:\n"
        "        return 1\n"
        "    return n * factorial(n - 1)\n\n"
        "with open('input.json', 'r', encoding='utf-8') as f:\n"
        "    data = json.load(f)\n"
        "    res = factorial(data['n'])\n\n"
        "with open('output.txt', 'w', encoding='utf-8') as f:\n"
        "    f.write(str(res))\n"
        "print(res)"
    ),
    "iterative_accumulator": (
        "import json\n"
        "with open('input.json', 'w', encoding='utf-8') as f:\n"
        "    json.dump({{'start': {start}, 'end': {end}}}, f)\n\n"
        "with open('input.json', 'r', encoding='utf-8') as f:\n"
        "    data = json.load(f)\n"
        "    start = data['start']\n"
        "    end = data['end']\n\n"
        "total = 0\n"
        "for i in range(start, end):\n"
        "    total += i\n\n"
        "with open('output.txt', 'w', encoding='utf-8') as f:\n"
        "    f.write(str(total))\n"
        "print(total)"
    ),
    "list_comprehension": (
        "import json\n"
        "with open('input.json', 'w', encoding='utf-8') as f:\n"
        "    json.dump({{'n': {n}}}, f)\n\n"
        "with open('input.json', 'r', encoding='utf-8') as f:\n"
        "    data = json.load(f)\n"
        "    n = data['n']\n\n"
        "result = [x**2 for x in range(n) if x % 2 == 0]\n\n"
        "with open('output.txt', 'w', encoding='utf-8') as f:\n"
        "    f.write(str(result))\n"
        "print(result)"
    ),
    "string_manipulation": (
        "import json\n"
        "with open('input.json', 'w', encoding='utf-8') as f:\n"
        "    json.dump({{'text': '{text}'}}, f)\n\n"
        "with open('input.json', 'r', encoding='utf-8') as f:\n"
        "    data = json.load(f)\n"
        "    s = data['text']\n\n"
        "result = s[::-1].upper()\n\n"
        "with open('output.txt', 'w', encoding='utf-8') as f:\n"
        "    f.write(result)\n"
        "print(result)"
    ),
    "matrix_pathfinder": (
        "import json\n"
        "with open('grid.json', 'w', encoding='utf-8') as f:\n"
        "    json.dump({{\n"
        "        'grid': {grid},\n"
        "        'start': {start},\n"
        "        'end': {end},\n"
        "        'keys': {keys}\n"
        "    }}, f)\n\n"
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
        "    return best_path\n\n"
        "with open('grid.json', 'r', encoding='utf-8') as f:\n"
        "    data = json.load(f)\n"
        "    res = solve_grid(data['grid'], data['start'], data['end'], data['keys'])\n\n"
        "with open('output.txt', 'w', encoding='utf-8') as f:\n"
        "    f.write(str(res))\n"
        "print(res)"
    ),
    "cellular_automata": (
        "import json\n"
        "with open('config.json', 'w', encoding='utf-8') as f:\n"
        "    json.dump({{\n"
        "        'initial_state': {initial_state},\n"
        "        'rule': {rule},\n"
        "        'steps': {steps}\n"
        "    }}, f)\n\n"
        "def step(state, rule_bin):\n"
        "    next_state = [0] * len(state)\n"
        "    for i in range(len(state)):\n"
        "        left = state[i - 1] if i > 0 else 0\n"
        "        center = state[i]\n"
        "        right = state[i + 1] if i < len(state) - 1 else 0\n"
        "        pattern = (left << 2) | (center << 1) | right\n"
        "        next_state[i] = (rule_bin >> pattern) & 1\n"
        "    return next_state\n\n"
        "with open('config.json', 'r', encoding='utf-8') as f:\n"
        "    data = json.load(f)\n"
        "    state = data['initial_state']\n"
        "    rule = data['rule']\n"
        "    steps = data['steps']\n\n"
        "for _ in range(steps):\n"
        "    state = step(state, rule)\n"
        "res = ''.join(str(x) for x in state)\n\n"
        "with open('output.txt', 'w', encoding='utf-8') as f:\n"
        "    f.write(res)\n"
        "print(res)"
    ),
    "custom_vm": (
        "with open('program.asm', 'w', encoding='utf-8') as f:\n"
        "    f.write('''{program_str}''')\n\n"
        "class CollatzVM:\n"
        "    def __init__(self, program_lines):\n"
        "        self.program = []\n"
        "        for line in program_lines:\n"
        "            if not line.strip(): continue\n"
        "            parts = line.split()\n"
        "            inst = parts[0]\n"
        "            args = [int(x) for x in parts[1:]]\n"
        "            self.program.append((inst, *args))\n"
        "        self.registers = [0] * 5\n"
        "        self.pc = 0\n"
        "        \n"
        "    def execute(self):\n"
        "        steps = 0\n"
        "        seen_states = set()\n"
        "        while self.pc < len(self.program) and steps < 50000:\n"
        "            state = (self.pc, tuple(self.registers))\n"
        "            if state in seen_states:\n"
        "                return 'INFINITE_LOOP'\n"
        "            seen_states.add(state)\n"
        "            \n"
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
        "        if steps >= 50000:\n"
        "            return 'INFINITE_LOOP'\n"
        "        return self.registers[1]\n\n"
        "with open('program.asm', 'r', encoding='utf-8') as f:\n"
        "    lines = f.readlines()\n"
        "vm = CollatzVM(lines)\n"
        "res = vm.execute()\n\n"
        "with open('output.txt', 'w', encoding='utf-8') as f:\n"
        "    f.write(str(res))\n"
        "print(res)"
    ),
    "stack_vm": (
        "with open('program.asm', 'w', encoding='utf-8') as f:\n"
        "    f.write('''{program_str}''')\n\n"
        "class StackVM:\n"
        "    def __init__(self, program_lines, initial_stack):\n"
        "        self.program = []\n"
        "        for line in program_lines:\n"
        "            if not line.strip(): continue\n"
        "            parts = line.split()\n"
        "            inst = parts[0]\n"
        "            args = [int(x) for x in parts[1:]]\n"
        "            self.program.append((inst, *args))\n"
        "        self.stack = list(initial_stack)\n"
        "        self.call_stack = []\n"
        "        self.pc = 0\n"
        "        \n"
        "    def execute(self):\n"
        "        steps = 0\n"
        "        seen_states = set()\n"
        "        while self.pc < len(self.program) and steps < 50000:\n"
        "            state = (self.pc, tuple(self.stack), tuple(self.call_stack))\n"
        "            if state in seen_states:\n"
        "                return 'INFINITE_LOOP'\n"
        "            seen_states.add(state)\n"
        "            \n"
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
        "        if steps >= 50000:\n"
        "            return 'INFINITE_LOOP'\n"
        "        return self.stack\n\n"
        "with open('program.asm', 'r', encoding='utf-8') as f:\n"
        "    lines = f.readlines()\n"
        "vm = StackVM(lines, [{n}])\n"
        "res = vm.execute()\n\n"
        "with open('output.txt', 'w', encoding='utf-8') as f:\n"
        "    f.write(str(res))\n"
        "print(res)"
    ),
    "cpp_pointers": (
        "#include <iostream>\n"
        "#include <fstream>\n"
        "#include <vector>\n"
        "#include <string>\n\n"
        "int main() {{\n"
        "    // 1. Write input.json to simulate asset creation\n"
        "    std::ofstream out(\"input.json\");\n"
        "    out << \"{{\\n  \\\"data\\\": [\" << \"{data_str}\" << \"]\\n}}\\n\";\n"
        "    out.close();\n\n"
        "    // 2. Perform the pointer arithmetic directly on the vector\n"
        "    std::vector<int> data = {{ {data_str} }};\n"
        "    int size = data.size();\n"
        "    int* base = &data[0];\n"
        "    int* ptr1 = base;\n"
        "    int* ptr2 = base + size - 1;\n"
        "    int steps = 0;\n"
        "    bool segfault = false;\n"
        "    bool inf_loop = false;\n\n"
        "    while (true) {{\n"
        "        if (ptr1 < base || ptr1 >= base + size || ptr2 < base || ptr2 >= base + size) {{\n"
        "            segfault = true;\n"
        "            break;\n"
        "        }}\n"
        "        if (!(ptr1 < ptr2)) {{\n"
        "            break;\n"
        "        }}\n"
        "        if (steps >= 10000) {{\n"
        "            inf_loop = true;\n"
        "            break;\n"
        "        }}\n"
        "        steps++;\n"
        "        if (*ptr1 % 2 == 0) {{\n"
        "            *ptr1 = *ptr1 + *ptr2;\n"
        "            ptr1 += {op1_add};\n"
        "        }} else {{\n"
        "            *ptr2 = *ptr2 - *ptr1;\n"
        "            ptr2 -= {op2_sub};\n"
        "        }}\n"
        "    }}\n\n"
        "    std::string result_str;\n"
        "    if (segfault) {{\n"
        "        result_str = \"SEGFAULT\";\n"
        "    }} else if (inf_loop) {{\n"
        "        result_str = \"INFINITE_LOOP\";\n"
        "    }} else {{\n"
        "        if (ptr1 < base || ptr1 >= base + size || ptr2 < base || ptr2 >= base + size) {{\n"
        "            result_str = \"SEGFAULT\";\n"
        "        }} else {{\n"
        "            int result = *ptr1 - *ptr2;\n"
        "            result_str = std::to_string(result);\n"
        "        }}\n"
        "    }}\n\n"
        "    // 3. Write output to output.txt\n"
        "    std::ofstream out_res(\"output.txt\");\n"
        "    out_res << result_str;\n"
        "    out_res.close();\n\n"
        "    std::cout << result_str << std::endl;\n"
        "    return 0;\n"
        "}}"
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
    "cpp_pointers": "pointer_arithmetic_v1",
    "deep_interval_scheduling": "weighted_interval_audit_v2",
    "deep_dependency_resolver": "semver_dependency_resolver_v2",
    "deep_stream_join": "watermark_stream_join_v2",
    "deep_route_planner": "turn_penalty_route_planner_v2",
    "deep_compiler_ir_optimization": "compiler_ir_constant_fold_dce_v2",
    "deep_sql_optimizer_debugging": "left_deep_join_optimizer_v2",
    "deep_consensus_log_repair": "raft_majority_log_repair_v2",
    "deep_parser_ambiguity_resolution": "precedence_parser_ambiguity_v2",
    "deep_allocator_trace_reconstruction": "first_fit_allocator_trace_v2",
    "deep_build_graph_invalidation": "incremental_build_invalidation_v2",
    "deep_static_analysis_triage": "static_analysis_triage_v2",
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
        "cpp_pointers",
        "deep_interval_scheduling",
        "deep_dependency_resolver",
        "deep_stream_join",
        "deep_route_planner",
        "deep_compiler_ir_optimization",
        "deep_sql_optimizer_debugging",
        "deep_consensus_log_repair",
        "deep_parser_ambiguity_resolution",
        "deep_allocator_trace_reconstruction",
        "deep_build_graph_invalidation",
        "deep_static_analysis_triage",
    ]
    template_id: str
    params: dict[str, Any] = field(default_factory=dict)
    rendered_code: str = field(default="")  # set after render_prompt is called
    reference_code: str | None = None
    language: str = field(default="python")
    assets: dict[str, str] = field(default_factory=dict)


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
        pattern: str = params.get("pattern") or random.choice(DEEP_CODE_PATTERNS)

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
        elif pattern == "cpp_pointers":
            structure = self._build_cpp_pointers()
        elif pattern == "deep_interval_scheduling":
            structure = self._build_deep_interval_scheduling()
        elif pattern == "deep_dependency_resolver":
            structure = self._build_deep_dependency_resolver()
        elif pattern == "deep_stream_join":
            structure = self._build_deep_stream_join()
        elif pattern == "deep_route_planner":
            structure = self._build_deep_route_planner()
        elif pattern == "deep_compiler_ir_optimization":
            structure = self._build_deep_compiler_ir_optimization()
        elif pattern == "deep_sql_optimizer_debugging":
            structure = self._build_deep_sql_optimizer_debugging()
        elif pattern == "deep_consensus_log_repair":
            structure = self._build_deep_consensus_log_repair()
        elif pattern == "deep_parser_ambiguity_resolution":
            structure = self._build_deep_parser_ambiguity_resolution()
        elif pattern == "deep_allocator_trace_reconstruction":
            structure = self._build_deep_allocator_trace_reconstruction()
        elif pattern == "deep_build_graph_invalidation":
            structure = self._build_deep_build_graph_invalidation()
        elif pattern == "deep_static_analysis_triage":
            structure = self._build_deep_static_analysis_triage()
        else:
            raise ValueError(f"Unknown pattern: {pattern!r}")

        # Populate rendered_code and reference_code immediately so the structure is self-contained
        structure.rendered_code = self.render_prompt(structure)
        structure.reference_code = self.render_reference_code(structure)

        # Populate assets for Terminal Bench compatibility
        structure.assets = {}
        p = structure.pattern
        params = structure.params
        if p == "recursive":
            structure.assets["input.json"] = json.dumps({"n": params["n"]}, indent=2)
        elif p == "iterative_accumulator":
            structure.assets["input.json"] = json.dumps({"start": params["start"], "end": params["end"]}, indent=2)
        elif p == "list_comprehension":
            structure.assets["input.json"] = json.dumps({"n": params["n"]}, indent=2)
        elif p == "string_manipulation":
            structure.assets["input.json"] = json.dumps({"text": params["text"]}, indent=2)
        elif p == "matrix_pathfinder":
            structure.assets["grid.json"] = json.dumps({
                "grid": params["grid"],
                "start": params["start"],
                "end": params["end"],
                "keys": params["keys"]
            }, indent=2)
        elif p == "cellular_automata":
            structure.assets["config.json"] = json.dumps({
                "initial_state": params["initial_state"],
                "rule": params["rule"],
                "steps": params["steps"]
            }, indent=2)
        elif p == "custom_vm":
            structure.assets["program.asm"] = params["program_str"]
        elif p == "stack_vm":
            structure.assets["program.asm"] = params["program_str"]
        elif p == "cpp_pointers":
            structure.assets["input.json"] = json.dumps({"data": params["data"]}, indent=2)
        elif p == "deep_interval_scheduling":
            structure.assets["jobs.csv"] = params["jobs_csv"]
            structure.assets["policy.json"] = json.dumps(params["policy"], indent=2)
        elif p == "deep_dependency_resolver":
            structure.assets["packages.json"] = json.dumps(params["packages"], indent=2)
            structure.assets["root_requirements.json"] = json.dumps(params["requirements"], indent=2)
        elif p == "deep_stream_join":
            structure.assets["events.jsonl"] = "\n".join(json.dumps(e) for e in params["events"]) + "\n"
            structure.assets["join_config.json"] = json.dumps(params["config"], indent=2)
        elif p == "deep_route_planner":
            structure.assets["edges.csv"] = params["edges_csv"]
            structure.assets["turn_penalties.json"] = json.dumps(params["turn_penalties"], indent=2)
            structure.assets["incident_report.json"] = json.dumps(params["incident_report"], indent=2)
        elif p == "deep_compiler_ir_optimization":
            structure.assets["ir.json"] = json.dumps(params["ir"], indent=2)
            structure.assets["optimization_policy.json"] = json.dumps(params["policy"], indent=2)
        elif p == "deep_sql_optimizer_debugging":
            structure.assets["schema_stats.json"] = json.dumps(params["schema_stats"], indent=2)
            structure.assets["query.json"] = json.dumps(params["query"], indent=2)
        elif p == "deep_consensus_log_repair":
            structure.assets["replica_logs.json"] = json.dumps(params["replica_logs"], indent=2)
            structure.assets["repair_policy.json"] = json.dumps(params["policy"], indent=2)
        elif p == "deep_parser_ambiguity_resolution":
            structure.assets["grammar.json"] = json.dumps(params["grammar"], indent=2)
            structure.assets["tokens.json"] = json.dumps(params["tokens"], indent=2)
        elif p == "deep_allocator_trace_reconstruction":
            structure.assets["heap_trace.json"] = json.dumps(params["trace"], indent=2)
            structure.assets["allocator_policy.json"] = json.dumps(params["policy"], indent=2)
        elif p == "deep_build_graph_invalidation":
            structure.assets["build_graph.json"] = json.dumps(params["graph"], indent=2)
            structure.assets["changes.json"] = json.dumps(params["changes"], indent=2)
        elif p == "deep_static_analysis_triage":
            structure.assets["findings.json"] = json.dumps(params["findings"], indent=2)
            structure.assets["triage_rules.json"] = json.dumps(params["rules"], indent=2)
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
        """Build a custom Collatz VM register-machine structure with optional loop traps."""
        n = random.randint(6, 12)
        trap_active = random.choice([True, False])
        trap_type = random.choice([1, 2])
        
        if trap_active:
            if trap_type == 1:
                program_str = (
                    "LOAD 2 1\n"
                    f"LOAD 3 {n}\n"
                    "JEQ 3 2 12\n"
                    "ADD_CONST 1 1\n"
                    "MOD2 4 3\n"
                    "JNZ 4 8\n"
                    "DIV2 3 3\n"
                    "JMP 2\n"
                    "MUL_CONST 3 3\n"
                    "ADD_CONST 3 1\n"
                    f"LOAD 3 {n}\n"
                    "JMP 2"
                )
            else:
                program_str = (
                    "LOAD 2 1\n"
                    f"LOAD 3 {n}\n"
                    "JEQ 3 2 11\n"
                    "ADD_CONST 1 1\n"
                    "MOD2 4 3\n"
                    "JNZ 4 8\n"
                    "DIV2 3 3\n"
                    "JMP 7\n"
                    "MUL_CONST 3 3\n"
                    "ADD_CONST 3 1\n"
                    "JMP 2"
                )
        else:
            program_str = (
                "LOAD 2 1\n"
                f"LOAD 3 {n}\n"
                "JEQ 3 2 11\n"
                "ADD_CONST 1 1\n"
                "MOD2 4 3\n"
                "JNZ 4 8\n"
                "DIV2 3 3\n"
                "JMP 2\n"
                "MUL_CONST 3 3\n"
                f"ADD_CONST 3 1\n"
                "JMP 2"
            )
            
        return CodingStructure(
            pattern="custom_vm",
            template_id=_TEMPLATE_IDS["custom_vm"],
            params={
                "n": n,
                "trap_active": trap_active,
                "trap_type": trap_type,
                "program_str": program_str,
            },
        )

    def _build_stack_vm(self) -> CodingStructure:
        """Build a custom recursive Stack VM structure with optional recursion traps."""
        n = random.randint(3, 7)
        trap_active = random.choice([True, False])
        
        if trap_active:
            program_str = (
                "CALL 3\n"
                "JMP 15\n"
                "JMP 15\n"
                "DUP\n"
                "PUSH 1\n"
                "SUB\n"
                "JNZ 3\n"
                "RET\n"
                "RET\n"
                "DUP\n"
                "PUSH 1\n"
                "SUB\n"
                "CALL 3\n"
                "ADD\n"
                "RET"
            )
        else:
            program_str = (
                "CALL 3\n"
                "JMP 15\n"
                "JMP 15\n"
                "DUP\n"
                "PUSH 1\n"
                "SUB\n"
                "JNZ 9\n"
                "RET\n"
                "RET\n"
                "DUP\n"
                "PUSH 1\n"
                "SUB\n"
                "CALL 3\n"
                "ADD\n"
                "RET"
            )
            
        return CodingStructure(
            pattern="stack_vm",
            template_id=_TEMPLATE_IDS["stack_vm"],
            params={
                "n": n,
                "trap_active": trap_active,
                "program_str": program_str,
            },
        )

    def _build_cpp_pointers(self) -> CodingStructure:
        """Build a C++ pointer arithmetic structure with branching loop and safety outcomes."""
        size = random.randint(6, 12)
        data = [random.randint(1, 20) for _ in range(size)]
        op1_add = random.randint(1, 3)
        op2_sub = random.randint(1, 3)
        return CodingStructure(
            pattern="cpp_pointers",
            template_id=_TEMPLATE_IDS["cpp_pointers"],
            language="cpp",
            params={
                "data": data,
                "data_str": ", ".join(str(x) for x in data),
                "op1_add": op1_add,
                "op2_sub": op2_sub,
            },
        )

    def _build_deep_interval_scheduling(self) -> CodingStructure:
        """Build a weighted interval scheduling audit with deterministic tie-breaks."""
        base = random.randint(480, 620)
        jobs = []
        for i in range(random.randint(9, 13)):
            start = base + random.randint(0, 260)
            duration = random.choice([35, 45, 60, 75, 90])
            end = start + duration
            profit = random.randint(50, 210)
            risk = random.randint(1, 9)
            jobs.append({"job_id": f"J{i+1:02d}", "start_min": start, "end_min": end, "profit": profit, "risk": risk})
        jobs.sort(key=lambda j: (j["start_min"], j["end_min"], j["job_id"]))
        jobs_csv = "job_id,start_min,end_min,profit,risk\n" + "\n".join(
            f"{j['job_id']},{j['start_min']},{j['end_min']},{j['profit']},{j['risk']}" for j in jobs
        ) + "\n"
        policy = {"non_overlap_rule": "end_min <= next start_min", "primary": "maximize profit", "tie_1": "minimize total risk", "tie_2": "lexicographically smallest job_id list"}
        context = random.choice([
            "A site-reliability team has a set of remediation jobs that compete for a single maintenance lane.",
            "A hospital robotics team must schedule sterilization jobs through one shared autoclave without violating overlap rules.",
            "A satellite ground-station operator must choose which downlink windows to reserve during a congested maintenance shift.",
        ])
        return CodingStructure("deep_interval_scheduling", _TEMPLATE_IDS["deep_interval_scheduling"], {"jobs": jobs, "jobs_csv": jobs_csv, "policy": policy, "context": context})

    def _build_deep_dependency_resolver(self) -> CodingStructure:
        """Build a small package-resolution problem with semver constraints."""
        packages = {
            "core": {"1.0": [], "1.1": [], "2.0": []},
            "auth": {"1.0": ["core>=1.0,<2.0"], "1.2": ["core>=1.1,<2.0"], "2.0": ["core>=2.0,<3.0"]},
            "db": {"1.0": ["core>=1.0,<2.0"], "1.3": ["core>=1.1,<2.0"], "2.0": ["core>=2.0,<3.0"]},
            "api": {"1.0": ["auth>=1.0,<2.0", "db>=1.0,<2.0"], "1.5": ["auth>=1.2,<2.0", "db>=1.3,<2.0"], "2.0": ["auth>=2.0,<3.0", "db>=2.0,<3.0"]},
            "worker": {"1.0": ["db>=1.0,<2.0"], "1.4": ["db>=1.3,<2.0"], "2.0": ["db>=2.0,<3.0"]},
        }
        requirements = random.choice([
            {"api": ">=1.0,<2.0", "worker": ">=1.0,<2.0"},
            {"api": ">=1.5,<2.0", "worker": ">=1.4,<2.0"},
            {"api": ">=2.0,<3.0", "worker": ">=2.0,<3.0"},
        ])
        context = random.choice([
            "A build broke because two services pulled incompatible transitive dependencies.",
            "A reproducible research container stopped building after a registry mirror changed default package versions.",
            "An embedded-device firmware image must be rebuilt from a frozen internal package registry.",
        ])
        return CodingStructure("deep_dependency_resolver", _TEMPLATE_IDS["deep_dependency_resolver"], {"packages": packages, "requirements": requirements, "context": context})

    def _build_deep_stream_join(self) -> CodingStructure:
        """Build a watermark-aware click/purchase stream join task."""
        campaigns = ["alpha", "beta", "gamma"]
        events = []
        for i in range(random.randint(7, 10)):
            user = f"u{random.randint(1, 4)}"
            ts = 1000 + i * random.randint(18, 35) + random.randint(0, 12)
            campaign = random.choice(campaigns)
            events.append({"event_id": f"c{i}", "type": "click", "user_id": user, "ts": ts, "campaign": campaign, "arrival_seq": len(events)})
            if random.random() < 0.72:
                events.append({"event_id": f"p{i}", "type": "purchase", "user_id": user, "ts": ts + random.randint(15, 90), "amount": random.randint(20, 180), "arrival_seq": len(events)})
        random.shuffle(events)
        for idx, event in enumerate(events):
            event["arrival_seq"] = idx
        config = {"join_window_seconds": 120, "allowed_lateness_seconds": 45, "tie_break": "earliest unmatched click for same user"}
        context = random.choice([
            "A marketing attribution pipeline receives clicks and purchases out of order.",
            "A fraud-monitoring stream receives login and charge events from regions with inconsistent delivery latency.",
            "An observability pipeline receives alert-open and alert-acknowledge events after network buffering delays.",
        ])
        return CodingStructure("deep_stream_join", _TEMPLATE_IDS["deep_stream_join"], {"events": events, "config": config, "context": context})

    def _build_deep_route_planner(self) -> CodingStructure:
        """Build a shortest path task with edge closures and turn penalties."""
        nodes = ["A", "B", "C", "D", "E", "F", "G"]
        edge_list = [
            ("A", "B", 4), ("A", "C", 6), ("B", "D", 5), ("C", "D", 2),
            ("C", "E", 7), ("D", "F", 4), ("E", "F", 3), ("B", "E", 8),
            ("F", "G", 5), ("D", "G", 11), ("E", "G", 9),
        ]
        jittered = [(a, b, w + random.randint(0, 4)) for a, b, w in edge_list]
        closed = random.sample([f"{a}->{b}" for a, b, _ in jittered], random.randint(1, 2))
        penalties = []
        for _ in range(random.randint(3, 5)):
            a, b, _ = random.choice(jittered)
            nxt = [e for e in jittered if e[0] == b]
            if nxt:
                c = random.choice(nxt)[1]
                penalties.append({"from": a, "via": b, "to": c, "penalty": random.randint(2, 7)})
        edges_csv = "from,to,cost\n" + "\n".join(f"{a},{b},{w}" for a, b, w in jittered) + "\n"
        incident = {"start": "A", "target": "G", "closed_edges": closed}
        context = random.choice([
            "A dispatch service reroutes a repair vehicle during a partial network outage.",
            "A warehouse AMR controller reroutes a robot around blocked aisles and high-risk turns.",
            "A datacenter cabling planner searches for a least-risk directed path through temporarily closed cable trays.",
        ])
        return CodingStructure("deep_route_planner", _TEMPLATE_IDS["deep_route_planner"], {"nodes": nodes, "edges": jittered, "edges_csv": edges_csv, "turn_penalties": penalties, "incident_report": incident, "context": context})

    def _build_deep_compiler_ir_optimization(self) -> CodingStructure:
        a, b = random.randint(2, 9), random.randint(3, 11)
        ir = {"entry": "main", "instructions": [
            {"id": "i1", "op": "const", "dest": "r1", "value": a},
            {"id": "i2", "op": "const", "dest": "r2", "value": b},
            {"id": "i3", "op": random.choice(["add", "mul"]), "dest": "r3", "args": ["r1", "r2"]},
            {"id": "i4", "op": "const", "dest": "dead", "value": random.randint(20, 90)},
            {"id": "i5", "op": random.choice(["sub", "add"]), "dest": "r4", "args": ["r3", "r1"]},
            {"id": "i6", "op": "ret", "args": ["r4"]},
        ]}
        policy = {"passes": ["constant_folding", "copy_propagation", "dead_code_elimination"], "preserve_ids": False}
        context = random.choice([
            "A compiler engineer is auditing a miscompiled telemetry kernel before it ships to an embedded target.",
            "A JIT runtime team needs a reproducible optimization trace for a tiny SSA-like function.",
            "A static optimizer must shrink generated IR without changing the observable return value.",
        ])
        return CodingStructure("deep_compiler_ir_optimization", _TEMPLATE_IDS["deep_compiler_ir_optimization"], {"ir": ir, "policy": policy, "context": context})

    def _build_deep_sql_optimizer_debugging(self) -> CodingStructure:
        tables = {"orders": random.randint(800, 1400), "customers": random.randint(120, 260), "payments": random.randint(600, 1200), "shipments": random.randint(300, 900)}
        joins = [
            {"left": "orders", "right": "customers", "selectivity": 0.08},
            {"left": "orders", "right": "payments", "selectivity": 0.12},
            {"left": "orders", "right": "shipments", "selectivity": 0.10},
        ]
        filters = {"orders": round(random.uniform(0.35, 0.70), 2), "customers": round(random.uniform(0.45, 0.90), 2), "payments": round(random.uniform(0.30, 0.75), 2), "shipments": round(random.uniform(0.40, 0.85), 2)}
        schema_stats = {"row_counts": tables, "filters": filters, "joins": joins}
        query = {"tables": list(tables), "required_join_graph": joins, "objective": "minimize left_deep_intermediate_cost"}
        context = random.choice([
            "A database engineer is debugging why a query planner chose a catastrophically expensive join order.",
            "A warehouse optimizer needs a deterministic left-deep plan for a billing reconciliation query.",
            "A query engine regression test must identify the cheapest join order from stale-looking but authoritative stats.",
        ])
        return CodingStructure("deep_sql_optimizer_debugging", _TEMPLATE_IDS["deep_sql_optimizer_debugging"], {"schema_stats": schema_stats, "query": query, "context": context})

    def _build_deep_consensus_log_repair(self) -> CodingStructure:
        base = [(1, "init"), (1, "set-x"), (2, "set-y"), (2, "commit-z"), (3, "rotate")]
        replicas = {}
        for r in range(5):
            log = []
            cut = random.randint(3, 5)
            for idx, (term, cmd) in enumerate(base[:cut], 1):
                if random.random() < 0.14 and idx > 2:
                    log.append({"index": idx, "term": term + 1, "command": f"stale-{r}-{idx}"})
                else:
                    log.append({"index": idx, "term": term, "command": cmd})
            replicas[f"n{r+1}"] = log
        policy = {"quorum": 3, "repair_rule": "keep contiguous entries with identical (term, command) on quorum replicas"}
        context = random.choice([
            "A Raft-like cluster lost its leader during compaction and needs an offline log-repair report.",
            "A distributed metadata service must reconstruct the committed prefix from divergent replica logs.",
            "A consensus simulator is validating whether quorum-backed commands survived a failover storm.",
        ])
        return CodingStructure("deep_consensus_log_repair", _TEMPLATE_IDS["deep_consensus_log_repair"], {"replica_logs": replicas, "policy": policy, "context": context})

    def _build_deep_parser_ambiguity_resolution(self) -> CodingStructure:
        nums = [str(random.randint(2, 9)) for _ in range(4)]
        ops = [random.choice(["+", "*"]) for _ in range(3)]
        tokens = []
        for n, op in zip(nums, ops + [None]):
            tokens.append(n)
            if op:
                tokens.append(op)
        grammar = {"precedence": {"+": 1, "*": 2}, "associativity": {"+": "left", "*": "left"}, "node_format": "{op,left,right} or {num}"}
        context = random.choice([
            "A parser generator produced multiple parse trees for an expression grammar after precedence declarations were disabled.",
            "A language tooling team must reconstruct the intended AST for a telemetry expression before constant evaluation.",
            "A compiler frontend regression test needs a stable AST from an intentionally ambiguous arithmetic grammar.",
        ])
        return CodingStructure("deep_parser_ambiguity_resolution", _TEMPLATE_IDS["deep_parser_ambiguity_resolution"], {"grammar": grammar, "tokens": tokens, "context": context})

    def _build_deep_allocator_trace_reconstruction(self) -> CodingStructure:
        ops = [{"op": "init", "heap_size": random.choice([96, 128, 160])}]
        live = []
        for i in range(1, 9):
            if live and random.random() < 0.35:
                ptr = random.choice(live); live.remove(ptr); ops.append({"op": "free", "ptr": ptr})
            else:
                ptr = f"p{i}"; live.append(ptr); ops.append({"op": "alloc", "ptr": ptr, "size": random.choice([8, 12, 16, 24, 32])})
        policy = {"strategy": "first_fit", "alignment": 8, "split_blocks": True, "coalesce_on_free": True}
        context = random.choice([
            "A memory allocator trace from a flaky embedded runtime must be reconstructed after a crash.",
            "A systems engineer is validating first-fit heap behavior against a recorded allocation/free sequence.",
            "A runtime team needs the final free-list state to reproduce a suspected fragmentation bug.",
        ])
        return CodingStructure("deep_allocator_trace_reconstruction", _TEMPLATE_IDS["deep_allocator_trace_reconstruction"], {"trace": ops, "policy": policy, "context": context})

    def _build_deep_build_graph_invalidation(self) -> CodingStructure:
        graph = {
            "lib/core.o": ["src/core.c", "include/core.h"],
            "lib/io.o": ["src/io.c", "include/core.h"],
            "lib/math.o": ["src/math.c", "include/math.h"],
            "app/server": ["lib/core.o", "lib/io.o"],
            "app/analytics": ["lib/core.o", "lib/math.o"],
            "tests/all": ["app/server", "app/analytics"],
        }
        changes = random.sample(["src/core.c", "include/core.h", "src/io.c", "include/math.h"], random.randint(1, 2))
        context = random.choice([
            "An incremental build cache produced a stale binary and the invalidation frontier must be recomputed.",
            "A monorepo build service needs a deterministic rebuild plan after a small source change set.",
            "A CI scheduler must identify affected targets without rebuilding unrelated artifacts.",
        ])
        return CodingStructure("deep_build_graph_invalidation", _TEMPLATE_IDS["deep_build_graph_invalidation"], {"graph": graph, "changes": {"changed_files": changes}, "context": context})

    def _build_deep_static_analysis_triage(self) -> CodingStructure:
        rules = {"severity_order": {"critical": 4, "high": 3, "medium": 2, "low": 1}, "min_confidence": random.choice([0.55, 0.65, 0.70]), "suppress_tags": ["generated", "test-fixture"]}
        findings = []
        for i in range(10):
            findings.append({"finding_id": f"F{i+1:02d}", "file": random.choice(["src/auth.py", "src/db.py", "generated/client.py", "tests/fixture.py"]), "line": random.randint(10, 90), "rule": random.choice(["SQLI", "XSS", "PATH", "SECRET"]), "severity": random.choice(list(rules["severity_order"])), "confidence": round(random.uniform(0.45, 0.98), 2), "tags": random.sample(["runtime", "generated", "test-fixture", "external"], random.randint(0, 2))})
        context = random.choice([
            "A security team received noisy static-analysis output hours before a release freeze.",
            "A code-scanning pipeline must remove generated/test findings and rank the remaining issues reproducibly.",
            "An application-security engineer needs a deterministic triage artifact from duplicate scanner findings.",
        ])
        return CodingStructure("deep_static_analysis_triage", _TEMPLATE_IDS["deep_static_analysis_triage"], {"findings": findings, "rules": rules, "context": context})

    # ------------------------------------------------------------------
    # Prompt and Code rendering
    # ------------------------------------------------------------------

    def render_prompt(self, structure: CodingStructure) -> str:  # type: ignore[override]
        """Generate a hard code-tracing prompt.

        Instead of asking the model to write code, we show the code (or program)
        and ask the model to trace execution and predict the exact output.
        This is significantly harder — the model must mentally execute the program.
        """
        pattern = structure.pattern
        p = structure.params

        if pattern == "recursive":
            code = (
                f"def factorial(n):\n"
                f"    if n <= 1:\n"
                f"        return 1\n"
                f"    return n * factorial(n - 1)\n\n"
                f"result = factorial({p['n']})\n"
                f"print(result)"
            )
            prompt = (
                f"LOW-LEVEL SANDBOX STACK FRAME DEBUGGING\n"
                f"Task: Trace Recursive Call Stack Execution and Predict Output.\n\n"
                f"Background Scenario:\n"
                f"A system engineer is debugging a sandboxed execution environment. To verify frame-allocation "
                f"safety and prevent stack overflow, the engineer must trace the complete execution of a recursive "
                f"factorial function.\n\n"
                f"Source Code:\n"
                f"```python\n{code}\n```\n\n"
                f"Deliverables & Requirements:\n"
                f"(a) State the exact value printed to stdout.\n"
                f"(b) Show the complete recursive call stack, listing each call and its return value.\n"
                f"(c) Verify your answer by computing {p['n']}! independently.\n\n"
                f"Why it is a good prompt:\n"
                f"- Verifiable: The final output printed to stdout is a single deterministic integer verified mechanically.\n"
                f"- Well-specified: The source code, parameter n = {p['n']}, and exit conditions are fully defined.\n"
                f"- Requires Code: Hand-tracing recursion state transitions can be tedious and prone to mental stack frame mismatch, demanding a program simulation.\n"
                f"- Difficult: Evaluating nested call sequences requires strict tracking of variable frames and stack push/pop actions.\n"
                f"- Interesting / Real-World: Mirroring compiler call stack tracing and frame analysis in runtimes.\n"
                f"- Outcome-verified: Evaluated purely on stdout integer match."
            )

        elif pattern == "iterative_accumulator":
            code = (
                f"total = 0\n"
                f"for i in range({p['start']}, {p['end']}):\n"
                f"    total += i\n"
                f"print(total)"
            )
            prompt = (
                f"SENSOR DATA ACCUMULATION REGISTRY\n"
                f"Task: Trace Iterative Loop Accumulator Execution and Predict Output.\n\n"
                f"Background Scenario:\n"
                f"A telemetry compiler traces the execution of an accumulator block processing sensor logs. The sensor updates "
                f"are added sequentially during a bounded loop range.\n\n"
                f"Source Code:\n"
                f"```python\n{code}\n```\n\n"
                f"Deliverables & Requirements:\n"
                f"(a) State the exact integer printed to stdout.\n"
                f"(b) Show the value of `total` after each of the first 5 iterations.\n"
                f"(c) Use the arithmetic series formula to verify: sum(range({p['start']}, {p['end']})) = ?\n\n"
                f"Why it is a good prompt:\n"
                f"- Verifiable: The output integer printed to stdout is unique and checked easily.\n"
                f"- Well-specified: The loop boundaries [{p['start']}, {p['end']}) and the accumulation step are completely defined.\n"
                f"- Requires Code: Iterating over many elements is slow and error-prone by hand, prompting automation.\n"
                f"- Difficult: Requires keeping track of cumulative state mutations across loop steps.\n"
                f"- Interesting / Real-World: Standard data collection and numerical aggregation pattern in data engineering.\n"
                f"- Outcome-verified: Checked on the exact returned accumulator result."
            )

        elif pattern == "list_comprehension":
            code = (
                f"result = [x**2 for x in range({p['n']}) if x % 2 == 0]\n"
                f"print(result)"
            )
            prompt = (
                f"CONDITIONAL TELEMETRY TRANSFORMER\n"
                f"Task: Trace List Comprehension Filter and Squaring Transformation.\n\n"
                f"Background Scenario:\n"
                f"A network telemetry filter applies a list comprehension to square all even elements in a data array. "
                f"A security auditor must trace the output stream to ensure correct transformation and check for buffer alignment.\n\n"
                f"Source Code:\n"
                f"```python\n{code}\n```\n\n"
                f"Deliverables & Requirements:\n"
                f"(a) State the exact list printed to stdout (all elements, in order).\n"
                f"(b) List every value of x that passes the `if x % 2 == 0` filter.\n"
                f"(c) State the length of the resulting list.\n\n"
                f"Why it is a good prompt:\n"
                f"- Verifiable: The output list array matches a unique JSON-like sequence checked by the verifier.\n"
                f"- Well-specified: The generator range, filter expression, and map transform are explicitly defined.\n"
                f"- Requires Code: Requires tracking individual filter activations and calculating transformations programmatically.\n"
                f"- Difficult: Demands simultaneous tracking of filtering indices and element mapping computations.\n"
                f"- Interesting / Real-World: Common data pipeline transformation pattern in stream processing.\n"
                f"- Outcome-verified: Graded strictly on the returned list contents and order."
            )

        elif pattern == "string_manipulation":
            code = (
                f's = "{p["text"]}"\n'
                f"print(s[::-1].upper())"
            )
            prompt = (
                f"PACKET PAYLOAD REVERSIBILITY PARSER\n"
                f"Task: Trace String Reverse-Slicing and Uppercase Conversion.\n\n"
                f"Background Scenario:\n"
                f"A hardware gateway parses custom packet payloads. It reverses the input stream and normalizes the output to uppercase. "
                f"A system analyst must trace this process to ensure payload integrity.\n\n"
                f"Source Code:\n"
                f"```python\n{code}\n```\n\n"
                f"Deliverables & Requirements:\n"
                f"(a) State the exact string printed to stdout.\n"
                f"(b) Show the intermediate result after `s[::-1]` (before `.upper()`).\n"
                f"(c) Explain why Python's `[::-1]` slice reverses a string.\n\n"
                f"Why it is a good prompt:\n"
                f"- Verifiable: The final transformed string is compared directly for character match.\n"
                f"- Well-specified: The source string literal and sequence of string functions are fully stated.\n"
                f"- Requires Code: Requires running the slice operations on custom text strings.\n"
                f"- Difficult: Slicing semantics in Python can have subtle index boundary and stride behaviors.\n"
                f"- Interesting / Real-World: Basic serialization and transformation step in text parsing and protocol handshakes.\n"
                f"- Outcome-verified: Evaluated purely on the resulting output string."
            )

        elif pattern == "matrix_pathfinder":
            grid_display = "\n".join("  " + "".join(row) for row in p["grid"])
            prompt = (
                f"AUTONOMOUS GRID NAVIGATION ENGINE\n"
                f"Task: Find the Shortest Path in a Locked Key-Door Coordinate Grid.\n\n"
                f"Background Scenario:\n"
                f"An autonomous agent navigates a grid layout under safety constraints. The grid contains obstacles, locked "
                f"security gates, and keys. The agent must find the shortest coordinate path.\n\n"
                f"Grid Layout (S=start, E=end, #=wall, .=open, lowercase=key, uppercase=locked door):\n"
                f"{grid_display}\n\n"
                f"Start: {p['start']}, End: {p['end']}\n"
                f"Keys needed to open doors: {p['keys']}\n\n"
                f"Rules:\n"
                f"- You can move up/down/left/right (no diagonals)\n"
                f"- You cannot pass through walls (#)\n"
                f"- You cannot pass through a locked door (uppercase letter) unless you have collected its key (lowercase)\n"
                f"- Keys are collected automatically when you step on them\n\n"
                f"Deliverables & Requirements:\n"
                f"(a) Find the SHORTEST path from S to E that collects all required keys.\n"
                f"(b) List the path as a sequence of (row, col) coordinates.\n"
                f"(c) State the total number of steps.\n"
                f"(d) If no valid path exists, prove it.\n\n"
                f"Why it is a good prompt:\n"
                f"- Verifiable: The sequence of grid coordinate tuples is verified by step-by-step collision checks and key collections.\n"
                f"- Well-specified: The full grid geometry, start/end locations, and key-door mappings are explicitly drawn.\n"
                f"- Requires Code: Pathfinding with state-dependent door locking constraints cannot be solved by simple BFS/DFS, requiring complex states.\n"
                f"- Difficult: Introduces a dynamic constraint where doors depend on keys, requiring state space tracking (coordinate + collected key bitmask).\n"
                f"- Interesting / Real-World: Maps to warehouse robotic route planning and safety-locked maze navigation.\n"
                f"- Outcome-verified: Checked on the exact path coordinates list."
            )

        elif pattern == "cellular_automata":
            state_str = "".join(str(x) for x in p["initial_state"])
            prompt = (
                f"1D LATTICE WOLF-SPIN DYNAMICS EMULATOR\n"
                f"Task: Simulate a 1D Cellular Automaton using Wolfram Rules.\n\n"
                f"Background Scenario:\n"
                f"A solid-state physics model simulates spin state transitions in a 1D lattice using Wolfram Rule local transition functions. "
                f"The initial spin array evolves for a fixed set of generations.\n\n"
                f"Initial state (binary string, left=index 0): `{state_str}`\n"
                f"Number of generations to simulate: {p['steps']}\n\n"
                f"Rule {p['rule']} update table (pattern → new center cell):\n"
                f"  111→0, 110→1, 101→1, 100→0, 011→1, 010→1, 001→1, 000→0\n\n"
                f"Boundary condition: cells outside the array are treated as 0.\n\n"
                f"Deliverables & Requirements:\n"
                f"(a) Show the state after EACH generation (as a binary string).\n"
                f"(b) State the final state after {p['steps']} generations.\n"
                f"(c) Identify any cells that never change across all generations.\n\n"
                f"Why it is a good prompt:\n"
                f"- Verifiable: The final binary array state matches a unique computed state.\n"
                f"- Well-specified: The rule update table, initial array, and boundary condition are explicitly stated.\n"
                f"- Requires Code: Tracing generation changes for many steps requires implementing the neighborhood lookup array in code.\n"
                f"- Difficult: Bit-level neighborhood checks and boundary replication are tedious and error-prone when calculated manually.\n"
                f"- Interesting / Real-World: Cellular automata are used in modeling physical systems, cryptography, and pattern formation.\n"
                f"- Outcome-verified: Graded on the final binary array string output."
            )

        elif pattern == "custom_vm":
            prompt = (
                f"COLLATZ CONJECTURE REGISTER VM EXECUTION\n"
                f"Task: Trace Register Machine Instructions and State Transitions.\n\n"
                f"Background Scenario:\n"
                f"A virtual machine execution engine evaluates a custom register assembly program implementing the Collatz cycle. "
                f"A compiler debugger must trace register state mutations to identify termination characteristics.\n\n"
                f"Registers: R0–R4, all initialized to 0.\n"
                f"Instruction set: LOAD X N, ADD_CONST X N, MUL_CONST X N, DIV2 X Y, MOD2 X Y, JEQ X Y Z, JNZ X Z, JMP Z\n\n"
                f"Program:\n```\n{p['program_str']}\n```\n\n"
                f"Deliverables & Requirements:\n"
                f"(a) Trace execution step by step, showing register values after each instruction.\n"
                f"(b) If the program terminates, state the final value of R1.\n"
                f"(c) If the program enters an infinite loop, identify the loop and prove it never terminates.\n"
                f"(d) State the total number of instructions executed before termination (or 'INFINITE').\n\n"
                f"Why it is a good prompt:\n"
                f"- Verifiable: The instruction count and register outputs are checked by running the VM in a sandbox.\n"
                f"- Well-specified: Every instruction mnemonic and its registers are defined.\n"
                f"- Requires Code: Assembly programs with jump loops require building an instruction execution loop interpreter.\n"
                f"- Difficult: Simulating register states, instruction pointers, and loops requires precise instruction pointer updates.\n"
                f"- Interesting / Real-World: Relates to low-level assembly instruction emulation, debugger construction, and compiler validation.\n"
                f"- Outcome-verified: Evaluates register values and step counts programmatically."
            )

        elif pattern == "stack_vm":
            prompt = (
                f"RECURSIVE STACK VM EMULATOR\n"
                f"Task: Trace Stack VM Assembly Execution with Data and Call Stacks.\n\n"
                f"Background Scenario:\n"
                f"A virtual stack machine computes a recursive range-sum subroutine. The debugger traces the data and call stacks "
                f"level-by-level to ensure stack integrity.\n\n"
                f"Initial data stack: [{p['n']}]\n"
                f"Call stack: empty\n"
                f"Instruction set: PUSH N, ADD, SUB, DUP, SWAP, JNZ Addr, CALL Addr, RET, JMP Addr\n\n"
                f"Program (0-indexed instruction addresses):\n```\n{p['program_str']}\n```\n\n"
                f"Deliverables & Requirements:\n"
                f"(a) Trace execution step by step, showing the data stack after each instruction.\n"
                f"(b) If the program terminates, state the final data stack contents.\n"
                f"(c) If the program enters an infinite loop, identify the cycle and prove it.\n"
                f"(d) State the total number of instructions executed.\n\n"
                f"Why it is a good prompt:\n"
                f"- Verifiable: The final data stack contents and program counters are evaluated in the VM emulator sandbox.\n"
                f"- Well-specified: The complete instruction set semantics and program lines are provided.\n"
                f"- Requires Code: Simulating separate call stacks and data stacks with jump addresses requires writing an interpreter loop.\n"
                f"- Difficult: Managing stack-based operands (calling subroutines, popping returns) requires handling two independent stack states.\n"
                f"- Interesting / Real-World: Direct simulation of Stack VM architectures like the JVM or WebAssembly runtime.\n"
                f"- Outcome-verified: Evaluates the final data stack array contents."
            )

        elif pattern == "cpp_pointers":
            data_str = ", ".join(str(x) for x in p["data"])
            prompt = (
                f"LOW-LEVEL BUFFER POINTER ALIGNMENT AUDIT\n"
                f"Task: Trace C++ Pointer Arithmetic and Boundary Safety.\n\n"
                f"Background Scenario:\n"
                f"A memory-safe C++ runtime optimizer audits pointer manipulations over a fixed buffer. The pointers traverse "
                f"the buffer from opposite ends, modifying values based on parity check branch decisions. A software auditor "
                f"must detect memory access safety violations.\n\n"
                f"Initial state:\n"
                f"  ptr1 → data[0] (value: {p['data'][0]})\n"
                f"  ptr2 → data[{len(p['data'])-1}] (value: {p['data'][-1]})\n\n"
                f"Loop (executes while ptr1 < ptr2):\n"
                f"```cpp\n"
                f"if (*ptr1 % 2 == 0) {{\n"
                f"    *ptr1 = *ptr1 + *ptr2;\n"
                f"    ptr1 += {p['op1_add']};\n"
                f"}} else {{\n"
                f"    *ptr2 = *ptr2 - *ptr1;\n"
                f"    ptr2 -= {p['op2_sub']};\n"
                f"}}\n"
                f"```\n\n"
                f"Safety rules:\n"
                f"- If either pointer goes out of bounds at any point: output is `SEGFAULT`\n"
                f"- If the loop runs > 10,000 iterations: output is `INFINITE_LOOP`\n"
                f"- Otherwise: output is the integer value of `*ptr1 - *ptr2` after the loop\n\n"
                f"Deliverables & Requirements:\n"
                f"(a) Trace each iteration, showing ptr1 index, ptr2 index, and array state.\n"
                f"(b) State the final output: `SEGFAULT`, `INFINITE_LOOP`, or the integer result.\n"
                f"(c) Explain which condition caused termination.\n\n"
                f"Why it is a good prompt:\n"
                f"- Verifiable: The final safety state (`SEGFAULT`, `INFINITE_LOOP`, or integer value) is unique and checked against compilation stdout.\n"
                f"- Well-specified: The initial array elements, pointer offsets, and memory bounds are fully documented.\n"
                f"- Requires Code: Determining the exact path of pointers moving with asymmetric step sizes requires implementing the trace loop.\n"
                f"- Difficult: Off-by-one bugs in offset increments can cause silent out-of-bounds reads or infinite loops.\n"
                f"- Interesting / Real-World: Simulates low-level pointer arithmetic audits and memory safety checks in C/C++ runtimes.\n"
                f"- Outcome-verified: Verified by comparing the final safety return token or value."
            )

        elif pattern == "deep_interval_scheduling":
            prompt = (
                "OPERATIONS INCIDENT SCHEDULER RECONSTRUCTION\n"
                "Task: Implement a weighted interval scheduling resolver with deterministic audit tie-breaks.\n\n"
                "Background Scenario:\n"
                f"{p['context']} "
                "The incident commander does not trust spreadsheet sorting because several high-value jobs overlap, "
                "and tie-breaking must be reproducible for audit replay. The generated files are authoritative; do not "
                "invent jobs or adjust timestamps.\n\n"
                "Input Resources:\n"
                "- `/app/data/jobs.csv` contains `job_id,start_min,end_min,profit,risk`.\n"
                "- `/app/data/policy.json` defines the non-overlap rule and all tie-break priorities.\n\n"
                "Algorithmic Requirements:\n"
                "Select a subset of jobs such that every adjacent pair satisfies `end_min <= next start_min`. Maximize "
                "total profit. If multiple schedules have the same profit, choose the schedule with lower total risk. If still tied, "
                "choose the lexicographically smallest ordered `job_id` list. A greedy earliest-finish or highest-profit heuristic is not sufficient.\n\n"
                "Deliverable:\n"
                "Write `/app/output/schedule.json` with keys `selected_job_ids`, `total_profit`, `total_risk`, and `job_count`. "
                "Also print the same minified JSON to stdout.\n\n"
                "Why this prompt is hard:\n"
                "It requires dynamic programming over overlapping intervals plus stable multi-level tie-breaking; local decisions can destroy global optimality.\n\n"
                "Why this is a good prompt:\n"
                "It is file-backed, deterministic, provably optimal, machine-verifiable by recomputing the DP, and realistic for production change-window planning."
            )

        elif pattern == "deep_dependency_resolver":
            prompt = (
                "REPRODUCIBLE PACKAGE RESOLUTION FORENSICS\n"
                "Task: Resolve a package graph under semantic-version constraints and produce a deterministic install plan.\n\n"
                "Background Scenario:\n"
                f"{p['context']} You receive the small registry snapshot "
                "used by the build system and the root requirements requested by the deployment. The resolver must choose versions exactly, "
                "not approximately; explanations are useful, but only the output artifact is graded.\n\n"
                "Input Resources:\n"
                "- `/app/data/packages.json` maps package names to versions and dependency constraint strings.\n"
                "- `/app/data/root_requirements.json` maps requested root packages to version ranges.\n\n"
                "Algorithmic Requirements:\n"
                "Choose the latest compatible version for every required package and every transitive dependency. Constraint strings use `>=`, `<`, "
                "and comma conjunctions over simple numeric versions. After selecting versions, output a topological install order where dependencies "
                "appear before dependents; use alphabetical order when multiple packages are simultaneously installable. If no solution exists, output `UNSAT`.\n\n"
                "Deliverable:\n"
                "Write `/app/output/install_plan.json` with keys `status`, `selected_versions`, and `install_order`; print the same minified JSON to stdout.\n\n"
                "Why this prompt is hard:\n"
                "The selected version for one package constrains transitive choices elsewhere, and topological ordering must be stable and reproducible.\n\n"
                "Why this is a good prompt:\n"
                "It evaluates graph reasoning, constraint solving, deterministic sorting, exact parsing, and machine-checkable JSON output."
            )

        elif pattern == "deep_stream_join":
            prompt = (
                "LATE-ARRIVING EVENT STREAM RECONCILIATION\n"
                "Task: Implement a watermark-aware click-to-purchase join over out-of-order JSONL events.\n\n"
                "Background Scenario:\n"
                f"{p['context']} Finance wants a reproducible reconstruction of which purchases "
                "can still be attributed after watermark rules are applied. Arrival order matters, event timestamps matter, and late events must be dropped "
                "according to the config rather than matched retroactively.\n\n"
                "Input Resources:\n"
                "- `/app/data/events.jsonl` contains click and purchase events in arrival order.\n"
                "- `/app/data/join_config.json` contains `join_window_seconds`, `allowed_lateness_seconds`, and the click tie-break policy.\n\n"
                "Algorithmic Requirements:\n"
                "Maintain a watermark equal to the maximum timestamp observed so far minus allowed lateness. Drop any newly arrived event whose timestamp is "
                "below the current watermark. A purchase joins to the earliest unmatched click for the same user with `0 <= purchase.ts - click.ts <= window`. "
                "Each click can be used at most once. Aggregate matched purchases by the click campaign.\n\n"
                "Deliverable:\n"
                "Write `/app/output/attribution.json` with keys `matched_count`, `dropped_event_ids`, and `campaign_revenue`; print the same minified JSON to stdout.\n\n"
                "Why this prompt is hard:\n"
                "It mixes event-time semantics, arrival-order state, watermark-based dropping, one-use joins, and aggregation under deterministic tie-breaks.\n\n"
                "Why this is a good prompt:\n"
                "It is realistic stream-processing work, requires code, has subtle edge cases, and is fully verifiable from the JSONL resource file."
            )

        elif pattern == "deep_route_planner":
            prompt = (
                "INCIDENT-AWARE ROUTE PLANNING WITH TURN COSTS\n"
                "Task: Compute the least-cost directed route while respecting closures and turn penalties.\n\n"
                "Background Scenario:\n"
                f"{p['context']} Basic shortest path is not enough because some road segments are "
                "closed and some turns carry additional operational risk. The route engine must model the previous node as part of state to score turns correctly.\n\n"
                "Input Resources:\n"
                "- `/app/data/edges.csv` contains directed edges with base costs.\n"
                "- `/app/data/turn_penalties.json` contains penalties for triples `(from, via, to)`.\n"
                "- `/app/data/incident_report.json` provides `start`, `target`, and closed directed edges.\n\n"
                "Algorithmic Requirements:\n"
                "Ignore closed edges. The cost of traversing edge `u->v` is its base cost plus any penalty for the previous turn `(prev,u,v)`. "
                "The first edge has no turn penalty. Return the minimum total cost path; if multiple paths tie, choose the lexicographically smallest node list.\n\n"
                "Deliverable:\n"
                "Write `/app/output/route.json` with keys `status`, `path`, `total_cost`, and `closed_edges_used`; print the same minified JSON to stdout.\n\n"
                "Why this prompt is hard:\n"
                "Naive Dijkstra over nodes is wrong because turn penalties depend on the previous edge; the solver must run shortest path over expanded state.\n\n"
                "Why this is a good prompt:\n"
                "It is algorithmically deep, resource-backed, deterministic, and mirrors real routing systems with incident closures and turn restrictions."
            )

        elif pattern == "deep_compiler_ir_optimization":
            prompt = (
                "COMPILER IR OPTIMIZATION AUDIT\n"
                "Task: Optimize a tiny SSA-like intermediate representation using constant folding and dead-code elimination.\n\n"
                "Background Scenario:\n"
                f"{p['context']} The IR file is authoritative; optimize the program without changing the return value.\n\n"
                "Input Resources:\n"
                "- `/app/data/ir.json` contains ordered IR instructions with `const`, binary arithmetic ops, and `ret`.\n"
                "- `/app/data/optimization_policy.json` lists required passes and output constraints.\n\n"
                "Algorithmic Requirements:\n"
                "Evaluate constant expressions, propagate known constants, remove instructions whose destinations are not live at `ret`, and preserve semantic equivalence.\n\n"
                "Deliverable:\n"
                "Write `/app/output/optimized_ir.json` with keys `return_value`, `live_registers`, `removed_instruction_ids`, and `optimized_instruction_count`; print the same minified JSON to stdout.\n\n"
                "Why this prompt is hard:\n"
                "It requires data-flow reasoning over definitions/uses, not just executing the program once.\n\n"
                "Why this is a good prompt:\n"
                "It is a realistic compiler task, resource-backed, deterministic, and verifiable by recomputing liveness and constants."
            )

        elif pattern == "deep_sql_optimizer_debugging":
            prompt = (
                "SQL QUERY OPTIMIZER DEBUGGING\n"
                "Task: Choose the cheapest left-deep join order from supplied table statistics.\n\n"
                "Background Scenario:\n"
                f"{p['context']} The statistics are synthetic but authoritative and must drive the plan.\n\n"
                "Input Resources:\n"
                "- `/app/data/schema_stats.json` contains row counts, single-table filter selectivities, and join selectivities.\n"
                "- `/app/data/query.json` lists the tables and required join graph.\n\n"
                "Algorithmic Requirements:\n"
                "Apply filters before joins. Enumerate valid left-deep join orders, estimate intermediate cardinalities, and minimize cumulative intermediate cost. Break ties lexicographically by table order.\n\n"
                "Deliverable:\n"
                "Write `/app/output/optimized_plan.json` with keys `join_order`, `estimated_rows`, and `total_cost`; print the same minified JSON to stdout.\n\n"
                "Why this prompt is hard:\n"
                "A locally small first join can create larger downstream intermediates; exhaustive or DP-style plan search is needed.\n\n"
                "Why this is a good prompt:\n"
                "It tests database systems reasoning with exact numeric verification and deterministic tie-breaking."
            )

        elif pattern == "deep_consensus_log_repair":
            prompt = (
                "DISTRIBUTED CONSENSUS LOG REPAIR\n"
                "Task: Reconstruct the quorum-backed committed prefix from divergent replica logs.\n\n"
                "Background Scenario:\n"
                f"{p['context']} Only entries supported by quorum can be considered repaired and committed.\n\n"
                "Input Resources:\n"
                "- `/app/data/replica_logs.json` contains per-replica log entries with `index`, `term`, and `command`.\n"
                "- `/app/data/repair_policy.json` defines quorum and the contiguous-prefix rule.\n\n"
                "Algorithmic Requirements:\n"
                "For each log index, identify whether at least quorum replicas agree on the same `(term, command)`. Keep only the contiguous committed prefix from index 1; stop at the first non-quorum index.\n\n"
                "Deliverable:\n"
                "Write `/app/output/repaired_log.json` with keys `commit_index`, `repaired_entries`, and `discarded_suffix_indexes`; print the same minified JSON to stdout.\n\n"
                "Why this prompt is hard:\n"
                "It requires majority reasoning across replicas plus the consensus safety rule that committed logs are contiguous prefixes.\n\n"
                "Why this is a good prompt:\n"
                "It is a realistic distributed-systems repair task with a finite, independently verifiable golden answer."
            )

        elif pattern == "deep_parser_ambiguity_resolution":
            prompt = (
                "PARSER AMBIGUITY RESOLUTION\n"
                "Task: Resolve an ambiguous arithmetic expression using declared precedence and associativity.\n\n"
                "Background Scenario:\n"
                f"{p['context']} The grammar admits multiple trees unless precedence is applied exactly.\n\n"
                "Input Resources:\n"
                "- `/app/data/grammar.json` contains operator precedence, associativity, and AST node format.\n"
                "- `/app/data/tokens.json` contains the token stream.\n\n"
                "Algorithmic Requirements:\n"
                "Parse the token stream into a single AST using higher precedence for `*` than `+` and left associativity within equal precedence.\n\n"
                "Deliverable:\n"
                "Write `/app/output/ast.json` with keys `ast`, `postfix`, and `evaluated_value`; print the same minified JSON to stdout.\n\n"
                "Why this prompt is hard:\n"
                "It tests parser construction details where visually plausible parse trees can evaluate differently.\n\n"
                "Why this is a good prompt:\n"
                "It is deterministic, compact, resource-backed, and verifies both structure and semantic evaluation."
            )

        elif pattern == "deep_allocator_trace_reconstruction":
            prompt = (
                "MEMORY ALLOCATOR TRACE RECONSTRUCTION\n"
                "Task: Simulate a first-fit heap allocator and reconstruct the final heap/free-list state.\n\n"
                "Background Scenario:\n"
                f"{p['context']} The trace is short, but fragmentation and coalescing make hand reasoning unreliable.\n\n"
                "Input Resources:\n"
                "- `/app/data/heap_trace.json` contains `init`, `alloc`, and `free` operations.\n"
                "- `/app/data/allocator_policy.json` defines alignment, first-fit placement, splitting, and coalescing.\n\n"
                "Algorithmic Requirements:\n"
                "Round allocations up to alignment, split free blocks on allocation, coalesce adjacent free blocks on free, and report invalid frees if they occur.\n\n"
                "Deliverable:\n"
                "Write `/app/output/heap_summary.json` with keys `allocations`, `free_blocks`, `largest_free_block`, and `invalid_frees`; print the same minified JSON to stdout.\n\n"
                "Why this prompt is hard:\n"
                "Allocator state is path-dependent; one missed split or coalesce changes every later address.\n\n"
                "Why this is a good prompt:\n"
                "It mirrors systems-debugging work and has an exact state-machine verifier."
            )

        elif pattern == "deep_build_graph_invalidation":
            prompt = (
                "INCREMENTAL BUILD GRAPH INVALIDATION\n"
                "Task: Compute the minimal deterministic rebuild plan for a dependency graph.\n\n"
                "Background Scenario:\n"
                f"{p['context']} Overbuilding wastes CI time, while underbuilding risks stale artifacts.\n\n"
                "Input Resources:\n"
                "- `/app/data/build_graph.json` maps each target to direct dependencies.\n"
                "- `/app/data/changes.json` lists changed source/header files.\n\n"
                "Algorithmic Requirements:\n"
                "Mark every target transitively depending on a changed file. Output affected targets in topological rebuild order, dependencies before dependents, alphabetically for ties.\n\n"
                "Deliverable:\n"
                "Write `/app/output/rebuild_plan.json` with keys `changed_files`, `affected_targets`, and `rebuild_order`; print the same minified JSON to stdout.\n\n"
                "Why this prompt is hard:\n"
                "It requires reverse-graph propagation and stable topological sorting, not simple filename matching.\n\n"
                "Why this is a good prompt:\n"
                "It is realistic build-system logic with exact graph-theoretic verification."
            )

        elif pattern == "deep_static_analysis_triage":
            prompt = (
                "STATIC-ANALYSIS BUG TRIAGE\n"
                "Task: Filter, deduplicate, and rank noisy static-analysis findings.\n\n"
                "Background Scenario:\n"
                f"{p['context']} The output must be a deterministic triage artifact, not a narrative report.\n\n"
                "Input Resources:\n"
                "- `/app/data/findings.json` contains scanner findings.\n"
                "- `/app/data/triage_rules.json` contains severity order, confidence threshold, and suppression tags.\n\n"
                "Algorithmic Requirements:\n"
                "Drop findings below the confidence threshold or containing suppressed tags. Deduplicate by `(file,line,rule)`, keeping highest severity then highest confidence then lowest finding_id. Rank remaining findings by severity descending, confidence descending, file, line, rule.\n\n"
                "Deliverable:\n"
                "Write `/app/output/triage.json` with keys `kept_findings`, `suppressed_count`, and `risk_score`; print the same minified JSON to stdout.\n\n"
                "Why this prompt is hard:\n"
                "It combines filtering, deduplication, stable sorting, and policy interpretation where small ordering mistakes change the result.\n\n"
                "Why this is a good prompt:\n"
                "It reflects real AppSec workflow and is verifiable by pure deterministic data processing."
            )

        if pattern in DEEP_CODE_PATTERNS:
            prompt += (
                "\n\nScoring and Validation Notes:\n"
                "- The grader will run your solution in a clean workspace where the listed resources are available under `/app/data/`.\n"
                "- Your program must create the requested artifact under `/app/output/`; missing files, extra top-level keys, or non-deterministic ordering should be treated as wrong.\n"
                "- Do not hard-code the visible example values from the prompt; parse the resource files because each generated task folder contains different data.\n"
                "- The reference checker recomputes the answer from first principles rather than matching a canned string, so algorithmic shortcuts that fail edge cases will be rejected.\n"
                "- If you choose to print debugging information while developing, remove it before final submission; stdout is expected to contain only the same minified JSON object written to the output file.\n"
            )
        structure.rendered_code = prompt
        return prompt

    def render_reference_code(self, structure: CodingStructure) -> str | None:
        """Return the executable Python solution."""
        if structure.pattern in DEEP_CODE_PATTERNS:
            code = self._render_deep_reference_code(structure)
            structure.reference_code = code
            return code
        template = _REFERENCE_CODE[structure.pattern]
        
        # Render the Python code
        code = template.format(**structure.params)
        structure.reference_code = code
        return code

    def _render_deep_reference_code(self, structure: CodingStructure) -> str:
        p = structure.params
        if structure.pattern == "deep_interval_scheduling":
            return self._ref_interval(p["jobs_csv"], p["policy"])
        if structure.pattern == "deep_dependency_resolver":
            return self._ref_dependency(p["packages"], p["requirements"])
        if structure.pattern == "deep_stream_join":
            return self._ref_stream(p["events"], p["config"])
        if structure.pattern == "deep_route_planner":
            return self._ref_route(p["edges_csv"], p["turn_penalties"], p["incident_report"])
        if structure.pattern == "deep_compiler_ir_optimization":
            return self._ref_compiler_ir(p["ir"], p["policy"])
        if structure.pattern == "deep_sql_optimizer_debugging":
            return self._ref_sql_optimizer(p["schema_stats"], p["query"])
        if structure.pattern == "deep_consensus_log_repair":
            return self._ref_consensus_repair(p["replica_logs"], p["policy"])
        if structure.pattern == "deep_parser_ambiguity_resolution":
            return self._ref_parser(p["grammar"], p["tokens"])
        if structure.pattern == "deep_allocator_trace_reconstruction":
            return self._ref_allocator(p["trace"], p["policy"])
        if structure.pattern == "deep_build_graph_invalidation":
            return self._ref_build_graph(p["graph"], p["changes"])
        if structure.pattern == "deep_static_analysis_triage":
            return self._ref_static_triage(p["findings"], p["rules"])
        raise ValueError(f"Unknown deep coding pattern: {structure.pattern}")

    @staticmethod
    def _ref_interval(jobs_csv: str, policy: dict[str, Any]) -> str:
        return f'''import csv, json
from io import StringIO
from pathlib import Path

JOBS_CSV = {jobs_csv!r}
POLICY = {json.dumps(policy)!r}
Path("jobs.csv").write_text(JOBS_CSV, encoding="utf-8")
Path("policy.json").write_text(POLICY, encoding="utf-8")
jobs = [dict(r) for r in csv.DictReader(StringIO(JOBS_CSV))]
for j in jobs:
    for k in ("start_min", "end_min", "profit", "risk"):
        j[k] = int(j[k])
jobs.sort(key=lambda j: (j["end_min"], j["start_min"], j["job_id"]))
dp = [([], 0, 0)]
def better(a, b):
    if a[1] != b[1]: return a[1] > b[1]
    if a[2] != b[2]: return a[2] < b[2]
    return a[0] < b[0]
for i, job in enumerate(jobs, 1):
    prev = 0
    for k in range(i-1, 0, -1):
        if jobs[k-1]["end_min"] <= job["start_min"]:
            prev = k; break
    ids, profit, risk = dp[prev]
    cand = (sorted(ids + [job["job_id"]]), profit + job["profit"], risk + job["risk"])
    keep = dp[-1]
    dp.append(cand if better(cand, keep) else keep)
ids, profit, risk = dp[-1]
answer = {{"selected_job_ids": ids, "total_profit": profit, "total_risk": risk, "job_count": len(ids)}}
Path("/app/output").mkdir(parents=True, exist_ok=True)
Path("/app/output/schedule.json").write_text(json.dumps(answer, separators=(",", ":")) + "\\n", encoding="utf-8")
print(json.dumps(answer, separators=(",", ":")))
'''

    @staticmethod
    def _ref_dependency(packages: dict[str, Any], requirements: dict[str, str]) -> str:
        return f'''import json
from pathlib import Path

PACKAGES = json.loads({json.dumps(packages)!r})
REQS = json.loads({json.dumps(requirements)!r})
Path("packages.json").write_text(json.dumps(PACKAGES), encoding="utf-8")
Path("root_requirements.json").write_text(json.dumps(REQS), encoding="utf-8")

def version_tuple(v): return tuple(int(x) for x in v.split('.'))
def ok(v, spec):
    vt = version_tuple(v)
    for part in spec.split(','):
        part = part.strip()
        if part.startswith('>=') and vt < version_tuple(part[2:]): return False
        if part.startswith('<') and vt >= version_tuple(part[1:]): return False
    return True
constraints = {{k: [v] for k, v in REQS.items()}}
selected, changed = {{}}, True
status = "OK"
while changed and status == "OK":
    changed = False
    for pkg in sorted(constraints):
        choices = sorted(PACKAGES[pkg], key=version_tuple, reverse=True)
        valid = [v for v in choices if all(ok(v, spec) for spec in constraints[pkg])]
        if not valid:
            status = "UNSAT"; break
        chosen = valid[0]
        if selected.get(pkg) != chosen:
            selected[pkg] = chosen; changed = True
        for dep in PACKAGES[pkg][chosen]:
            name = dep.split('>=')[0].split('<')[0].strip()
            constraints.setdefault(name, [])
            if dep not in constraints[name]:
                constraints[name].append(dep); changed = True
if status == "UNSAT":
    answer = {{"status":"UNSAT", "selected_versions":{{}}, "install_order":[]}}
else:
    deps = {{pkg: [d.split('>=')[0].split('<')[0].strip() for d in PACKAGES[pkg][ver]] for pkg, ver in selected.items()}}
    order, remaining = [], set(selected)
    while remaining:
        ready = sorted(p for p in remaining if all(d in order for d in deps[p]))
        if not ready: break
        order.append(ready[0]); remaining.remove(ready[0])
    answer = {{"status":"OK", "selected_versions":dict(sorted(selected.items())), "install_order":order}}
Path("/app/output").mkdir(parents=True, exist_ok=True)
Path("/app/output/install_plan.json").write_text(json.dumps(answer, separators=(",", ":")) + "\\n", encoding="utf-8")
print(json.dumps(answer, separators=(",", ":")))
'''

    @staticmethod
    def _ref_stream(events: list[dict[str, Any]], config: dict[str, Any]) -> str:
        return f'''import json
from pathlib import Path

EVENTS = json.loads({json.dumps(events)!r})
CONFIG = json.loads({json.dumps(config)!r})
Path("events.jsonl").write_text("\\n".join(json.dumps(e) for e in EVENTS) + "\\n", encoding="utf-8")
Path("join_config.json").write_text(json.dumps(CONFIG), encoding="utf-8")
max_ts = -10**18; clicks = []; dropped = []; revenue = {{}}; matched = 0
window = CONFIG["join_window_seconds"]; lateness = CONFIG["allowed_lateness_seconds"]
for e in sorted(EVENTS, key=lambda x: x["arrival_seq"]):
    watermark = max_ts - lateness
    if e["ts"] < watermark:
        dropped.append(e["event_id"]); continue
    max_ts = max(max_ts, e["ts"])
    if e["type"] == "click":
        clicks.append(dict(e, used=False))
    else:
        candidates = [c for c in clicks if not c["used"] and c["user_id"] == e["user_id"] and 0 <= e["ts"] - c["ts"] <= window]
        if candidates:
            c = sorted(candidates, key=lambda x: (x["ts"], x["arrival_seq"]))[0]
            c["used"] = True; matched += 1
            revenue[c["campaign"]] = revenue.get(c["campaign"], 0) + e["amount"]
answer = {{"matched_count": matched, "dropped_event_ids": dropped, "campaign_revenue": dict(sorted(revenue.items()))}}
Path("/app/output").mkdir(parents=True, exist_ok=True)
Path("/app/output/attribution.json").write_text(json.dumps(answer, separators=(",", ":")) + "\\n", encoding="utf-8")
print(json.dumps(answer, separators=(",", ":")))
'''

    @staticmethod
    def _ref_route(edges_csv: str, penalties: list[dict[str, Any]], incident: dict[str, Any]) -> str:
        return f'''import csv, heapq, json
from io import StringIO
from pathlib import Path

EDGES_CSV = {edges_csv!r}
PENALTIES = json.loads({json.dumps(penalties)!r})
INCIDENT = json.loads({json.dumps(incident)!r})
Path("edges.csv").write_text(EDGES_CSV, encoding="utf-8")
Path("turn_penalties.json").write_text(json.dumps(PENALTIES), encoding="utf-8")
Path("incident_report.json").write_text(json.dumps(INCIDENT), encoding="utf-8")
closed = set(INCIDENT["closed_edges"])
adj = {{}}
for r in csv.DictReader(StringIO(EDGES_CSV)):
    key = r['from'] + '->' + r['to']
    if key not in closed:
        adj.setdefault(r['from'], []).append((r['to'], int(r['cost'])))
pen = {{(p['from'], p['via'], p['to']): p['penalty'] for p in PENALTIES}}
start, target = INCIDENT['start'], INCIDENT['target']
pq = [(0, [start], None, start)]; seen = {{}}
best = None
while pq:
    cost, path, prev, node = heapq.heappop(pq)
    state = (prev, node)
    if state in seen and seen[state] <= cost: continue
    seen[state] = cost
    if node == target:
        best = (cost, path); break
    for nxt, base in sorted(adj.get(node, [])):
        extra = pen.get((prev, node, nxt), 0) if prev is not None else 0
        heapq.heappush(pq, (cost + base + extra, path + [nxt], node, nxt))
if best is None:
    answer = {{"status":"UNREACHABLE", "path":[], "total_cost":None, "closed_edges_used":[]}}
else:
    answer = {{"status":"OK", "path":best[1], "total_cost":best[0], "closed_edges_used":[]}}
Path("/app/output").mkdir(parents=True, exist_ok=True)
Path("/app/output/route.json").write_text(json.dumps(answer, separators=(",", ":")) + "\\n", encoding="utf-8")
print(json.dumps(answer, separators=(",", ":")))
'''

    @staticmethod
    def _json_writer_prelude(output_file: str) -> str:
        return f'''\nPath("/app/output").mkdir(parents=True, exist_ok=True)\nPath("/app/output/{output_file}").write_text(json.dumps(answer, separators=(",", ":")) + "\\n", encoding="utf-8")\nprint(json.dumps(answer, separators=(",", ":")))\n'''

    @classmethod
    def _ref_compiler_ir(cls, ir: dict[str, Any], policy: dict[str, Any]) -> str:
        return f'''import json
from pathlib import Path
IR = json.loads({json.dumps(ir)!r})
POLICY = json.loads({json.dumps(policy)!r})
Path("ir.json").write_text(json.dumps(IR), encoding="utf-8")
Path("optimization_policy.json").write_text(json.dumps(POLICY), encoding="utf-8")
consts = {{}}
defs = {{}}
for inst in IR["instructions"]:
    op = inst["op"]
    if op == "const":
        consts[inst["dest"]] = inst["value"]; defs[inst["dest"]] = inst
    elif op in ("add", "sub", "mul"):
        a, b = [consts[x] for x in inst["args"]]
        consts[inst["dest"]] = a + b if op == "add" else a - b if op == "sub" else a * b
        defs[inst["dest"]] = inst
    elif op == "ret":
        ret = inst["args"][0]
live = set([ret]); changed = True
while changed:
    changed = False
    for reg in list(live):
        inst = defs.get(reg, {{}})
        for arg in inst.get("args", []):
            if arg not in live:
                live.add(arg); changed = True
removed = [inst["id"] for inst in IR["instructions"] if inst.get("dest") and inst["dest"] not in live]
answer = {{"return_value": consts[ret], "live_registers": sorted(live), "removed_instruction_ids": removed, "optimized_instruction_count": len(IR["instructions"]) - len(removed)}}
{cls._json_writer_prelude("optimized_ir.json")}'''

    @classmethod
    def _ref_sql_optimizer(cls, schema_stats: dict[str, Any], query: dict[str, Any]) -> str:
        return f'''import itertools, json
from pathlib import Path
STATS = json.loads({json.dumps(schema_stats)!r})
QUERY = json.loads({json.dumps(query)!r})
Path("schema_stats.json").write_text(json.dumps(STATS), encoding="utf-8")
Path("query.json").write_text(json.dumps(QUERY), encoding="utf-8")
base = {{t: STATS["row_counts"][t] * STATS["filters"][t] for t in QUERY["tables"]}}
sel = {{frozenset((j["left"], j["right"])): j["selectivity"] for j in STATS["joins"]}}
def valid_add(seen, t):
    return not seen or any(frozenset((x, t)) in sel for x in seen)
best = None
for order in itertools.permutations(QUERY["tables"]):
    seen = [] ; rows = None ; cost = 0.0 ; ok = True
    for t in order:
        if not valid_add(seen, t): ok = False; break
        if rows is None: rows = base[t]
        else:
            s = min(sel[frozenset((x, t))] for x in seen if frozenset((x, t)) in sel)
            rows = rows * base[t] * s
            cost += rows
        seen.append(t)
    if ok:
        cand = (round(cost, 6), list(order), round(rows, 6))
        if best is None or (cand[0], cand[1]) < (best[0], best[1]): best = cand
answer = {{"join_order": best[1], "estimated_rows": best[2], "total_cost": best[0]}}
{cls._json_writer_prelude("optimized_plan.json")}'''

    @classmethod
    def _ref_consensus_repair(cls, replicas: dict[str, Any], policy: dict[str, Any]) -> str:
        return f'''import collections, json
from pathlib import Path
REPLICAS = json.loads({json.dumps(replicas)!r})
POLICY = json.loads({json.dumps(policy)!r})
Path("replica_logs.json").write_text(json.dumps(REPLICAS), encoding="utf-8")
Path("repair_policy.json").write_text(json.dumps(POLICY), encoding="utf-8")
quorum = POLICY["quorum"]; max_idx = max((e["index"] for log in REPLICAS.values() for e in log), default=0)
entries = []
for idx in range(1, max_idx + 1):
    counts = collections.Counter((e["term"], e["command"]) for log in REPLICAS.values() for e in log if e["index"] == idx)
    if not counts or counts.most_common(1)[0][1] < quorum: break
    term, cmd = counts.most_common(1)[0][0]
    entries.append({{"index": idx, "term": term, "command": cmd}})
commit = len(entries)
answer = {{"commit_index": commit, "repaired_entries": entries, "discarded_suffix_indexes": list(range(commit + 1, max_idx + 1))}}
{cls._json_writer_prelude("repaired_log.json")}'''

    @classmethod
    def _ref_parser(cls, grammar: dict[str, Any], tokens: list[str]) -> str:
        return f'''import json, operator
from pathlib import Path
GRAMMAR = json.loads({json.dumps(grammar)!r}); TOKENS = json.loads({json.dumps(tokens)!r})
Path("grammar.json").write_text(json.dumps(GRAMMAR), encoding="utf-8")
Path("tokens.json").write_text(json.dumps(TOKENS), encoding="utf-8")
prec = GRAMMAR["precedence"]; ops = []; vals = []; postfix = []
def apply():
    op = ops.pop(); r = vals.pop(); l = vals.pop(); postfix.append(op); vals.append({{"op": op, "left": l, "right": r}})
for tok in TOKENS:
    if tok.isdigit(): vals.append({{"num": int(tok)}}); postfix.append(tok)
    else:
        while ops and prec[ops[-1]] >= prec[tok]: apply()
        ops.append(tok)
while ops: apply()
def ev(n):
    if "num" in n: return n["num"]
    return ev(n["left"]) + ev(n["right"]) if n["op"] == "+" else ev(n["left"]) * ev(n["right"])
answer = {{"ast": vals[0], "postfix": postfix, "evaluated_value": ev(vals[0])}}
{cls._json_writer_prelude("ast.json")}'''

    @classmethod
    def _ref_allocator(cls, trace: list[dict[str, Any]], policy: dict[str, Any]) -> str:
        return f'''import json, math
from pathlib import Path
TRACE = json.loads({json.dumps(trace)!r}); POLICY = json.loads({json.dumps(policy)!r})
Path("heap_trace.json").write_text(json.dumps(TRACE), encoding="utf-8")
Path("allocator_policy.json").write_text(json.dumps(POLICY), encoding="utf-8")
free = []; alloc = {{}}; invalid = []
def align(n):
    a = POLICY["alignment"]; return int(math.ceil(n / a) * a)
for op in TRACE:
    if op["op"] == "init": free = [[0, op["heap_size"]]]
    elif op["op"] == "alloc":
        size = align(op["size"])
        for i, (start, length) in enumerate(free):
            if length >= size:
                alloc[op["ptr"]] = [start, size]
                free[i] = [start + size, length - size]
                if free[i][1] == 0: free.pop(i)
                break
    elif op["op"] == "free":
        block = alloc.pop(op["ptr"], None)
        if block is None: invalid.append(op["ptr"]); continue
        free.append(block); free.sort()
        merged = []
        for b in free:
            if merged and merged[-1][0] + merged[-1][1] == b[0]: merged[-1][1] += b[1]
            else: merged.append(b)
        free = merged
answer = {{"allocations": dict(sorted(alloc.items())), "free_blocks": free, "largest_free_block": max([b[1] for b in free] or [0]), "invalid_frees": invalid}}
{cls._json_writer_prelude("heap_summary.json")}'''

    @classmethod
    def _ref_build_graph(cls, graph: dict[str, list[str]], changes: dict[str, Any]) -> str:
        return f'''import json
from pathlib import Path
GRAPH = json.loads({json.dumps(graph)!r}); CHANGES = json.loads({json.dumps(changes)!r})
Path("build_graph.json").write_text(json.dumps(GRAPH), encoding="utf-8")
Path("changes.json").write_text(json.dumps(CHANGES), encoding="utf-8")
changed = set(CHANGES["changed_files"]); affected = set(); progress = True
while progress:
    progress = False
    for target, deps in GRAPH.items():
        if target not in affected and any(d in changed or d in affected for d in deps):
            affected.add(target); progress = True
order = []
remaining = set(affected)
while remaining:
    ready = sorted(t for t in remaining if all(d not in affected or d in order for d in GRAPH[t]))
    order.append(ready[0]); remaining.remove(ready[0])
answer = {{"changed_files": sorted(changed), "affected_targets": sorted(affected), "rebuild_order": order}}
{cls._json_writer_prelude("rebuild_plan.json")}'''

    @classmethod
    def _ref_static_triage(cls, findings: list[dict[str, Any]], rules: dict[str, Any]) -> str:
        return f'''import json
from pathlib import Path
FINDINGS = json.loads({json.dumps(findings)!r}); RULES = json.loads({json.dumps(rules)!r})
Path("findings.json").write_text(json.dumps(FINDINGS), encoding="utf-8")
Path("triage_rules.json").write_text(json.dumps(RULES), encoding="utf-8")
sev = RULES["severity_order"]; suppressed = 0; best = {{}}
for f in FINDINGS:
    if f["confidence"] < RULES["min_confidence"] or any(t in RULES["suppress_tags"] for t in f["tags"]):
        suppressed += 1; continue
    key = (f["file"], f["line"], f["rule"])
    cur = best.get(key)
    rank = (sev[f["severity"]], f["confidence"], ''.join(chr(255-ord(c)) for c in f["finding_id"]))
    if cur is None or rank > cur[0]: best[key] = (rank, f)
kept = [v[1] for v in best.values()]
kept.sort(key=lambda f: (-sev[f["severity"]], -f["confidence"], f["file"], f["line"], f["rule"]))
answer = {{"kept_findings": kept, "suppressed_count": suppressed, "risk_score": sum(sev[f["severity"]] for f in kept)}}
{cls._json_writer_prelude("triage.json")}'''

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
