"""Unit tests for ConstraintSolver and ConstraintVerifier.

Covers:
- Solver returns a dict for each of the three problem types
- Solution dict keys match variable names in structure.variables
- Verifier returns True for a valid solution to each problem type
- Verifier returns False when a constraint is violated
- InfeasibleError is raised for an infeasible model
- Solver and Verifier agree on ConstraintGenerator output
"""

from __future__ import annotations

import copy

import pytest
from ortools.sat.python import cp_model

from axiombench.generators.constraint_generator import ConstraintGenerator
from axiombench.solvers.constraint_solver import ConstraintSolver, InfeasibleError
from axiombench.verifiers.constraint_verifier import ConstraintVerifier

generator = ConstraintGenerator()
solver = ConstraintSolver()
verifier = ConstraintVerifier()

PROBLEM_TYPES = ["worker_scheduling", "resource_allocation", "assignment"]


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def make_structure(problem_type: str, seed: int = 0):
    return generator.generate_structure(problem_type=problem_type, seed=seed)


def make_infeasible_model():
    """Build a trivially infeasible CpModel: x == 0 AND x == 1."""
    from axiombench.generators.constraint_generator import ConstraintStructure
    model = cp_model.CpModel()
    x = model.new_bool_var("x")
    model.add(x == 0)
    model.add(x == 1)
    return ConstraintStructure(
        problem_type="worker_scheduling",
        model=model,
        variables=[x],
        constraints_list=[],
        objective=None,
        params={"num_workers": 1, "num_days": 1, "num_shifts": 1},
    )


# ---------------------------------------------------------------------------
# Solver: returns dict for each problem type
# ---------------------------------------------------------------------------

class TestConstraintSolverReturnsDict:
    def test_worker_scheduling_returns_dict(self):
        structure = make_structure("worker_scheduling")
        result = solver.solve(structure)
        assert isinstance(result, dict)
        assert len(result) > 0

    def test_resource_allocation_returns_dict(self):
        structure = make_structure("resource_allocation")
        result = solver.solve(structure)
        assert isinstance(result, dict)
        assert len(result) > 0

    def test_assignment_returns_dict(self):
        structure = make_structure("assignment")
        result = solver.solve(structure)
        assert isinstance(result, dict)
        assert len(result) > 0


# ---------------------------------------------------------------------------
# Solver: solution dict keys match variable names
# ---------------------------------------------------------------------------

class TestSolutionDictKeys:
    def test_keys_match_variable_names_worker_scheduling(self):
        structure = make_structure("worker_scheduling")
        result = solver.solve(structure)
        expected_keys = {var.name for var in structure.variables}
        assert set(result.keys()) == expected_keys

    def test_keys_match_variable_names_resource_allocation(self):
        structure = make_structure("resource_allocation")
        result = solver.solve(structure)
        expected_keys = {var.name for var in structure.variables}
        assert set(result.keys()) == expected_keys

    def test_keys_match_variable_names_assignment(self):
        structure = make_structure("assignment")
        result = solver.solve(structure)
        expected_keys = {var.name for var in structure.variables}
        assert set(result.keys()) == expected_keys

    def test_values_are_integers(self):
        for problem_type in PROBLEM_TYPES:
            structure = make_structure(problem_type)
            result = solver.solve(structure)
            for v in result.values():
                assert isinstance(v, int), f"Expected int, got {type(v)} for {problem_type}"


# ---------------------------------------------------------------------------
# Verifier: returns True for valid solutions
# ---------------------------------------------------------------------------

class TestVerifierTrueForValidSolution:
    def test_worker_scheduling_valid_solution(self):
        structure = make_structure("worker_scheduling")
        solution = solver.solve(structure)
        assert verifier.verify(structure, solution) is True

    def test_resource_allocation_valid_solution(self):
        structure = make_structure("resource_allocation")
        solution = solver.solve(structure)
        assert verifier.verify(structure, solution) is True

    def test_assignment_valid_solution(self):
        structure = make_structure("assignment")
        solution = solver.solve(structure)
        assert verifier.verify(structure, solution) is True


# ---------------------------------------------------------------------------
# Verifier: returns False when a constraint is violated
# ---------------------------------------------------------------------------

class TestVerifierFalseOnViolation:
    def test_worker_scheduling_violated_by_flipping_variable(self):
        structure = make_structure("worker_scheduling", seed=1)
        solution = solver.solve(structure)
        # Corrupt: set ALL shift variables for day 0, shift 0 to 1
        # This violates exactly_one_worker_per_shift (sum > 1)
        corrupted = dict(solution)
        p = structure.params
        for w in range(p["num_workers"]):
            key = f"shift_w{w}_d0_s0"
            if key in corrupted:
                corrupted[key] = 1
        # Only corrupt if there are multiple workers (sum would be > 1)
        if p["num_workers"] > 1:
            assert verifier.verify(structure, corrupted) is False

    def test_resource_allocation_violated_by_assigning_item_to_two_bins(self):
        structure = make_structure("resource_allocation", seed=2)
        solution = solver.solve(structure)
        corrupted = dict(solution)
        p = structure.params
        # Assign item 0 to all bins (violates item_assigned_once)
        for b in range(p["num_bins"]):
            key = f"assign_i0_b{b}"
            if key in corrupted:
                corrupted[key] = 1
        if p["num_bins"] > 1:
            assert verifier.verify(structure, corrupted) is False

    def test_assignment_violated_by_assigning_agent_to_two_tasks(self):
        structure = make_structure("assignment", seed=3)
        solution = solver.solve(structure)
        corrupted = dict(solution)
        p = structure.params
        # Assign agent 0 to all tasks (violates agent_does_one_task)
        for t in range(p["num_tasks"]):
            key = f"assign_a0_t{t}"
            if key in corrupted:
                corrupted[key] = 1
        if p["num_tasks"] > 1:
            assert verifier.verify(structure, corrupted) is False


# ---------------------------------------------------------------------------
# Solver: InfeasibleError for infeasible model
# ---------------------------------------------------------------------------

class TestInfeasibleError:
    def test_raises_infeasible_error(self):
        structure = make_infeasible_model()
        with pytest.raises(InfeasibleError):
            solver.solve(structure)

    def test_infeasible_error_is_exception(self):
        assert issubclass(InfeasibleError, Exception)


# ---------------------------------------------------------------------------
# Solver and Verifier agree on ConstraintGenerator output
# ---------------------------------------------------------------------------

class TestSolverVerifierAgreement:
    def test_agree_on_all_problem_types(self):
        for problem_type in PROBLEM_TYPES:
            for seed in range(5):
                structure = make_structure(problem_type, seed=seed)
                solution = solver.solve(structure)
                assert verifier.verify(structure, solution) is True, (
                    f"Disagreement for problem_type={problem_type!r}, seed={seed}"
                )
