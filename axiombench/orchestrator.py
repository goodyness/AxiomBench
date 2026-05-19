"""
Pipeline orchestrator for AxiomBench.

Provides ``run_pipeline`` — the single function that wires together the full
Generate → Solve → Verify → Score → Render → Validate Schema → Export pipeline
for a single task attempt.

Error handling follows the table in design §Error Handling:

    Stage                   | Action
    ----------------------- | -----------------------------------------------
    generate_structure      | Unhandled exception → log_exception, return None
    solver.solve            | SolverTimeoutError  → log_rejection "solver_timeout"
                            | SolverMemoryError   → log_rejection "solver_memory_limit"
                            | SolverRuntimeError  → log_rejection "solver_runtime_error"
                            | InfeasibleError     → log_rejection "infeasible"
                            | SandboxUnavailableError → re-raise
                            | Other exception     → log_exception, return None
    verifier.verify         | Returns False       → log_rejection "verifier_mismatch"
    render_prompt           | Any exception       → log_exception, return None
    Task construction       | ValidationError     → log_rejection "schema_validation_failure"

Requirements: 1.2, 1.3, 2.5, 3.4, 4.5, 4.6, 4.7, 4.8, 5.4, 5.5, 6.3, 6.6, 8.6, 10.6
"""

from __future__ import annotations

import uuid
from math import factorial
from typing import Any

from pydantic import ValidationError

from axiombench.generators.base import BaseGenerator, InternalStructure
from axiombench.logging.structured_logger import StructuredLogger
from axiombench.sandbox.docker_sandbox import SandboxUnavailableError
from axiombench.schema import GoldenResponse, Task, Verification
from axiombench.scoring.difficulty_scorer import DifficultyScorer, DifficultyScorerProtocol
from axiombench.solvers.base import BaseSolver
from axiombench.verifiers.base import BaseVerifier

# ---------------------------------------------------------------------------
# Lazy imports for domain-specific exception types
# (imported at call time to avoid circular imports and optional dependencies)
# ---------------------------------------------------------------------------

def _get_solver_exceptions() -> tuple[type, type, type, type]:
    """Return (SolverTimeoutError, SolverMemoryError, SolverRuntimeError, InfeasibleError)."""
    # coding_solver exceptions
    try:
        from axiombench.solvers.coding_solver import (
            SolverTimeoutError as CodingTimeout,
            SolverMemoryError as CodingMemory,
            SolverRuntimeError as CodingRuntime,
        )
    except ImportError:
        CodingTimeout = CodingMemory = CodingRuntime = None  # type: ignore[assignment]

    # constraint_solver exceptions
    try:
        from axiombench.solvers.constraint_solver import (
            InfeasibleError,
            SolverTimeoutError as ConstraintTimeout,
        )
    except ImportError:
        InfeasibleError = ConstraintTimeout = None  # type: ignore[assignment]

    return CodingTimeout, CodingMemory, CodingRuntime, InfeasibleError


# ---------------------------------------------------------------------------
# Difficulty computation helper
# ---------------------------------------------------------------------------

def compute_difficulty(
    generator: BaseGenerator,
    structure: InternalStructure,
    solver_answer: Any,
    scorer: DifficultyScorerProtocol | None = None,
) -> int:
    """Compute a difficulty score in [1, 10] for the given structure.

    Retrieves ``difficulty_inputs`` from the generator and maps them to
    normalized components and weights for the scorer.  Falls back to 5 if
    inputs are insufficient.

    Args:
        generator: The domain generator that produced *structure*.
        structure: The internal problem structure.
        solver_answer: The solver's answer (used for logic domain to fill in
            ``valid_solution_count``).
        scorer: Optional scorer instance.  Defaults to ``DifficultyScorer()``.

    Returns:
        Integer difficulty score in [1, 10].
    """
    if scorer is None:
        scorer = DifficultyScorer()

    try:
        difficulty_inputs = generator.get_difficulty_inputs(structure)
    except Exception:
        return 5

    category = getattr(generator, "category", None)

    # ------------------------------------------------------------------
    # Logic domain — Requirement 2.8 formula
    # ------------------------------------------------------------------
    if category == "logic":
        try:
            constraint_count = difficulty_inputs.get("constraint_count", 0)
            entity_count = difficulty_inputs.get("entity_count", 3)
            max_possible = difficulty_inputs.get(
                "max_possible_arrangements", factorial(entity_count)
            )

            # valid_solution_count: the logic generator returns -1 as sentinel;
            # the solver answer is a list of valid arrangements.
            valid_solution_count = difficulty_inputs.get("valid_solution_count", -1)
            if valid_solution_count == -1:
                if isinstance(solver_answer, (list, tuple)):
                    valid_solution_count = len(solver_answer)
                else:
                    valid_solution_count = 1

            if max_possible == 0:
                solution_scarcity = 1.0
            else:
                solution_scarcity = max(
                    0.0, min(1.0, 1.0 - valid_solution_count / max_possible)
                )

            components = {
                "constraint_density": min(1.0, constraint_count / 6),
                "entity_density": min(1.0, entity_count / 8),
                "solution_scarcity": solution_scarcity,
            }
            weights = {
                "constraint_density": 0.4,
                "entity_density": 0.3,
                "solution_scarcity": 0.3,
            }
            raw_score = scorer.score(components, weights)
            # Clamp to [1, 10] per Requirement 2.8
            return max(1, min(10, raw_score))
        except Exception:
            return 5

    # ------------------------------------------------------------------
    # Math domain — Requirement 3.6
    # ------------------------------------------------------------------
    if category == "math":
        try:
            task_type = difficulty_inputs.get("task_type", "")
            params = difficulty_inputs.get("params", {})

            if task_type == "polynomial_roots":
                coefficients = params.get("coefficients", [1, 0])
                degree = len(coefficients) - 1
                degree_component = min(1.0, (degree - 1) / 3)  # degree in [2,4] → [0.33, 1.0]
                # Number of answers: use solver_answer length if available
                if isinstance(solver_answer, (list, tuple)):
                    num_answers = len(solver_answer)
                else:
                    num_answers = 1
                answer_component = max(0.0, 1.0 - num_answers / max(degree, 1))
                components = {
                    "degree": degree_component,
                    "answer_scarcity": answer_component,
                }
                weights = {"degree": 0.6, "answer_scarcity": 0.4}

            elif task_type == "primality_filter":
                low = params.get("low", 2)
                high = params.get("high", 100)
                range_size = max(1, high - low)
                range_component = min(1.0, range_size / 100)
                components = {"range_size": range_component}
                weights = {"range_size": 1.0}

            elif task_type == "modular_arithmetic":
                modulus = params.get("modulus", 7)
                mod_component = min(1.0, modulus / 97)
                components = {"modulus_size": mod_component}
                weights = {"modulus_size": 1.0}

            elif task_type == "expression_simplification":
                # Fixed moderate difficulty for simplification tasks
                components = {"complexity": 0.5}
                weights = {"complexity": 1.0}

            else:
                return 5

            raw_score = scorer.score(components, weights)
            return max(1, min(10, raw_score))
        except Exception:
            return 5

    # ------------------------------------------------------------------
    # Coding domain — Requirement 4.10
    # ------------------------------------------------------------------
    if category == "coding":
        try:
            pattern = difficulty_inputs.get("pattern", "")
            params = difficulty_inputs.get("params", {})

            # Map pattern to a base complexity component
            pattern_complexity = {
                "recursive": 0.8,
                "iterative_accumulator": 0.4,
                "list_comprehension": 0.5,
                "string_manipulation": 0.3,
                "matrix_pathfinder": 1.0,
                "cellular_automata": 1.0,
                "custom_vm": 1.0,
                "stack_vm": 1.0,
            }.get(pattern, 0.5)

            # Scale by parameter magnitude where applicable
            if pattern == "recursive":
                n = params.get("n", 5)
                depth_component = min(1.0, n / 10)
                components = {
                    "pattern_complexity": pattern_complexity,
                    "call_depth": depth_component,
                }
                weights = {"pattern_complexity": 0.5, "call_depth": 0.5}
            elif pattern == "iterative_accumulator":
                start = params.get("start", 1)
                end = params.get("end", 50)
                ops = max(1, end - start)
                ops_component = min(1.0, ops / 50)
                components = {
                    "pattern_complexity": pattern_complexity,
                    "operation_count": ops_component,
                }
                weights = {"pattern_complexity": 0.5, "operation_count": 0.5}
            elif pattern == "matrix_pathfinder":
                components = {
                    "pattern_complexity": pattern_complexity,
                    "grid_search_complexity": 1.0,
                }
                weights = {"pattern_complexity": 0.5, "grid_search_complexity": 0.5}
            elif pattern == "cellular_automata":
                steps = params.get("steps", 3)
                steps_component = min(1.0, steps / 5)
                components = {
                    "pattern_complexity": pattern_complexity,
                    "simulation_steps": steps_component,
                }
                weights = {"pattern_complexity": 0.5, "simulation_steps": 0.5}
            elif pattern == "custom_vm":
                n = params.get("n", 6)
                scale = min(1.0, 0.6 + (n - 6) * 0.06)
                components = {
                    "pattern_complexity": pattern_complexity,
                    "bytecode_iterations": scale,
                }
                weights = {"pattern_complexity": 0.5, "bytecode_iterations": 0.5}
            elif pattern == "stack_vm":
                n = params.get("n", 3)
                scale = min(1.0, 0.6 + (n - 3) * 0.1)
                components = {
                    "pattern_complexity": pattern_complexity,
                    "bytecode_iterations": scale,
                }
                weights = {"pattern_complexity": 0.5, "bytecode_iterations": 0.5}
            else:
                components = {"pattern_complexity": pattern_complexity}
                weights = {"pattern_complexity": 1.0}

            raw_score = scorer.score(components, weights)
            return max(1, min(10, raw_score))
        except Exception:
            return 5

    # ------------------------------------------------------------------
    # Constraint domain — Requirement 5.7
    # ------------------------------------------------------------------
    if category == "constraint":
        try:
            num_variables = difficulty_inputs.get("num_variables", 1)
            num_constraints = difficulty_inputs.get("num_constraints", 1)

            var_component = min(1.0, num_variables / 50)
            con_component = min(1.0, num_constraints / 30)

            components = {
                "variable_count": var_component,
                "constraint_count": con_component,
            }
            weights = {"variable_count": 0.5, "constraint_count": 0.5}

            raw_score = scorer.score(components, weights)
            return max(1, min(10, raw_score))
        except Exception:
            return 5

    # ------------------------------------------------------------------
    # Graph domain — Requirement 6.8
    # ------------------------------------------------------------------
    if category == "graph":
        try:
            node_count = difficulty_inputs.get("node_count", 4)
            edge_count = difficulty_inputs.get("edge_count", 3)
            has_cycle = difficulty_inputs.get("has_cycle", False)

            node_component = min(1.0, (node_count - 4) / 16)  # [4,20] → [0, 1]
            edge_component = min(1.0, (edge_count - 3) / 37)  # [3,40] → [0, 1]

            # Density: edges / (nodes * (nodes - 1))
            max_edges = node_count * (node_count - 1)
            density = edge_count / max_edges if max_edges > 0 else 0.0
            density_component = min(1.0, density)

            components = {
                "node_count": node_component,
                "edge_count": edge_component,
                "density": density_component,
            }
            weights = {"node_count": 0.35, "edge_count": 0.35, "density": 0.30}

            raw_score = scorer.score(components, weights)
            # Apply +2 cycle bonus (Requirement 6.8)
            if has_cycle:
                raw_score = min(10, raw_score + 2)
            return max(1, min(10, raw_score))
        except Exception:
            return 5

    # ------------------------------------------------------------------
    # Deep domains — chemistry / polymorph / CS / engineering
    # ------------------------------------------------------------------
    if category in {"chemistry", "polymorph", "computer_science", "engineering"}:
        try:
            base = int(difficulty_inputs.get("base_difficulty", 9))
            return max(1, min(10, base))
        except Exception:
            return 9

    # Fallback for unknown categories
    return 5


# ---------------------------------------------------------------------------
# Main pipeline function
# ---------------------------------------------------------------------------

def run_pipeline(
    generator: BaseGenerator,
    solver: BaseSolver,
    verifier: BaseVerifier,
    scorer: DifficultyScorerProtocol,
    logger: StructuredLogger,
    params: dict,
    generation_method: str = "standard",
    recompute_difficulty: bool = False,
) -> Task | None:
    """Run the full task generation pipeline for a single task attempt.

    Stages:
        1. ``generator.generate_structure(**params)``
        2. ``solver.solve(structure)``
        3. ``verifier.verify(structure, solver_answer)``
        4. ``compute_difficulty(generator, structure, solver_answer, scorer)``
        5. ``generator.render_prompt(structure)``
        6. (optional) recompute difficulty if *recompute_difficulty* is True
        7. Construct ``Task`` (Pydantic validation happens here)
        8. ``logger.log_acceptance(task)``

    Args:
        generator: Domain generator instance.  Must have a ``category``
            string attribute (e.g. ``"logic"``).
        solver: Domain solver instance.
        verifier: Domain verifier instance.
        scorer: Difficulty scorer satisfying ``DifficultyScorerProtocol``.
        logger: Structured logger for acceptance/rejection/exception events.
        params: Keyword arguments forwarded to ``generator.generate_structure``.
        generation_method: Tag stored in ``verification.metadata``; use
            ``"adversarial"`` for Hypothesis-driven runs.
        recompute_difficulty: When ``True``, recompute the difficulty score
            after ``render_prompt`` in case the structure was modified during
            rendering (Requirement 8.6).

    Returns:
        An accepted ``Task`` on success, or ``None`` if any stage fails.

    Raises:
        SandboxUnavailableError: Re-raised when Docker becomes unavailable
            mid-run so the caller can disable the Coding_Generator.
    """
    category: str = getattr(generator, "category", "unknown")

    # ------------------------------------------------------------------
    # Stage 1: Generate internal structure
    # ------------------------------------------------------------------
    try:
        structure = generator.generate_structure(**params)
    except Exception as exc:
        logger.log_exception(
            module=type(generator).__name__,
            exc=exc,
        )
        return None

    # ------------------------------------------------------------------
    # Stage 2: Solve
    # ------------------------------------------------------------------
    # Collect exception types lazily to avoid import-time failures when
    # optional dependencies (Docker, OR-Tools) are absent.
    (
        SolverTimeoutError,
        SolverMemoryError,
        SolverRuntimeError,
        InfeasibleError,
    ) = _get_solver_exceptions()

    try:
        solver_answer = solver.solve(structure)

    except SandboxUnavailableError:
        # Re-raise so the caller (CLI / run orchestration) can disable the
        # Coding_Generator for the remainder of the run.
        raise

    except Exception as exc:
        # Check against known solver exception types (may be None if the
        # corresponding module failed to import).
        if SolverTimeoutError is not None and isinstance(exc, SolverTimeoutError):
            logger.log_rejection(
                category=category,
                reason="solver_timeout",
                internal_structure={"structure_type": type(structure).__name__},
            )
            return None

        if SolverMemoryError is not None and isinstance(exc, SolverMemoryError):
            logger.log_rejection(
                category=category,
                reason="solver_memory_limit",
                internal_structure={"structure_type": type(structure).__name__},
            )
            return None

        if SolverRuntimeError is not None and isinstance(exc, SolverRuntimeError):
            logger.log_rejection(
                category=category,
                reason="solver_runtime_error",
                internal_structure={"structure_type": type(structure).__name__},
            )
            return None

        if InfeasibleError is not None and isinstance(exc, InfeasibleError):
            logger.log_rejection(
                category=category,
                reason="infeasible",
                internal_structure={"structure_type": type(structure).__name__},
            )
            return None

        # Unhandled solver exception
        logger.log_exception(
            module=type(solver).__name__,
            exc=exc,
        )
        return None

    # ------------------------------------------------------------------
    # Stage 3: Verify
    # ------------------------------------------------------------------
    try:
        verified = verifier.verify(structure, solver_answer)
    except Exception as exc:
        logger.log_exception(
            module=type(verifier).__name__,
            exc=exc,
        )
        return None

    if not verified:
        logger.log_rejection(
            category=category,
            reason="verifier_mismatch",
            internal_structure={
                "structure_type": type(structure).__name__,
                "solver_answer": str(solver_answer),
            },
        )
        return None

    # Reject tasks with empty solution sets (no valid answers — unsolvable)
    if isinstance(solver_answer, (list, tuple)) and len(solver_answer) == 0:
        logger.log_rejection(
            category=category,
            reason="empty_solution_set",
            internal_structure={
                "structure_type": type(structure).__name__,
                "note": "Solver returned zero valid solutions — task has no answer",
            },
        )
        return None

    # ------------------------------------------------------------------
    # Stage 4: Score difficulty
    # ------------------------------------------------------------------
    difficulty = compute_difficulty(generator, structure, solver_answer, scorer)

    # ------------------------------------------------------------------
    # Stage 5: Render prompt and reference code
    # ------------------------------------------------------------------
    try:
        prompt = generator.render_prompt(structure)
        reference_code = generator.render_reference_code(structure)
    except Exception as exc:
        logger.log_exception(
            module=type(generator).__name__,
            exc=exc,
        )
        return None

    # ------------------------------------------------------------------
    # Stage 6 (optional): Recompute difficulty after render_prompt
    # Satisfies Requirement 8.6 — recompute when structure may have been
    # modified during rendering (e.g. CodingStructure.rendered_code).
    # ------------------------------------------------------------------
    if recompute_difficulty:
        difficulty = compute_difficulty(generator, structure, solver_answer, scorer)

    # ------------------------------------------------------------------
    # Stage 7: Construct Task (Pydantic validation)
    # ------------------------------------------------------------------
    reasoning = ["Computed by solver."]
    if category == "coding" and hasattr(structure, "pattern"):
        pattern = getattr(structure, "pattern")
        params = getattr(structure, "params", {})
        if pattern == "recursive":
            n = params.get("n", 5)
            steps = []
            curr = 1
            for val in range(1, n + 1):
                curr *= val
                steps.append(f"factorial({val}) = {curr}")
            reasoning = [
                "Identified recursive factorial function `factorial(n)`.",
                f"Input parameter n = {n}.",
                "Tracing recursive call stack sequence from base case to top-level caller:",
            ] + [f"Traced: {s}" for s in steps] + [
                f"Final return output matches terminal evaluated state: {solver_answer}."
            ]
        elif pattern == "iterative_accumulator":
            start = params.get("start", 1)
            end = params.get("end", 5)
            terms = list(range(start, end))
            reasoning = [
                "Identified iterative range accumulator function.",
                "Initial accumulator total = 0.",
                f"Loop index iterates across the range half-open interval [{start}, {end}).",
                f"Evaluation step computes summation sequence: " + " + ".join(map(str, terms)),
                f"Terminal evaluated total accumulator state: {solver_answer}."
            ]
        elif pattern == "list_comprehension":
            n = params.get("n", 5)
            evens = [x for x in range(n) if x % 2 == 0]
            squares = [x**2 for x in evens]
            reasoning = [
                "Identified conditional list comprehension pattern.",
                f"Range bound input constraint n = {n}.",
                f"Filtered even integers in [0, {n}): {evens}.",
                f"Applied squaring operation to matching elements: {squares}.",
                f"Final collected array output is: {solver_answer}."
            ]
        elif pattern == "string_manipulation":
            text = params.get("text", "")
            reversed_text = text[::-1]
            uppercased = reversed_text.upper()
            reasoning = [
                "Identified multi-stage string manipulator function.",
                f"Source literal string: '{text}'.",
                f"Step 1: Reverse string slicing `[::-1]` produces: '{reversed_text}'.",
                f"Step 2: Uppercase conversion method `.upper()` transforms to: '{uppercased}'.",
                f"Final printed output matches terminal evaluated string state: '{solver_answer}'."
            ]
        elif pattern == "matrix_pathfinder":
            grid = params.get("grid", [])
            start = params.get("start", (0, 0))
            end = params.get("end", (0, 0))
            keys = params.get("keys", [])
            reasoning = [
                f"Grid topology initialized as a {len(grid)}x{len(grid[0])} coordinate matrix.",
                f"Starting position set to start S = {start}.",
                f"Target location set to destination E = {end}.",
                f"Key inventory required to unlock gates: {list(keys)}.",
                "Traced shortest path sequence using Depth First Search (DFS) satisfying intermediate gate-key dependencies.",
                f"Determined optimal coordinate traversal path list: {solver_answer}."
            ]
        elif pattern == "cellular_automata":
            initial_state = params.get("initial_state", [])
            rule = params.get("rule", 30)
            steps = params.get("steps", 3)
            reasoning = [
                f"Initial cellular state configuration: {initial_state}.",
                f"Wolfram Rule transition table binary representation: Rule {rule}.",
                f"Simulation duration: {steps} transition steps.",
                "Traced state updates generation-by-generation:",
                f"Final computed cellular generation state: {solver_answer}."
            ]
        elif pattern == "custom_vm":
            n = params.get("n", 6)
            trap_active = params.get("trap_active", False)
            if trap_active:
                steps_text = f"Infinite loop detected for input R3 = {n} due to injected loop trap."
            else:
                seq = [n]
                val = n
                while val != 1:
                    if val % 2 == 0:
                        val = val // 2
                    else:
                        val = 3 * val + 1
                    seq.append(val)
                steps_text = " -> ".join(map(str, seq))
            reasoning = [
                "Decoded instruction set for custom Register Virtual Machine (registers: R0, R1, R2, R3, R4).",
                f"Initial state: input value loaded into R3 = {n}, accumulator register R1 = 0.",
                "Virtual Machine assembly instructions implement the Collatz Step-Count Conjecture loop.",
                f"Tracing the sequence transitions for R3: {steps_text}.",
                f"Total loops tracked by R1 count increments, returning: {solver_answer}."
            ]
        elif pattern == "stack_vm":
            n = params.get("n", 3)
            trap_active = params.get("trap_active", False)
            if trap_active:
                reasoning = [
                    "Decoded instruction set for custom Stack Virtual Machine (data stack, return address call stack).",
                    f"Initial state: source parameter loaded onto data stack: [{n}].",
                    "Virtual Machine assembly instructions contain an infinite recursion trap.",
                    "The program bypasses the terminal base case check, leading to infinite recursion.",
                    f"Final output stack state matches: {solver_answer}."
                ]
            else:
                reasoning = [
                    "Decoded instruction set for custom Stack Virtual Machine (data stack, return address call stack).",
                    f"Initial state: source parameter loaded onto data stack: [{n}].",
                    "Virtual Machine assembly instructions implement a recursive range-sum subroutine `f(x) = x + f(x-1)`.",
                    f"Traced call stack recursion depth levels for x from {n} down to 1.",
                    "Terminal evaluation pops recursive frames and computes summation result.",
                    f"Final output stack state matches: {solver_answer}."
                ]
        elif pattern == "cpp_pointers":
            data = params.get("data", [])
            op1 = params.get("op1_add", 1)
            op2 = params.get("op2_sub", 1)
            reasoning = [
                f"Decoded C++ program simulating pointer operations on a vector of size {len(data)}: {data}.",
                f"Pointers ptr1 and ptr2 initialized to the start and end of the vector respectively.",
                f"Loop transitions execute: incrementing ptr1 by {op1} on even values, decrementing ptr2 by {op2} on odd values.",
                f"Analysis shows the execution outcome is: {solver_answer}."
            ]
    elif category == "logic":
        entities = getattr(structure, "entities", [])
        constraints = getattr(structure, "constraints", [])
        n = len(entities)
        lines = [
            f"Identify the seating arrangement puzzle for {n} people: {', '.join(entities)}.",
            f"Total number of possible permutations without constraints is {n}! = {factorial(n)}.",
            "Enumerate all constraints:",
        ]
        for idx, c in enumerate(constraints):
            ctype = c.type
            p = c.params
            if ctype == "adjacency_exclusion":
                lines.append(f"  Constraint {idx+1}: Exclusion - {p['x']} and {p['y']} cannot sit next to each other.")
            elif ctype == "positional_anchor":
                lines.append(f"  Constraint {idx+1}: Anchor - {p['entity']} must be at position {p['pos']}.")
            elif ctype == "relative_ordering":
                lines.append(f"  Constraint {idx+1}: Ordering - {p['x']} must sit somewhere before {p['y']}.")
            elif ctype == "group_separation":
                lines.append(f"  Constraint {idx+1}: Separation - No two of {', '.join(p['group'])} can sit consecutively.")
        lines.append("Verify and filter all possible arrangements against each constraint step-by-step.")
        lines.append(f"The solver-verified final golden answer is: {solver_answer}.")
        reasoning = lines

    try:
        task = Task(
            id=str(uuid.uuid4()),
            category=category,  # type: ignore[arg-type]
            difficulty=difficulty,
            prompt=prompt,
            reference_code=reference_code,
            language=getattr(structure, "language", "python"),
            assets=getattr(structure, "assets", None),
            golden_response=GoldenResponse(
                answer=str(solver_answer),
                reasoning=reasoning,
            ),
            verification=Verification(
                method="solver_verification",
                metadata={
                    "generation_method": generation_method,
                    **getattr(structure, "params", {}),
                },
            ),
        )
    except ValidationError as exc:
        logger.log_rejection(
            category=category,
            reason="schema_validation_failure",
            internal_structure={
                "structure_type": type(structure).__name__,
                "validation_errors": str(exc),
            },
        )
        return None
    except Exception as exc:
        logger.log_exception(
            module="orchestrator",
            exc=exc,
        )
        return None

    # ------------------------------------------------------------------
    # Stage 8: Log acceptance and return
    # ------------------------------------------------------------------
    logger.log_acceptance(task)
    return task


def run_pipeline_with_export(
    generator: BaseGenerator,
    solver: BaseSolver,
    verifier: BaseVerifier,
    scorer: DifficultyScorerProtocol,
    logger: StructuredLogger,
    params: dict,
    generation_method: str = "standard",
    recompute_difficulty: bool = False,
    datasets_dir: str = "datasets",
    author_name: str = "AxiomBench Engine",
    author_email: str = "axiombench@local",
) -> tuple[Task | None, str | None]:
    """Run the full pipeline AND export the task to a Terminal Bench folder.

    Returns:
        (task, folder_path) on success, or (None, None) on failure.
    """
    from axiombench.export.task_folder_exporter import TaskFolderExporter

    # We need to capture the structure for the folder export.
    # Run the pipeline stages manually to get both task and structure.
    category: str = getattr(generator, "category", "unknown")

    (
        SolverTimeoutError,
        SolverMemoryError,
        SolverRuntimeError,
        InfeasibleError,
    ) = _get_solver_exceptions()

    try:
        structure = generator.generate_structure(**params)
    except Exception as exc:
        logger.log_exception(module=type(generator).__name__, exc=exc)
        return None, None

    try:
        solver_answer = solver.solve(structure)
    except SandboxUnavailableError:
        raise
    except Exception as exc:
        if SolverTimeoutError is not None and isinstance(exc, SolverTimeoutError):
            logger.log_rejection(category=category, reason="solver_timeout",
                                 internal_structure={"structure_type": type(structure).__name__})
        elif SolverMemoryError is not None and isinstance(exc, SolverMemoryError):
            logger.log_rejection(category=category, reason="solver_memory_limit",
                                 internal_structure={"structure_type": type(structure).__name__})
        elif SolverRuntimeError is not None and isinstance(exc, SolverRuntimeError):
            logger.log_rejection(category=category, reason="solver_runtime_error",
                                 internal_structure={"structure_type": type(structure).__name__})
        elif InfeasibleError is not None and isinstance(exc, InfeasibleError):
            logger.log_rejection(category=category, reason="infeasible",
                                 internal_structure={"structure_type": type(structure).__name__})
        else:
            logger.log_exception(module=type(solver).__name__, exc=exc)
        return None, None

    try:
        verified = verifier.verify(structure, solver_answer)
    except Exception as exc:
        logger.log_exception(module=type(verifier).__name__, exc=exc)
        return None, None

    if not verified:
        logger.log_rejection(category=category, reason="verifier_mismatch",
                             internal_structure={"structure_type": type(structure).__name__,
                                                 "solver_answer": str(solver_answer)})
        return None, None

    difficulty = compute_difficulty(generator, structure, solver_answer, scorer)

    try:
        prompt = generator.render_prompt(structure)
        reference_code = generator.render_reference_code(structure)
    except Exception as exc:
        logger.log_exception(module=type(generator).__name__, exc=exc)
        return None, None

    if recompute_difficulty:
        difficulty = compute_difficulty(generator, structure, solver_answer, scorer)

    try:
        task = Task(
            id=str(uuid.uuid4()),
            category=category,
            difficulty=difficulty,
            prompt=prompt,
            reference_code=reference_code,
            language=getattr(structure, "language", "python"),
            assets=getattr(structure, "assets", None),
            golden_response=GoldenResponse(
                answer=str(solver_answer),
                reasoning=["Computed by solver."],
            ),
            verification=Verification(
                method="solver_verification",
                metadata={"generation_method": generation_method},
            ),
        )
    except Exception as exc:
        logger.log_exception(module="orchestrator", exc=exc)
        return None, None

    logger.log_acceptance(task)

    # Export to folder
    try:
        exporter = TaskFolderExporter(
            datasets_dir=datasets_dir,
            author_name=author_name,
            author_email=author_email,
        )
        folder = exporter.export(task, structure=structure, solver_answer=solver_answer)
        return task, str(folder)
    except Exception as exc:
        logger.log_exception(module="task_folder_exporter", exc=exc)
        return task, None
