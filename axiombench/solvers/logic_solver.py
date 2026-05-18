"""Logic Solver: enumerates all valid arrangements via itertools permutations.

Uses independent constraint predicate implementations (not shared with the
verifier) to satisfy the dual-algorithm verification requirement.
"""

from __future__ import annotations

import itertools
from typing import Any

from axiombench.generators.base import InternalStructure
from axiombench.generators.logic_generator import LogicConstraint, LogicStructure
from axiombench.solvers.base import BaseSolver


# ---------------------------------------------------------------------------
# Constraint predicates (Solver-side)
# ---------------------------------------------------------------------------

def _solver_adjacency_exclusion(arrangement: tuple[str, ...], params: dict[str, Any]) -> bool:
    """Return True if the arrangement is VALID (X and Y are NOT adjacent)."""
    x, y = params["x"], params["y"]
    try:
        idx_x = arrangement.index(x)
        idx_y = arrangement.index(y)
    except ValueError:
        return True  # entity not present — constraint vacuously satisfied
    return abs(idx_x - idx_y) != 1


def _solver_positional_anchor(arrangement: tuple[str, ...], params: dict[str, Any]) -> bool:
    """Return True if the arrangement is VALID (entity IS at the required position)."""
    entity = params["entity"]
    pos = params["pos"]  # 1-indexed
    try:
        idx = arrangement.index(entity)
    except ValueError:
        return True  # entity not present — constraint vacuously satisfied
    return idx == pos - 1  # convert to 0-indexed


def _solver_relative_ordering(arrangement: tuple[str, ...], params: dict[str, Any]) -> bool:
    """Return True if the arrangement is VALID (X appears before Y)."""
    x, y = params["x"], params["y"]
    try:
        idx_x = arrangement.index(x)
        idx_y = arrangement.index(y)
    except ValueError:
        return True  # entity not present — constraint vacuously satisfied
    return idx_x < idx_y


def _solver_group_separation(arrangement: tuple[str, ...], params: dict[str, Any]) -> bool:
    """Return True if the arrangement is VALID (no two group members are adjacent)."""
    group: list[str] = params["group"]
    indices = []
    for entity in group:
        try:
            indices.append(arrangement.index(entity))
        except ValueError:
            pass  # entity not present — skip
    # Check every pair of group members
    for i in range(len(indices)):
        for j in range(i + 1, len(indices)):
            if abs(indices[i] - indices[j]) == 1:
                return False
    return True


_SOLVER_PREDICATES = {
    "adjacency_exclusion": _solver_adjacency_exclusion,
    "positional_anchor": _solver_positional_anchor,
    "relative_ordering": _solver_relative_ordering,
    "group_separation": _solver_group_separation,
}


def _arrangement_is_valid_solver(
    arrangement: tuple[str, ...],
    constraints: list[LogicConstraint],
) -> bool:
    """Return True iff the arrangement satisfies all constraints (solver-side)."""
    for constraint in constraints:
        predicate = _SOLVER_PREDICATES[constraint.type]
        if not predicate(arrangement, constraint.params):
            return False
    return True


# ---------------------------------------------------------------------------
# Solver
# ---------------------------------------------------------------------------

class LogicSolver(BaseSolver):
    """Enumerates all valid arrangements using itertools permutation enumeration."""

    def solve(self, structure: InternalStructure) -> list[tuple[str, ...]]:
        """Return all valid arrangements as a list of tuples.

        Each tuple is a permutation of structure.entities that satisfies
        every constraint in structure.constraints.
        """
        if not isinstance(structure, LogicStructure):
            raise TypeError(f"Expected LogicStructure, got {type(structure).__name__}")

        valid: list[tuple[str, ...]] = []
        for perm in itertools.permutations(structure.entities):
            if _arrangement_is_valid_solver(perm, structure.constraints):
                valid.append(perm)
        return valid
