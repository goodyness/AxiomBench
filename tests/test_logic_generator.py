"""Unit tests for LogicGenerator.generate_structure and render_prompt.

Covers:
- generate_structure returns a LogicStructure with entity_count ∈ [3, 8]
- generate_structure returns a LogicStructure with constraint_count ∈ [1, 6]
- positions == len(entities)
- Each constraint has a valid type from the four supported types
- render_prompt returns a non-empty string
- Number of constraint sentences in the prompt equals constraint_count
- get_difficulty_inputs returns a dict with the required keys
- Calling generate_structure multiple times produces valid structures
- No two positional anchors for the same entity at different positions
"""

import re
import pytest

from axiombench.generators.logic_generator import (
    LogicGenerator,
    LogicStructure,
    LogicConstraint,
)

VALID_CONSTRAINT_TYPES = {
    "adjacency_exclusion",
    "positional_anchor",
    "relative_ordering",
    "group_separation",
    "distance_at_least",
    "not_between",
    "chain_ordering",
}

# Regex patterns that match each constraint sentence template
_CONSTRAINT_PATTERNS = [
    re.compile(r".+ cannot sit immediately next to .+\."),
    re.compile(r".+ must sit at position \d+\."),
    re.compile(r".+ must sit before .+\."),
    re.compile(r"No two of .+ may sit in consecutive positions\."),
]


def _count_constraint_sentences(prompt: str) -> int:
    """Count numbered constraint lines in the prompt (e.g. '1. ...', '2. ...')."""
    count = 0
    for line in prompt.splitlines():
        line = line.strip()
        # Match lines starting with a number and period: "1. ...", "2. ..."
        if line and line[0].isdigit() and '. ' in line:
            count += 1
    return count


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def generator() -> LogicGenerator:
    return LogicGenerator()


# ---------------------------------------------------------------------------
# Tests: generate_structure
# ---------------------------------------------------------------------------

class TestGenerateStructure:
    def test_returns_logic_structure(self, generator: LogicGenerator):
        structure = generator.generate_structure()
        assert isinstance(structure, LogicStructure)

    def test_entity_count_in_valid_range(self, generator: LogicGenerator):
        for seed in range(30):
            structure = generator.generate_structure(seed=seed)
            assert 3 <= len(structure.entities) <= 10, (
                f"seed={seed}: entity_count={len(structure.entities)} out of [3, 10]"
            )

    def test_constraint_count_in_valid_range(self, generator: LogicGenerator):
        for seed in range(30):
            structure = generator.generate_structure(seed=seed)
            assert 1 <= len(structure.constraints) <= 8, (
                f"seed={seed}: constraint_count={len(structure.constraints)} out of [1, 8]"
            )

    def test_positions_equals_len_entities(self, generator: LogicGenerator):
        for seed in range(20):
            structure = generator.generate_structure(seed=seed)
            assert structure.positions == len(structure.entities), (
                f"seed={seed}: positions={structure.positions} != len(entities)={len(structure.entities)}"
            )

    def test_each_constraint_has_valid_type(self, generator: LogicGenerator):
        for seed in range(30):
            structure = generator.generate_structure(seed=seed)
            for c in structure.constraints:
                assert c.type in VALID_CONSTRAINT_TYPES, (
                    f"seed={seed}: unknown constraint type {c.type!r}"
                )

    def test_explicit_entity_count_respected(self, generator: LogicGenerator):
        for entity_count in range(3, 9):
            structure = generator.generate_structure(entity_count=entity_count, seed=0)
            assert len(structure.entities) == entity_count

    def test_explicit_constraint_count_respected(self, generator: LogicGenerator):
        for constraint_count in range(1, 7):
            structure = generator.generate_structure(
                entity_count=5, constraint_count=constraint_count, seed=0
            )
            assert len(structure.constraints) == constraint_count

    def test_no_contradictory_positional_anchors(self, generator: LogicGenerator):
        """Same entity must not be anchored to two different positions."""
        for seed in range(50):
            structure = generator.generate_structure(seed=seed)
            anchor_map: dict[str, int] = {}
            for c in structure.constraints:
                if c.type == "positional_anchor":
                    entity = c.params["entity"]
                    pos = c.params["pos"]
                    if entity in anchor_map:
                        assert anchor_map[entity] == pos, (
                            f"seed={seed}: entity '{entity}' anchored to both "
                            f"{anchor_map[entity]} and {pos}"
                        )
                    else:
                        anchor_map[entity] = pos

    def test_multiple_calls_produce_valid_structures(self, generator: LogicGenerator):
        """Calling generate_structure many times always yields valid structures."""
        for seed in range(50):
            structure = generator.generate_structure(seed=seed)
            assert isinstance(structure, LogicStructure)
            assert 3 <= len(structure.entities) <= 10
            assert 1 <= len(structure.constraints) <= 8
            assert structure.positions == len(structure.entities)
            for c in structure.constraints:
                assert c.type in VALID_CONSTRAINT_TYPES

    def test_entities_are_unique(self, generator: LogicGenerator):
        for seed in range(20):
            structure = generator.generate_structure(seed=seed)
            assert len(structure.entities) == len(set(structure.entities)), (
                f"seed={seed}: duplicate entities found"
            )

    def test_positional_anchor_pos_is_1_or_n(self, generator: LogicGenerator):
        """Positional anchors must use position 1 or N (the last position)."""
        for seed in range(50):
            structure = generator.generate_structure(seed=seed)
            n = structure.positions
            for c in structure.constraints:
                if c.type == "positional_anchor":
                    assert c.params["pos"] in (1, n), (
                        f"seed={seed}: positional anchor pos={c.params['pos']} "
                        f"not in {{1, {n}}}"
                    )


# ---------------------------------------------------------------------------
# Tests: render_prompt
# ---------------------------------------------------------------------------

class TestRenderPrompt:
    def test_returns_non_empty_string(self, generator: LogicGenerator):
        structure = generator.generate_structure(seed=0)
        prompt = generator.render_prompt(structure)
        assert isinstance(prompt, str)
        assert len(prompt) > 0

    def test_constraint_sentence_count_matches_constraint_count(
        self, generator: LogicGenerator
    ):
        for seed in range(30):
            structure = generator.generate_structure(seed=seed)
            prompt = generator.render_prompt(structure)
            sentence_count = _count_constraint_sentences(prompt)
            assert sentence_count == len(structure.constraints), (
                f"seed={seed}: prompt has {sentence_count} constraint sentences "
                f"but structure has {len(structure.constraints)} constraints.\n"
                f"Prompt:\n{prompt}"
            )

    def test_prompt_contains_deep_quality_sections(self, generator: LogicGenerator):
        structure = generator.generate_structure(seed=0)
        prompt = generator.render_prompt(structure)
        for required in (
            "Task:",
            "Background Scenario:",
            "Deliverables & Requirements:",
            "Why this prompt is hard:",
            "Why it is a good prompt:",
            "Verifiable:",
            "Requires Code:",
            "Outcome-verified:",
        ):
            assert required in prompt
        assert "COMPLETE set" in prompt

    def test_prompt_contains_all_entity_names(self, generator: LogicGenerator):
        structure = generator.generate_structure(seed=0)
        prompt = generator.render_prompt(structure)
        for entity in structure.entities:
            assert entity in prompt, f"Entity '{entity}' missing from prompt"

    def test_adjacency_exclusion_sentence_format(self, generator: LogicGenerator):
        """Verify the exact sentence template for adjacency_exclusion."""
        structure = generator.generate_structure(seed=0)
        prompt = generator.render_prompt(structure)
        for c in structure.constraints:
            if c.type == "adjacency_exclusion":
                expected = (
                    f"{c.params['x']} cannot sit immediately next to {c.params['y']}."
                )
                assert expected in prompt, (
                    f"Expected sentence not found: {expected!r}\nPrompt:\n{prompt}"
                )

    def test_positional_anchor_sentence_format(self, generator: LogicGenerator):
        """Verify the exact sentence template for positional_anchor."""
        structure = generator.generate_structure(seed=0)
        prompt = generator.render_prompt(structure)
        for c in structure.constraints:
            if c.type == "positional_anchor":
                expected = (
                    f"{c.params['entity']} must sit at position {c.params['pos']}."
                )
                assert expected in prompt, (
                    f"Expected sentence not found: {expected!r}\nPrompt:\n{prompt}"
                )

    def test_relative_ordering_sentence_format(self, generator: LogicGenerator):
        """Verify the exact sentence template for relative_ordering."""
        structure = generator.generate_structure(seed=0)
        prompt = generator.render_prompt(structure)
        for c in structure.constraints:
            if c.type == "relative_ordering":
                expected = f"{c.params['x']} must sit before {c.params['y']}."
                assert expected in prompt, (
                    f"Expected sentence not found: {expected!r}\nPrompt:\n{prompt}"
                )

    def test_group_separation_sentence_format(self, generator: LogicGenerator):
        """Verify the exact sentence template for group_separation."""
        structure = generator.generate_structure(seed=0)
        prompt = generator.render_prompt(structure)
        for c in structure.constraints:
            if c.type == "group_separation":
                group_str = ", ".join(c.params["group"])
                expected = f"No two of {group_str} may sit in consecutive positions."
                assert expected in prompt, (
                    f"Expected sentence not found: {expected!r}\nPrompt:\n{prompt}"
                )

    def test_all_four_constraint_types_render_correctly(
        self, generator: LogicGenerator
    ):
        """Force all four constraint types and verify each renders to exactly one sentence."""
        # Build a structure manually with one of each type
        entities = ["Alice", "Bob", "Carol", "Dave"]
        constraints = [
            LogicConstraint(
                type="adjacency_exclusion", params={"x": "Alice", "y": "Bob"}
            ),
            LogicConstraint(
                type="positional_anchor", params={"entity": "Carol", "pos": 1}
            ),
            LogicConstraint(
                type="relative_ordering", params={"x": "Dave", "y": "Alice"}
            ),
            LogicConstraint(
                type="group_separation", params={"group": ["Bob", "Carol"]}
            ),
        ]
        structure = LogicStructure(entities=entities, positions=4, constraints=constraints)
        prompt = generator.render_prompt(structure)
        sentence_count = _count_constraint_sentences(prompt)
        assert sentence_count == 4, (
            f"Expected 4 constraint sentences, got {sentence_count}.\nPrompt:\n{prompt}"
        )


# ---------------------------------------------------------------------------
# Tests: get_difficulty_inputs
# ---------------------------------------------------------------------------

class TestGetDifficultyInputs:
    def test_returns_dict_with_required_keys(self, generator: LogicGenerator):
        structure = generator.generate_structure(seed=0)
        inputs = generator.get_difficulty_inputs(structure)
        assert isinstance(inputs, dict)
        required_keys = {
            "entity_count",
            "constraint_count",
            "valid_solution_count",
            "max_possible_arrangements",
        }
        assert required_keys.issubset(inputs.keys()), (
            f"Missing keys: {required_keys - inputs.keys()}"
        )

    def test_entity_count_matches_structure(self, generator: LogicGenerator):
        structure = generator.generate_structure(seed=0)
        inputs = generator.get_difficulty_inputs(structure)
        assert inputs["entity_count"] == len(structure.entities)

    def test_constraint_count_matches_structure(self, generator: LogicGenerator):
        structure = generator.generate_structure(seed=0)
        inputs = generator.get_difficulty_inputs(structure)
        assert inputs["constraint_count"] == len(structure.constraints)

    def test_max_possible_arrangements_is_factorial_of_entity_count(
        self, generator: LogicGenerator
    ):
        from math import factorial
        for seed in range(10):
            structure = generator.generate_structure(seed=seed)
            inputs = generator.get_difficulty_inputs(structure)
            expected = factorial(len(structure.entities))
            assert inputs["max_possible_arrangements"] == expected, (
                f"seed={seed}: expected {expected}, got {inputs['max_possible_arrangements']}"
            )
