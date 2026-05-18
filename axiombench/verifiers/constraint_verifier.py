"""Constraint Verifier for AxiomBench.

Programmatically checks every constraint descriptor in ConstraintStructure.constraints_list
against the solver's solution dict.
Implements Requirement 5.3.
"""

from __future__ import annotations

from typing import Any

from axiombench.generators.base import InternalStructure
from axiombench.generators.constraint_generator import ConstraintStructure
from axiombench.verifiers.base import BaseVerifier


class ConstraintVerifier(BaseVerifier):
    """Verifies a constraint solution by checking every constraint descriptor."""

    def verify(self, structure: InternalStructure, solver_answer: Any) -> bool:
        """Check every constraint in structure.constraints_list against solver_answer.

        Args:
            structure: A ConstraintStructure with constraints_list and params.
            solver_answer: Dict mapping variable name -> int value.

        Returns:
            True if ALL constraints pass, False if any fails or on any error.
        """
        if not isinstance(structure, ConstraintStructure):
            return False

        try:
            solution: dict[str, int] = solver_answer
            p = structure.params
            problem_type = structure.problem_type

            for constraint in structure.constraints_list:
                ctype = constraint["type"]

                if problem_type == "worker_scheduling":
                    if not self._check_worker_scheduling(ctype, constraint, solution, p):
                        return False

                elif problem_type == "resource_allocation":
                    if not self._check_resource_allocation(ctype, constraint, solution, p):
                        return False

                elif problem_type == "assignment":
                    if not self._check_assignment(ctype, constraint, solution, p):
                        return False

                else:
                    return False

            return True

        except Exception:
            return False

    # ------------------------------------------------------------------
    # Per-problem-type constraint checkers
    # ------------------------------------------------------------------

    def _check_worker_scheduling(
        self,
        ctype: str,
        constraint: dict,
        solution: dict[str, int],
        p: dict,
    ) -> bool:
        num_workers = p["num_workers"]
        num_shifts = p["num_shifts"]

        if ctype == "exactly_one_worker_per_shift":
            d = constraint["day"]
            s = constraint["shift"]
            total = sum(
                solution[f"shift_w{w}_d{d}_s{s}"]
                for w in range(num_workers)
            )
            return total == 1

        if ctype == "at_most_one_shift_per_worker_per_day":
            w = constraint["worker"]
            d = constraint["day"]
            total = sum(
                solution[f"shift_w{w}_d{d}_s{s}"]
                for s in range(num_shifts)
            )
            return total <= 1

        return False  # unknown constraint type

    def _check_resource_allocation(
        self,
        ctype: str,
        constraint: dict,
        solution: dict[str, int],
        p: dict,
    ) -> bool:
        num_bins = p["num_bins"]
        num_items = p["num_items"]
        weights = p["weights"]

        if ctype == "item_assigned_once":
            i = constraint["item"]
            total = sum(
                solution[f"assign_i{i}_b{b}"]
                for b in range(num_bins)
            )
            return total == 1

        if ctype == "bin_capacity":
            b = constraint["bin"]
            capacity = constraint["capacity"]
            total = sum(
                weights[i] * solution[f"assign_i{i}_b{b}"]
                for i in range(num_items)
            )
            return total <= capacity

        return False

    def _check_assignment(
        self,
        ctype: str,
        constraint: dict,
        solution: dict[str, int],
        p: dict,
    ) -> bool:
        num_tasks = p["num_tasks"]
        num_agents = p["num_agents"]

        if ctype == "agent_does_one_task":
            a = constraint["agent"]
            total = sum(
                solution[f"assign_a{a}_t{t}"]
                for t in range(num_tasks)
            )
            return total == 1

        if ctype == "task_done_by_one_agent":
            t = constraint["task"]
            total = sum(
                solution[f"assign_a{a}_t{t}"]
                for a in range(num_agents)
            )
            return total == 1

        return False
