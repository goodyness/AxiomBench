"""Unit tests for ConstraintGenerator.generate_structure, render_prompt, and
get_difficulty_inputs.

Covers (per task 10.1 spec):
- generate_structure returns a ConstraintStructure with a valid problem_type
- model is an OR-Tools CpModel instance
- variables is a non-empty list
- constraints_list is a non-empty list
- render_prompt returns a non-empty string
- All prompt parameters are derived from params
- get_difficulty_inputs returns a dict with num_variables, num_constraints, problem_type
- For assignment: objective is not None
- For worker_scheduling and resource_allocation: objective is None
"""

import pytest
from ortools.sat.python import cp_model

from axiombench.generators.constraint_generator import (
    ConstraintGenerator,
    ConstraintStructure,
    PROBLEM_TYPES,
)

VALID_PROBLEM_TYPES = set(PROBLEM_TYPES)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def generator() -> ConstraintGenerator:
    return ConstraintGenerator()


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_structure(
    generator: ConstraintGenerator, problem_type: str, seed: int = 0
) -> ConstraintStructure:
    """Generate a structure for a specific problem type."""
    return generator.generate_structure(problem_type=problem_type, seed=seed)


# ---------------------------------------------------------------------------
# Tests: generate_structure — general
# ---------------------------------------------------------------------------

class TestGenerateStructureGeneral:
    def test_returns_constraint_structure(self, generator: ConstraintGenerator):
        structure = generator.generate_structure(seed=0)
        assert isinstance(structure, ConstraintStructure)

    def test_problem_type_is_valid(self, generator: ConstraintGenerator):
        for seed in range(20):
            structure = generator.generate_structure(seed=seed)
            assert structure.problem_type in VALID_PROBLEM_TYPES, (
                f"seed={seed}: unexpected problem_type={structure.problem_type!r}"
            )

    def test_model_is_cpmodel_instance(self, generator: ConstraintGenerator):
        for problem_type in PROBLEM_TYPES:
            structure = _make_structure(generator, problem_type)
            assert isinstance(structure.model, cp_model.CpModel), (
                f"problem_type={problem_type!r}: model is not a CpModel instance"
            )

    def test_variables_is_non_empty_list(self, generator: ConstraintGenerator):
        for problem_type in PROBLEM_TYPES:
            structure = _make_structure(generator, problem_type)
            assert isinstance(structure.variables, list), (
                f"problem_type={problem_type!r}: variables is not a list"
            )
            assert len(structure.variables) > 0, (
                f"problem_type={problem_type!r}: variables list is empty"
            )

    def test_constraints_list_is_non_empty_list(self, generator: ConstraintGenerator):
        for problem_type in PROBLEM_TYPES:
            structure = _make_structure(generator, problem_type)
            assert isinstance(structure.constraints_list, list), (
                f"problem_type={problem_type!r}: constraints_list is not a list"
            )
            assert len(structure.constraints_list) > 0, (
                f"problem_type={problem_type!r}: constraints_list is empty"
            )

    def test_params_is_dict(self, generator: ConstraintGenerator):
        for problem_type in PROBLEM_TYPES:
            structure = _make_structure(generator, problem_type)
            assert isinstance(structure.params, dict)

    def test_multiple_calls_produce_valid_structures(self, generator: ConstraintGenerator):
        for seed in range(15):
            structure = generator.generate_structure(seed=seed)
            assert isinstance(structure, ConstraintStructure)
            assert structure.problem_type in VALID_PROBLEM_TYPES
            assert len(structure.variables) > 0
            assert len(structure.constraints_list) > 0


# ---------------------------------------------------------------------------
# Tests: generate_structure — worker_scheduling
# ---------------------------------------------------------------------------

class TestWorkerScheduling:
    def test_objective_is_none(self, generator: ConstraintGenerator):
        for seed in range(10):
            structure = _make_structure(generator, "worker_scheduling", seed=seed)
            assert structure.objective is None, (
                f"seed={seed}: worker_scheduling objective should be None"
            )

    def test_params_has_required_keys(self, generator: ConstraintGenerator):
        structure = _make_structure(generator, "worker_scheduling")
        assert "num_workers" in structure.params
        assert "num_days" in structure.params
        assert "num_shifts" in structure.params

    def test_params_values_in_valid_ranges(self, generator: ConstraintGenerator):
        for seed in range(10):
            structure = _make_structure(generator, "worker_scheduling", seed=seed)
            p = structure.params
            assert 2 <= p["num_workers"] <= 5, (
                f"seed={seed}: num_workers={p['num_workers']} out of [2, 5]"
            )
            assert 3 <= p["num_days"] <= 7, (
                f"seed={seed}: num_days={p['num_days']} out of [3, 7]"
            )
            assert 2 <= p["num_shifts"] <= 3, (
                f"seed={seed}: num_shifts={p['num_shifts']} out of [2, 3]"
            )

    def test_variable_count_matches_params(self, generator: ConstraintGenerator):
        for seed in range(10):
            structure = _make_structure(generator, "worker_scheduling", seed=seed)
            p = structure.params
            expected = p["num_workers"] * p["num_days"] * p["num_shifts"]
            assert len(structure.variables) == expected, (
                f"seed={seed}: expected {expected} variables, "
                f"got {len(structure.variables)}"
            )

    def test_constraints_list_types(self, generator: ConstraintGenerator):
        structure = _make_structure(generator, "worker_scheduling")
        types = {c["type"] for c in structure.constraints_list}
        assert "exactly_one_worker_per_shift" in types
        assert "at_most_one_shift_per_worker_per_day" in types

    def test_constraints_list_count(self, generator: ConstraintGenerator):
        for seed in range(10):
            structure = _make_structure(generator, "worker_scheduling", seed=seed)
            p = structure.params
            # exactly_one_worker_per_shift: num_days * num_shifts
            # at_most_one_shift_per_worker_per_day: num_workers * num_days
            expected = (
                p["num_days"] * p["num_shifts"]
                + p["num_workers"] * p["num_days"]
            )
            assert len(structure.constraints_list) == expected, (
                f"seed={seed}: expected {expected} constraints, "
                f"got {len(structure.constraints_list)}"
            )

    def test_shift_coverage_constraints_have_day_and_shift(
        self, generator: ConstraintGenerator
    ):
        structure = _make_structure(generator, "worker_scheduling")
        for c in structure.constraints_list:
            if c["type"] == "exactly_one_worker_per_shift":
                assert "day" in c
                assert "shift" in c

    def test_worker_daily_limit_constraints_have_worker_and_day(
        self, generator: ConstraintGenerator
    ):
        structure = _make_structure(generator, "worker_scheduling")
        for c in structure.constraints_list:
            if c["type"] == "at_most_one_shift_per_worker_per_day":
                assert "worker" in c
                assert "day" in c


# ---------------------------------------------------------------------------
# Tests: generate_structure — resource_allocation
# ---------------------------------------------------------------------------

class TestResourceAllocation:
    def test_objective_is_none(self, generator: ConstraintGenerator):
        for seed in range(10):
            structure = _make_structure(generator, "resource_allocation", seed=seed)
            assert structure.objective is None, (
                f"seed={seed}: resource_allocation objective should be None"
            )

    def test_params_has_required_keys(self, generator: ConstraintGenerator):
        structure = _make_structure(generator, "resource_allocation")
        assert "num_items" in structure.params
        assert "num_bins" in structure.params
        assert "weights" in structure.params
        assert "capacity" in structure.params

    def test_params_values_in_valid_ranges(self, generator: ConstraintGenerator):
        for seed in range(10):
            structure = _make_structure(generator, "resource_allocation", seed=seed)
            p = structure.params
            assert 3 <= p["num_items"] <= 8, (
                f"seed={seed}: num_items={p['num_items']} out of [3, 8]"
            )
            assert 2 <= p["num_bins"] <= 4, (
                f"seed={seed}: num_bins={p['num_bins']} out of [2, 4]"
            )
            assert 15 <= p["capacity"] <= 30, (
                f"seed={seed}: capacity={p['capacity']} out of [15, 30]"
            )

    def test_weights_length_matches_num_items(self, generator: ConstraintGenerator):
        for seed in range(10):
            structure = _make_structure(generator, "resource_allocation", seed=seed)
            p = structure.params
            assert len(p["weights"]) == p["num_items"], (
                f"seed={seed}: weights length {len(p['weights'])} != "
                f"num_items {p['num_items']}"
            )

    def test_weights_values_in_valid_range(self, generator: ConstraintGenerator):
        for seed in range(10):
            structure = _make_structure(generator, "resource_allocation", seed=seed)
            for w in structure.params["weights"]:
                assert 1 <= w <= 10, f"seed={seed}: weight {w} out of [1, 10]"

    def test_variable_count_matches_params(self, generator: ConstraintGenerator):
        for seed in range(10):
            structure = _make_structure(generator, "resource_allocation", seed=seed)
            p = structure.params
            expected = p["num_items"] * p["num_bins"]
            assert len(structure.variables) == expected, (
                f"seed={seed}: expected {expected} variables, "
                f"got {len(structure.variables)}"
            )

    def test_constraints_list_types(self, generator: ConstraintGenerator):
        structure = _make_structure(generator, "resource_allocation")
        types = {c["type"] for c in structure.constraints_list}
        assert "item_assigned_once" in types
        assert "bin_capacity" in types

    def test_constraints_list_count(self, generator: ConstraintGenerator):
        for seed in range(10):
            structure = _make_structure(generator, "resource_allocation", seed=seed)
            p = structure.params
            # item_assigned_once: num_items; bin_capacity: num_bins
            expected = p["num_items"] + p["num_bins"]
            assert len(structure.constraints_list) == expected, (
                f"seed={seed}: expected {expected} constraints, "
                f"got {len(structure.constraints_list)}"
            )

    def test_item_assignment_constraints_have_item(
        self, generator: ConstraintGenerator
    ):
        structure = _make_structure(generator, "resource_allocation")
        for c in structure.constraints_list:
            if c["type"] == "item_assigned_once":
                assert "item" in c

    def test_bin_capacity_constraints_have_bin_and_capacity(
        self, generator: ConstraintGenerator
    ):
        structure = _make_structure(generator, "resource_allocation")
        for c in structure.constraints_list:
            if c["type"] == "bin_capacity":
                assert "bin" in c
                assert "capacity" in c


# ---------------------------------------------------------------------------
# Tests: generate_structure — assignment
# ---------------------------------------------------------------------------

class TestAssignment:
    def test_objective_is_not_none(self, generator: ConstraintGenerator):
        for seed in range(10):
            structure = _make_structure(generator, "assignment", seed=seed)
            assert structure.objective is not None, (
                f"seed={seed}: assignment objective should not be None"
            )

    def test_params_has_required_keys(self, generator: ConstraintGenerator):
        structure = _make_structure(generator, "assignment")
        assert "num_agents" in structure.params
        assert "num_tasks" in structure.params
        assert "costs" in structure.params

    def test_num_agents_equals_num_tasks(self, generator: ConstraintGenerator):
        for seed in range(10):
            structure = _make_structure(generator, "assignment", seed=seed)
            p = structure.params
            assert p["num_agents"] == p["num_tasks"], (
                f"seed={seed}: num_agents={p['num_agents']} != "
                f"num_tasks={p['num_tasks']}"
            )

    def test_params_values_in_valid_ranges(self, generator: ConstraintGenerator):
        for seed in range(10):
            structure = _make_structure(generator, "assignment", seed=seed)
            p = structure.params
            assert 3 <= p["num_agents"] <= 5, (
                f"seed={seed}: num_agents={p['num_agents']} out of [3, 5]"
            )

    def test_costs_matrix_shape(self, generator: ConstraintGenerator):
        for seed in range(10):
            structure = _make_structure(generator, "assignment", seed=seed)
            p = structure.params
            assert len(p["costs"]) == p["num_agents"]
            for row in p["costs"]:
                assert len(row) == p["num_tasks"]

    def test_costs_values_in_valid_range(self, generator: ConstraintGenerator):
        for seed in range(10):
            structure = _make_structure(generator, "assignment", seed=seed)
            for row in structure.params["costs"]:
                for cost in row:
                    assert 1 <= cost <= 20, f"seed={seed}: cost {cost} out of [1, 20]"

    def test_variable_count_matches_params(self, generator: ConstraintGenerator):
        for seed in range(10):
            structure = _make_structure(generator, "assignment", seed=seed)
            p = structure.params
            expected = p["num_agents"] * p["num_tasks"]
            assert len(structure.variables) == expected, (
                f"seed={seed}: expected {expected} variables, "
                f"got {len(structure.variables)}"
            )

    def test_constraints_list_types(self, generator: ConstraintGenerator):
        structure = _make_structure(generator, "assignment")
        types = {c["type"] for c in structure.constraints_list}
        assert "agent_does_one_task" in types
        assert "task_done_by_one_agent" in types

    def test_constraints_list_count(self, generator: ConstraintGenerator):
        for seed in range(10):
            structure = _make_structure(generator, "assignment", seed=seed)
            p = structure.params
            # agent_does_one_task: num_agents; task_done_by_one_agent: num_tasks
            expected = p["num_agents"] + p["num_tasks"]
            assert len(structure.constraints_list) == expected, (
                f"seed={seed}: expected {expected} constraints, "
                f"got {len(structure.constraints_list)}"
            )

    def test_agent_assignment_constraints_have_agent(
        self, generator: ConstraintGenerator
    ):
        structure = _make_structure(generator, "assignment")
        for c in structure.constraints_list:
            if c["type"] == "agent_does_one_task":
                assert "agent" in c

    def test_task_assignment_constraints_have_task(
        self, generator: ConstraintGenerator
    ):
        structure = _make_structure(generator, "assignment")
        for c in structure.constraints_list:
            if c["type"] == "task_done_by_one_agent":
                assert "task" in c


# ---------------------------------------------------------------------------
# Tests: render_prompt
# ---------------------------------------------------------------------------

class TestRenderPrompt:
    def test_returns_non_empty_string(self, generator: ConstraintGenerator):
        for problem_type in PROBLEM_TYPES:
            structure = _make_structure(generator, problem_type)
            prompt = generator.render_prompt(structure)
            assert isinstance(prompt, str)
            assert len(prompt) > 0, f"Empty prompt for problem_type={problem_type!r}"

    def test_worker_scheduling_prompt_contains_params(
        self, generator: ConstraintGenerator
    ):
        structure = _make_structure(generator, "worker_scheduling")
        prompt = generator.render_prompt(structure)
        p = structure.params
        assert str(p["num_workers"]) in prompt
        assert str(p["num_days"]) in prompt
        assert str(p["num_shifts"]) in prompt

    def test_worker_scheduling_prompt_content(self, generator: ConstraintGenerator):
        structure = _make_structure(generator, "worker_scheduling")
        prompt = generator.render_prompt(structure)
        assert "worker" in prompt.lower()
        assert "shift" in prompt.lower()
        assert "schedule" in prompt.lower() or "day" in prompt.lower()

    def test_resource_allocation_prompt_contains_params(
        self, generator: ConstraintGenerator
    ):
        structure = _make_structure(generator, "resource_allocation")
        prompt = generator.render_prompt(structure)
        p = structure.params
        assert str(p["num_items"]) in prompt
        assert str(p["num_bins"]) in prompt
        assert str(p["capacity"]) in prompt
        # weights list should appear in the prompt
        assert str(p["weights"]) in prompt

    def test_resource_allocation_prompt_content(self, generator: ConstraintGenerator):
        structure = _make_structure(generator, "resource_allocation")
        prompt = generator.render_prompt(structure)
        assert "bin" in prompt.lower()
        assert "capacity" in prompt.lower()

    def test_assignment_prompt_contains_params(self, generator: ConstraintGenerator):
        structure = _make_structure(generator, "assignment")
        prompt = generator.render_prompt(structure)
        p = structure.params
        assert str(p["num_agents"]) in prompt
        assert str(p["num_tasks"]) in prompt
        assert str(p["costs"]) in prompt

    def test_assignment_prompt_content(self, generator: ConstraintGenerator):
        structure = _make_structure(generator, "assignment")
        prompt = generator.render_prompt(structure)
        assert "agent" in prompt.lower()
        assert "task" in prompt.lower()
        assert "cost" in prompt.lower()

    def test_prompt_length_within_schema_limit(self, generator: ConstraintGenerator):
        """Prompt must be ≤ 4000 characters (Task schema constraint)."""
        for problem_type in PROBLEM_TYPES:
            structure = _make_structure(generator, problem_type)
            prompt = generator.render_prompt(structure)
            assert len(prompt) <= 4000, (
                f"problem_type={problem_type!r}: prompt length {len(prompt)} "
                f"exceeds 4000"
            )

    def test_all_problem_types_render_without_error(
        self, generator: ConstraintGenerator
    ):
        for seed in range(10):
            for problem_type in PROBLEM_TYPES:
                structure = _make_structure(generator, problem_type, seed=seed)
                prompt = generator.render_prompt(structure)
                assert isinstance(prompt, str) and len(prompt) > 0

    def test_worker_scheduling_exact_prompt_format(
        self, generator: ConstraintGenerator
    ):
        """Verify the prompt matches the specified template exactly."""
        structure = _make_structure(generator, "worker_scheduling", seed=42)
        prompt = generator.render_prompt(structure)
        p = structure.params
        expected = (
            f"Schedule {p['num_workers']} workers over {p['num_days']} days "
            f"with {p['num_shifts']} shifts per day, ensuring each shift is "
            f"covered by exactly one worker and no worker works more than one "
            f"shift per day. Find a valid schedule."
        )
        assert prompt == expected

    def test_resource_allocation_exact_prompt_format(
        self, generator: ConstraintGenerator
    ):
        structure = _make_structure(generator, "resource_allocation", seed=42)
        prompt = generator.render_prompt(structure)
        p = structure.params
        expected = (
            f"Assign {p['num_items']} items with weights {p['weights']} to "
            f"{p['num_bins']} bins, each with capacity {p['capacity']}. "
            f"Find a valid assignment where no bin exceeds its capacity."
        )
        assert prompt == expected

    def test_assignment_exact_prompt_format(self, generator: ConstraintGenerator):
        structure = _make_structure(generator, "assignment", seed=42)
        prompt = generator.render_prompt(structure)
        p = structure.params
        expected = (
            f"Assign {p['num_agents']} agents to {p['num_tasks']} tasks "
            f"(one-to-one) to minimize total cost. "
            f"Cost matrix: {p['costs']}. Find the optimal assignment."
        )
        assert prompt == expected


# ---------------------------------------------------------------------------
# Tests: get_difficulty_inputs
# ---------------------------------------------------------------------------

class TestGetDifficultyInputs:
    def test_returns_dict_with_required_keys(self, generator: ConstraintGenerator):
        for problem_type in PROBLEM_TYPES:
            structure = _make_structure(generator, problem_type)
            inputs = generator.get_difficulty_inputs(structure)
            assert isinstance(inputs, dict)
            required_keys = {"num_variables", "num_constraints", "problem_type"}
            assert required_keys.issubset(inputs.keys()), (
                f"problem_type={problem_type!r}: missing keys "
                f"{required_keys - inputs.keys()}"
            )

    def test_num_variables_matches_variables_list(
        self, generator: ConstraintGenerator
    ):
        for problem_type in PROBLEM_TYPES:
            structure = _make_structure(generator, problem_type)
            inputs = generator.get_difficulty_inputs(structure)
            assert inputs["num_variables"] == len(structure.variables), (
                f"problem_type={problem_type!r}: num_variables mismatch"
            )

    def test_num_constraints_matches_constraints_list(
        self, generator: ConstraintGenerator
    ):
        for problem_type in PROBLEM_TYPES:
            structure = _make_structure(generator, problem_type)
            inputs = generator.get_difficulty_inputs(structure)
            assert inputs["num_constraints"] == len(structure.constraints_list), (
                f"problem_type={problem_type!r}: num_constraints mismatch"
            )

    def test_problem_type_matches_structure(self, generator: ConstraintGenerator):
        for problem_type in PROBLEM_TYPES:
            structure = _make_structure(generator, problem_type)
            inputs = generator.get_difficulty_inputs(structure)
            assert inputs["problem_type"] == problem_type

    def test_num_variables_is_positive(self, generator: ConstraintGenerator):
        for problem_type in PROBLEM_TYPES:
            structure = _make_structure(generator, problem_type)
            inputs = generator.get_difficulty_inputs(structure)
            assert inputs["num_variables"] > 0

    def test_num_constraints_is_positive(self, generator: ConstraintGenerator):
        for problem_type in PROBLEM_TYPES:
            structure = _make_structure(generator, problem_type)
            inputs = generator.get_difficulty_inputs(structure)
            assert inputs["num_constraints"] > 0
