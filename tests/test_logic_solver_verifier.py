"""Unit tests for LogicSolver and LogicVerifier.

Covers:
- Solver returns a list of tuples
- Solver returns all valid arrangements for a known 3-entity structure with 1 adjacency_exclusion
- Solver returns empty list when no valid arrangement exists
- Verifier returns True when solver's result is correct
- Verifier returns False when given wrong count
- Verifier returns False when given wrong set of arrangements
- Solver and Verifier agree on the same known structure
- All four constraint types tested individually with known expected results
"""

from __future__ import annotations

import itertools

import pytest

from axiombench.generators.logic_generator import LogicConstraint, LogicStructure
from axiombench.solvers.logic_solver import LogicSolver
from axiombench.verifiers.logic_verifier import LogicVerifier


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def make_structure(entities: list[str], constraints: list[LogicConstraint]) -> LogicStructure:
    return LogicStructure(
        entities=entities,
        positions=len(entities),
        constraints=constraints,
    )


solver = LogicSolver()
verifier = LogicVerifier()


# ---------------------------------------------------------------------------
# 1. Solver returns a list of tuples
# ---------------------------------------------------------------------------

class TestSolverReturnType:
    def test_returns_list(self):
        structure = make_structure(["A", "B", "C"], [])
        result = solver.solve(structure)
        assert isinstance(result, list)

    def test_elements_are_tuples(self):
        structure = make_structure(["A", "B", "C"], [])
        result = solver.solve(structure)
        assert len(result) > 0
        for item in result:
            assert isinstance(item, tuple)

    def test_tuples_contain_strings(self):
        structure = make_structure(["A", "B", "C"], [])
        result = solver.solve(structure)
        for tup in result:
            for elem in tup:
                assert isinstance(elem, str)


# ---------------------------------------------------------------------------
# 2. Solver returns all valid arrangements for a known 3-entity structure
#    with 1 adjacency_exclusion
# ---------------------------------------------------------------------------

class TestSolverAdjacencyExclusion:
    """A, B, C with constraint: A cannot be immediately next to B.

    All 3! = 6 permutations:
      (A,B,C) -> A adj B -> INVALID
      (A,C,B) -> A not adj B -> VALID
      (B,A,C) -> B adj A -> INVALID
      (B,C,A) -> B not adj A -> VALID
      (C,A,B) -> A adj B -> INVALID
      (C,B,A) -> B adj A -> INVALID
    Expected valid: {(A,C,B), (B,C,A)}
    """

    def setup_method(self):
        self.structure = make_structure(
            ["A", "B", "C"],
            [LogicConstraint(type="adjacency_exclusion", params={"x": "A", "y": "B"})],
        )
        self.expected = frozenset([("A", "C", "B"), ("B", "C", "A")])

    def test_correct_count(self):
        result = solver.solve(self.structure)
        assert len(result) == 2

    def test_correct_arrangements(self):
        result = solver.solve(self.structure)
        assert frozenset(result) == self.expected

    def test_no_invalid_arrangements(self):
        result = solver.solve(self.structure)
        for arr in result:
            idx_a = arr.index("A")
            idx_b = arr.index("B")
            assert abs(idx_a - idx_b) != 1, f"Invalid arrangement returned: {arr}"


# ---------------------------------------------------------------------------
# 3. Solver returns empty list when no valid arrangement exists
# ---------------------------------------------------------------------------

class TestSolverNoSolution:
    """3 entities A, B, C with contradictory positional anchors:
    A must be at position 1 AND B must be at position 1 — impossible.
    """

    def test_empty_list_on_contradiction(self):
        structure = make_structure(
            ["A", "B", "C"],
            [
                LogicConstraint(type="positional_anchor", params={"entity": "A", "pos": 1}),
                LogicConstraint(type="positional_anchor", params={"entity": "B", "pos": 1}),
            ],
        )
        result = solver.solve(structure)
        assert result == []

    def test_empty_list_all_adjacency_excluded(self):
        """With 3 entities and all pairs excluded from adjacency, no arrangement is valid
        because in a 3-element sequence every element is adjacent to at least one other."""
        structure = make_structure(
            ["A", "B", "C"],
            [
                LogicConstraint(type="adjacency_exclusion", params={"x": "A", "y": "B"}),
                LogicConstraint(type="adjacency_exclusion", params={"x": "A", "y": "C"}),
                LogicConstraint(type="adjacency_exclusion", params={"x": "B", "y": "C"}),
            ],
        )
        result = solver.solve(structure)
        assert result == []


# ---------------------------------------------------------------------------
# 4. Verifier returns True when solver's result is correct
# ---------------------------------------------------------------------------

class TestVerifierTrueOnCorrectResult:
    def test_verifier_agrees_with_correct_solver_result(self):
        structure = make_structure(
            ["A", "B", "C"],
            [LogicConstraint(type="adjacency_exclusion", params={"x": "A", "y": "B"})],
        )
        correct_answer = [("A", "C", "B"), ("B", "C", "A")]
        assert verifier.verify(structure, correct_answer) is True

    def test_verifier_agrees_on_empty_solution(self):
        structure = make_structure(
            ["A", "B", "C"],
            [
                LogicConstraint(type="positional_anchor", params={"entity": "A", "pos": 1}),
                LogicConstraint(type="positional_anchor", params={"entity": "B", "pos": 1}),
            ],
        )
        assert verifier.verify(structure, []) is True

    def test_verifier_agrees_on_unconstrained_structure(self):
        """No constraints: all 3! = 6 permutations are valid."""
        structure = make_structure(["A", "B", "C"], [])
        all_perms = list(itertools.permutations(["A", "B", "C"]))
        assert verifier.verify(structure, all_perms) is True


# ---------------------------------------------------------------------------
# 5. Verifier returns False when given wrong count
# ---------------------------------------------------------------------------

class TestVerifierFalseOnWrongCount:
    def test_too_few_arrangements(self):
        structure = make_structure(
            ["A", "B", "C"],
            [LogicConstraint(type="adjacency_exclusion", params={"x": "A", "y": "B"})],
        )
        # Correct answer has 2 arrangements; provide only 1
        wrong_answer = [("A", "C", "B")]
        assert verifier.verify(structure, wrong_answer) is False

    def test_too_many_arrangements(self):
        structure = make_structure(
            ["A", "B", "C"],
            [LogicConstraint(type="adjacency_exclusion", params={"x": "A", "y": "B"})],
        )
        # Correct answer has 2; provide 3
        wrong_answer = [("A", "C", "B"), ("B", "C", "A"), ("C", "A", "B")]
        assert verifier.verify(structure, wrong_answer) is False


# ---------------------------------------------------------------------------
# 6. Verifier returns False when given wrong set of arrangements
# ---------------------------------------------------------------------------

class TestVerifierFalseOnWrongSet:
    def test_wrong_arrangements_same_count(self):
        structure = make_structure(
            ["A", "B", "C"],
            [LogicConstraint(type="adjacency_exclusion", params={"x": "A", "y": "B"})],
        )
        # Correct: {(A,C,B), (B,C,A)}; provide wrong set of same size
        wrong_answer = [("A", "B", "C"), ("C", "A", "B")]
        assert verifier.verify(structure, wrong_answer) is False

    def test_one_correct_one_wrong(self):
        structure = make_structure(
            ["A", "B", "C"],
            [LogicConstraint(type="adjacency_exclusion", params={"x": "A", "y": "B"})],
        )
        wrong_answer = [("A", "C", "B"), ("A", "B", "C")]  # second is invalid
        assert verifier.verify(structure, wrong_answer) is False


# ---------------------------------------------------------------------------
# 7. Solver and Verifier agree on the same known structure
# ---------------------------------------------------------------------------

class TestSolverVerifierAgreement:
    def test_agree_on_adjacency_exclusion(self):
        structure = make_structure(
            ["A", "B", "C"],
            [LogicConstraint(type="adjacency_exclusion", params={"x": "A", "y": "B"})],
        )
        result = solver.solve(structure)
        assert verifier.verify(structure, result) is True

    def test_agree_on_no_constraints(self):
        structure = make_structure(["X", "Y", "Z"], [])
        result = solver.solve(structure)
        assert verifier.verify(structure, result) is True

    def test_agree_on_empty_solution(self):
        structure = make_structure(
            ["A", "B", "C"],
            [
                LogicConstraint(type="positional_anchor", params={"entity": "A", "pos": 1}),
                LogicConstraint(type="positional_anchor", params={"entity": "B", "pos": 1}),
            ],
        )
        result = solver.solve(structure)
        assert verifier.verify(structure, result) is True

    def test_agree_on_4_entities(self):
        structure = make_structure(
            ["Alice", "Bob", "Carol", "Dave"],
            [
                LogicConstraint(type="relative_ordering", params={"x": "Alice", "y": "Bob"}),
                LogicConstraint(type="adjacency_exclusion", params={"x": "Carol", "y": "Dave"}),
            ],
        )
        result = solver.solve(structure)
        assert verifier.verify(structure, result) is True


# ---------------------------------------------------------------------------
# 8. All four constraint types tested individually with known expected results
# ---------------------------------------------------------------------------

class TestConstraintTypesIndividually:

    # --- adjacency_exclusion ---

    def test_adjacency_exclusion_known_result(self):
        """A, B, C: A not adjacent to B → 2 valid arrangements."""
        structure = make_structure(
            ["A", "B", "C"],
            [LogicConstraint(type="adjacency_exclusion", params={"x": "A", "y": "B"})],
        )
        result = solver.solve(structure)
        assert frozenset(result) == frozenset([("A", "C", "B"), ("B", "C", "A")])

    def test_adjacency_exclusion_verifier_agrees(self):
        structure = make_structure(
            ["A", "B", "C"],
            [LogicConstraint(type="adjacency_exclusion", params={"x": "A", "y": "B"})],
        )
        result = solver.solve(structure)
        assert verifier.verify(structure, result) is True

    # --- positional_anchor ---

    def test_positional_anchor_pos1_known_result(self):
        """A, B, C: A must be at position 1 → 2 valid arrangements: (A,B,C) and (A,C,B)."""
        structure = make_structure(
            ["A", "B", "C"],
            [LogicConstraint(type="positional_anchor", params={"entity": "A", "pos": 1})],
        )
        result = solver.solve(structure)
        assert len(result) == 2
        for arr in result:
            assert arr[0] == "A", f"Expected A at position 1, got {arr}"

    def test_positional_anchor_pos3_known_result(self):
        """A, B, C: A must be at position 3 → 2 valid arrangements: (B,C,A) and (C,B,A)."""
        structure = make_structure(
            ["A", "B", "C"],
            [LogicConstraint(type="positional_anchor", params={"entity": "A", "pos": 3})],
        )
        result = solver.solve(structure)
        assert len(result) == 2
        for arr in result:
            assert arr[2] == "A", f"Expected A at position 3, got {arr}"

    def test_positional_anchor_verifier_agrees(self):
        structure = make_structure(
            ["A", "B", "C"],
            [LogicConstraint(type="positional_anchor", params={"entity": "A", "pos": 1})],
        )
        result = solver.solve(structure)
        assert verifier.verify(structure, result) is True

    # --- relative_ordering ---

    def test_relative_ordering_known_result(self):
        """A, B, C: A must appear before B.
        Valid: (A,B,C), (A,C,B), (C,A,B) → 3 arrangements."""
        structure = make_structure(
            ["A", "B", "C"],
            [LogicConstraint(type="relative_ordering", params={"x": "A", "y": "B"})],
        )
        result = solver.solve(structure)
        assert len(result) == 3
        for arr in result:
            assert arr.index("A") < arr.index("B"), f"A not before B in {arr}"

    def test_relative_ordering_verifier_agrees(self):
        structure = make_structure(
            ["A", "B", "C"],
            [LogicConstraint(type="relative_ordering", params={"x": "A", "y": "B"})],
        )
        result = solver.solve(structure)
        assert verifier.verify(structure, result) is True

    # --- group_separation ---

    def test_group_separation_known_result(self):
        """A, B, C: group {A, B} must not be in consecutive positions.
        Invalid: (A,B,C), (B,A,C), (C,A,B), (C,B,A) → 4 invalid
        Valid: (A,C,B), (B,C,A) → 2 valid arrangements."""
        structure = make_structure(
            ["A", "B", "C"],
            [LogicConstraint(type="group_separation", params={"group": ["A", "B"]})],
        )
        result = solver.solve(structure)
        assert len(result) == 2
        expected = frozenset([("A", "C", "B"), ("B", "C", "A")])
        assert frozenset(result) == expected

    def test_group_separation_verifier_agrees(self):
        structure = make_structure(
            ["A", "B", "C"],
            [LogicConstraint(type="group_separation", params={"group": ["A", "B"]})],
        )
        result = solver.solve(structure)
        assert verifier.verify(structure, result) is True

    def test_group_separation_three_members(self):
        """A, B, C, D: group {A, B, C} — no two of A/B/C may be adjacent.
        Solver and verifier must agree."""
        structure = make_structure(
            ["A", "B", "C", "D"],
            [LogicConstraint(type="group_separation", params={"group": ["A", "B", "C"]})],
        )
        result = solver.solve(structure)
        # Verify no two group members are adjacent in any returned arrangement
        group_set = {"A", "B", "C"}
        for arr in result:
            for i in range(len(arr) - 1):
                assert not (arr[i] in group_set and arr[i + 1] in group_set), (
                    f"Adjacent group members in {arr}"
                )
        assert verifier.verify(structure, result) is True
