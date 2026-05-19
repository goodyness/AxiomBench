"""Logic Verifier: independently confirms the Solver's result.

Uses a completely independent predicate implementation (no shared code with
the solver) to satisfy the dual-algorithm verification requirement.

The verifier generates all permutations of the entity list, filters out those
that violate any constraint, then compares the count and members (as frozenset)
of valid arrangements to the Solver's result.
"""

from __future__ import annotations

import itertools
from typing import Any

from axiombench.generators.base import InternalStructure
from axiombench.generators.logic_generator import LogicConstraint, LogicStructure
from axiombench.verifiers.base import BaseVerifier


# ---------------------------------------------------------------------------
# Constraint predicates (Verifier-side — independent implementation)
# ---------------------------------------------------------------------------

def _verifier_adjacency_exclusion(perm: tuple[str, ...], params: dict[str, Any]) -> bool:
    """Return True if the permutation is VALID (X and Y are NOT adjacent)."""
    x, y = params["x"], params["y"]
    n = len(perm)
    for i in range(n):
        if perm[i] == x:
            # Check left and right neighbours
            if i > 0 and perm[i - 1] == y:
                return False
            if i < n - 1 and perm[i + 1] == y:
                return False
        elif perm[i] == y:
            if i > 0 and perm[i - 1] == x:
                return False
            if i < n - 1 and perm[i + 1] == x:
                return False
    return True


def _verifier_positional_anchor(perm: tuple[str, ...], params: dict[str, Any]) -> bool:
    """Return True if the permutation is VALID (entity IS at the required position)."""
    entity = params["entity"]
    pos = params["pos"]  # 1-indexed
    required_index = pos - 1
    if required_index < 0 or required_index >= len(perm):
        return False  # position out of range — constraint cannot be satisfied
    return perm[required_index] == entity


def _verifier_relative_ordering(perm: tuple[str, ...], params: dict[str, Any]) -> bool:
    """Return True if the permutation is VALID (X appears before Y)."""
    x, y = params["x"], params["y"]
    found_x = False
    for entity in perm:
        if entity == x:
            found_x = True
        elif entity == y:
            # Y encountered — valid only if X was already seen
            return found_x
    return True  # Y not present — constraint vacuously satisfied


def _verifier_group_separation(perm: tuple[str, ...], params: dict[str, Any]) -> bool:
    """Return True if the permutation is VALID (no two group members are adjacent)."""
    group_set = set(params["group"])
    for i in range(len(perm) - 1):
        if perm[i] in group_set and perm[i + 1] in group_set:
            return False
    return True


def _verifier_distance_at_least(perm: tuple[str, ...], params: dict[str, Any]) -> bool:
    """Return True if |pos(X) - pos(Y)| >= d."""
    x, y, d = params["x"], params["y"], params["d"]
    pos_x = pos_y = None
    for i, name in enumerate(perm):
        if name == x:
            pos_x = i
        elif name == y:
            pos_y = i
    if pos_x is None or pos_y is None:
        return True
    return abs(pos_x - pos_y) >= d


def _verifier_not_between(perm: tuple[str, ...], params: dict[str, Any]) -> bool:
    """Return True if X is NOT strictly between Y and Z positionally."""
    x, y, z = params["x"], params["y"], params["z"]
    pos_x = pos_y = pos_z = None
    for i, name in enumerate(perm):
        if name == x:
            pos_x = i
        elif name == y:
            pos_y = i
        elif name == z:
            pos_z = i
    if pos_x is None or pos_y is None or pos_z is None:
        return True
    lo, hi = min(pos_y, pos_z), max(pos_y, pos_z)
    return not (lo < pos_x < hi)


def _verifier_chain_ordering(perm: tuple[str, ...], params: dict[str, Any]) -> bool:
    """Return True if pos(A) < pos(B) < pos(C)."""
    a, b, c = params["a"], params["b"], params["c"]
    pos_a = pos_b = pos_c = None
    for i, name in enumerate(perm):
        if name == a:
            pos_a = i
        elif name == b:
            pos_b = i
        elif name == c:
            pos_c = i
    if pos_a is None or pos_b is None or pos_c is None:
        return True
    return pos_a < pos_b < pos_c


_VERIFIER_PREDICATES = {
    "adjacency_exclusion": _verifier_adjacency_exclusion,
    "positional_anchor": _verifier_positional_anchor,
    "relative_ordering": _verifier_relative_ordering,
    "group_separation": _verifier_group_separation,
    "distance_at_least": _verifier_distance_at_least,
    "not_between": _verifier_not_between,
    "chain_ordering": _verifier_chain_ordering,
}


def _arrangement_is_valid_verifier(
    perm: tuple[str, ...],
    constraints: list[LogicConstraint],
) -> bool:
    """Return True iff the permutation satisfies all constraints (verifier-side)."""
    for constraint in constraints:
        predicate = _VERIFIER_PREDICATES[constraint.type]
        if not predicate(perm, constraint.params):
            return False
    return True


# ---------------------------------------------------------------------------
# Verifier
# ---------------------------------------------------------------------------

class LogicVerifier(BaseVerifier):
    """Independently confirms the Solver's result via permutation enumeration.

    Generates all permutations of the entity list, filters out those that
    violate any constraint, then compares the count and members (as frozenset
    of frozensets) to the Solver's result.
    """

    def verify(self, structure: InternalStructure, solver_answer: Any) -> bool:
        """Return True iff the verifier's independent enumeration agrees with solver_answer.

        Agreement requires:
        1. The count of valid arrangements matches.
        2. The set of valid arrangements (as frozenset of frozensets) matches.
        """
        if not isinstance(structure, LogicStructure):
            raise TypeError(f"Expected LogicStructure, got {type(structure).__name__}")

        # Independent enumeration
        verifier_valid: list[tuple[str, ...]] = []
        for perm in itertools.permutations(structure.entities):
            if _arrangement_is_valid_verifier(perm, structure.constraints):
                verifier_valid.append(perm)

        # Compare count
        if len(verifier_valid) != len(solver_answer):
            return False

        # Compare members (order-insensitive, using frozenset of tuples)
        verifier_set = frozenset(verifier_valid)
        solver_set = frozenset(tuple(arr) for arr in solver_answer)
        return verifier_set == solver_set
