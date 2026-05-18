"""Constraint Solver for AxiomBench.

Solves OR-Tools CpModel instances using CP-SAT with a fixed random seed.
Implements Requirement 5.2.
"""

from __future__ import annotations

from typing import Any

from ortools.sat.python import cp_model

from axiombench.generators.base import InternalStructure
from axiombench.generators.constraint_generator import ConstraintStructure
from axiombench.solvers.base import BaseSolver


# ---------------------------------------------------------------------------
# Custom exceptions
# ---------------------------------------------------------------------------

class InfeasibleError(Exception):
    """Raised when OR-Tools determines the problem is infeasible."""


class SolverTimeoutError(Exception):
    """Raised when OR-Tools returns UNKNOWN or MODEL_INVALID status."""


# ---------------------------------------------------------------------------
# Solver
# ---------------------------------------------------------------------------

class ConstraintSolver(BaseSolver):
    """Solves a ConstraintStructure using OR-Tools CP-SAT with seed=42."""

    def solve(self, structure: InternalStructure) -> dict[str, int]:
        """Solve the constraint model and return a variable assignment dict.

        Args:
            structure: A ConstraintStructure containing the OR-Tools CpModel.

        Returns:
            Dict mapping variable name -> integer value for all variables.

        Raises:
            InfeasibleError: If the model is infeasible.
            SolverTimeoutError: If OR-Tools returns an unexpected status.
            TypeError: If structure is not a ConstraintStructure.
        """
        if not isinstance(structure, ConstraintStructure):
            raise TypeError(f"Expected ConstraintStructure, got {type(structure).__name__}")

        solver = cp_model.CpSolver()
        solver.parameters.random_seed = 42

        status = solver.solve(structure.model)

        if status in (cp_model.OPTIMAL, cp_model.FEASIBLE):
            return {var.name: solver.value(var) for var in structure.variables}

        if status == cp_model.INFEASIBLE:
            raise InfeasibleError(
                f"OR-Tools determined the {structure.problem_type} model is infeasible."
            )

        raise SolverTimeoutError(
            f"OR-Tools returned unexpected status {status} for {structure.problem_type}."
        )
