"""Unit tests for CodingGenerator.generate_structure, render_prompt, and
get_difficulty_inputs.

Covers (per task 9.1 spec):
- generate_structure returns a CodingStructure with a valid pattern
- rendered_code is a non-empty string
- render_prompt returns the same string as rendered_code
- For recursive: code contains 'factorial' and the param n
- For iterative_accumulator: code contains 'range' and the params
- For list_comprehension: code contains list comprehension syntax
- For string_manipulation: code contains the text param
- get_difficulty_inputs returns dict with 'pattern' and 'params'
- Calling generate_structure multiple times produces valid structures
"""

from __future__ import annotations

import pytest

from axiombench.generators.coding_generator import (
    CODE_PATTERNS,
    DEEP_CODE_PATTERNS,
    CodingGenerator,
    CodingStructure,
    _WORD_POOL,
)

VALID_PATTERNS = set(CODE_PATTERNS)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def generator() -> CodingGenerator:
    return CodingGenerator()


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_structure(generator: CodingGenerator, pattern: str) -> CodingStructure:
    """Generate a structure for a specific pattern."""
    return generator.generate_structure(pattern=pattern)


# ---------------------------------------------------------------------------
# Tests: generate_structure — general
# ---------------------------------------------------------------------------


class TestGenerateStructureGeneral:
    def test_returns_coding_structure(self, generator: CodingGenerator):
        structure = generator.generate_structure()
        assert isinstance(structure, CodingStructure)

    def test_pattern_is_valid(self, generator: CodingGenerator):
        for _ in range(20):
            structure = generator.generate_structure()
            assert structure.pattern in VALID_PATTERNS, (
                f"unexpected pattern={structure.pattern!r}"
            )

    def test_params_is_dict(self, generator: CodingGenerator):
        for pattern in CODE_PATTERNS:
            structure = _make_structure(generator, pattern)
            assert isinstance(structure.params, dict)

    def test_rendered_code_is_non_empty_string(self, generator: CodingGenerator):
        for pattern in CODE_PATTERNS:
            structure = _make_structure(generator, pattern)
            assert isinstance(structure.rendered_code, str)
            assert len(structure.rendered_code) > 0, (
                f"rendered_code is empty for pattern={pattern!r}"
            )

    def test_template_id_is_non_empty_string(self, generator: CodingGenerator):
        for pattern in CODE_PATTERNS:
            structure = _make_structure(generator, pattern)
            assert isinstance(structure.template_id, str)
            assert len(structure.template_id) > 0

    def test_multiple_calls_produce_valid_structures(self, generator: CodingGenerator):
        """Calling generate_structure many times always yields valid structures."""
        for _ in range(30):
            structure = generator.generate_structure()
            assert isinstance(structure, CodingStructure)
            assert structure.pattern in VALID_PATTERNS
            assert isinstance(structure.params, dict)
            assert isinstance(structure.rendered_code, str)
            assert len(structure.rendered_code) > 0

    def test_default_generation_uses_deep_patterns(self, generator: CodingGenerator):
        for _ in range(30):
            structure = generator.generate_structure()
            assert structure.pattern in DEEP_CODE_PATTERNS

    def test_all_patterns_can_be_generated(self, generator: CodingGenerator):
        """Each pattern can be explicitly requested."""
        for pattern in CODE_PATTERNS:
            structure = _make_structure(generator, pattern)
            assert structure.pattern == pattern


# ---------------------------------------------------------------------------
# Tests: generate_structure — recursive
# ---------------------------------------------------------------------------


class TestRecursivePattern:
    def test_params_has_n(self, generator: CodingGenerator):
        for _ in range(10):
            structure = _make_structure(generator, "recursive")
            assert "n" in structure.params, "'n' missing from params"

    def test_n_in_valid_range(self, generator: CodingGenerator):
        for _ in range(20):
            structure = _make_structure(generator, "recursive")
            n = structure.params["n"]
            assert 3 <= n <= 10, f"n={n} out of [3, 10]"

    def test_rendered_code_contains_factorial(self, generator: CodingGenerator):
        for _ in range(10):
            structure = _make_structure(generator, "recursive")
            assert "factorial" in structure.rendered_code, (
                f"'factorial' not in rendered_code: {structure.rendered_code!r}"
            )

    def test_rendered_code_contains_n_value(self, generator: CodingGenerator):
        for _ in range(10):
            structure = _make_structure(generator, "recursive")
            n = structure.params["n"]
            assert str(n) in structure.rendered_code, (
                f"n={n} not found in rendered_code: {structure.rendered_code!r}"
            )

    def test_rendered_code_contains_print_factorial(self, generator: CodingGenerator):
        structure = _make_structure(generator, "recursive")
        # New prompt style: code is shown inside a ```python block
        assert "factorial" in structure.rendered_code
        assert "print" in structure.rendered_code


# ---------------------------------------------------------------------------
# Tests: generate_structure — iterative_accumulator
# ---------------------------------------------------------------------------


class TestIterativeAccumulatorPattern:
    def test_params_has_start_and_end(self, generator: CodingGenerator):
        for _ in range(10):
            structure = _make_structure(generator, "iterative_accumulator")
            assert "start" in structure.params, "'start' missing from params"
            assert "end" in structure.params, "'end' missing from params"

    def test_start_in_valid_range(self, generator: CodingGenerator):
        for _ in range(20):
            structure = _make_structure(generator, "iterative_accumulator")
            start = structure.params["start"]
            assert 1 <= start <= 20, f"start={start} out of [1, 20]"

    def test_end_at_least_start_plus_5(self, generator: CodingGenerator):
        for _ in range(20):
            structure = _make_structure(generator, "iterative_accumulator")
            start = structure.params["start"]
            end = structure.params["end"]
            assert end >= start + 5, (
                f"end={end} should be at least start+5={start + 5}"
            )

    def test_end_at_most_start_plus_50(self, generator: CodingGenerator):
        for _ in range(20):
            structure = _make_structure(generator, "iterative_accumulator")
            start = structure.params["start"]
            end = structure.params["end"]
            assert end <= start + 50, (
                f"end={end} should be at most start+50={start + 50}"
            )

    def test_rendered_code_contains_range(self, generator: CodingGenerator):
        for _ in range(10):
            structure = _make_structure(generator, "iterative_accumulator")
            assert "range" in structure.rendered_code, (
                f"'range' not in rendered_code: {structure.rendered_code!r}"
            )

    def test_rendered_code_contains_start_and_end_values(
        self, generator: CodingGenerator
    ):
        for _ in range(10):
            structure = _make_structure(generator, "iterative_accumulator")
            start = structure.params["start"]
            end = structure.params["end"]
            assert str(start) in structure.rendered_code, (
                f"start={start} not in rendered_code"
            )
            assert str(end) in structure.rendered_code, (
                f"end={end} not in rendered_code"
            )

    def test_rendered_code_contains_total_accumulator(
        self, generator: CodingGenerator
    ):
        structure = _make_structure(generator, "iterative_accumulator")
        assert "total" in structure.rendered_code


# ---------------------------------------------------------------------------
# Tests: generate_structure — list_comprehension
# ---------------------------------------------------------------------------


class TestListComprehensionPattern:
    def test_params_has_n(self, generator: CodingGenerator):
        for _ in range(10):
            structure = _make_structure(generator, "list_comprehension")
            assert "n" in structure.params, "'n' missing from params"

    def test_n_in_valid_range(self, generator: CodingGenerator):
        for _ in range(20):
            structure = _make_structure(generator, "list_comprehension")
            n = structure.params["n"]
            assert 5 <= n <= 20, f"n={n} out of [5, 20]"

    def test_rendered_code_contains_list_comprehension_syntax(
        self, generator: CodingGenerator
    ):
        for _ in range(10):
            structure = _make_structure(generator, "list_comprehension")
            # List comprehension syntax: [... for ... in ...]
            assert "[" in structure.rendered_code
            assert "for" in structure.rendered_code
            assert "in" in structure.rendered_code

    def test_rendered_code_contains_n_value(self, generator: CodingGenerator):
        for _ in range(10):
            structure = _make_structure(generator, "list_comprehension")
            n = structure.params["n"]
            assert str(n) in structure.rendered_code, (
                f"n={n} not found in rendered_code: {structure.rendered_code!r}"
            )

    def test_rendered_code_contains_even_filter(self, generator: CodingGenerator):
        structure = _make_structure(generator, "list_comprehension")
        assert "% 2 == 0" in structure.rendered_code

    def test_rendered_code_contains_squares(self, generator: CodingGenerator):
        structure = _make_structure(generator, "list_comprehension")
        assert "**2" in structure.rendered_code


# ---------------------------------------------------------------------------
# Tests: generate_structure — string_manipulation
# ---------------------------------------------------------------------------


class TestStringManipulationPattern:
    def test_params_has_text(self, generator: CodingGenerator):
        for _ in range(10):
            structure = _make_structure(generator, "string_manipulation")
            assert "text" in structure.params, "'text' missing from params"

    def test_text_is_from_word_pool(self, generator: CodingGenerator):
        for _ in range(20):
            structure = _make_structure(generator, "string_manipulation")
            text = structure.params["text"]
            assert text in _WORD_POOL, (
                f"text={text!r} not in _WORD_POOL"
            )

    def test_rendered_code_contains_text_value(self, generator: CodingGenerator):
        for _ in range(10):
            structure = _make_structure(generator, "string_manipulation")
            text = structure.params["text"]
            assert text in structure.rendered_code, (
                f"text={text!r} not in rendered_code: {structure.rendered_code!r}"
            )

    def test_rendered_code_contains_reverse_and_upper(
        self, generator: CodingGenerator
    ):
        structure = _make_structure(generator, "string_manipulation")
        assert "[::-1]" in structure.rendered_code
        assert ".upper()" in structure.rendered_code


# ---------------------------------------------------------------------------
# Tests: render_prompt
# ---------------------------------------------------------------------------


class TestRenderPrompt:
    def test_returns_non_empty_string(self, generator: CodingGenerator):
        for pattern in CODE_PATTERNS:
            structure = _make_structure(generator, pattern)
            prompt = generator.render_prompt(structure)
            assert isinstance(prompt, str)
            assert len(prompt) > 0, f"Empty prompt for pattern={pattern!r}"

    def test_render_prompt_matches_rendered_code(self, generator: CodingGenerator):
        """render_prompt must return the same string as rendered_code."""
        for pattern in CODE_PATTERNS:
            structure = _make_structure(generator, pattern)
            # rendered_code is set during generate_structure
            rendered_code_before = structure.rendered_code
            # Calling render_prompt again should return the same string
            prompt = generator.render_prompt(structure)
            assert prompt == rendered_code_before, (
                f"pattern={pattern!r}: render_prompt result differs from rendered_code"
            )

    def test_render_prompt_updates_rendered_code(self, generator: CodingGenerator):
        """render_prompt should also update structure.rendered_code."""
        for pattern in CODE_PATTERNS:
            structure = _make_structure(generator, pattern)
            prompt = generator.render_prompt(structure)
            assert structure.rendered_code == prompt

    def test_all_patterns_render_without_error(self, generator: CodingGenerator):
        for _ in range(10):
            for pattern in CODE_PATTERNS:
                structure = _make_structure(generator, pattern)
                prompt = generator.render_prompt(structure)
                assert isinstance(prompt, str) and len(prompt) > 0

    def test_prompt_length_within_schema_limit(self, generator: CodingGenerator):
        """Prompt must stay within the Task schema constraint."""
        for pattern in CODE_PATTERNS:
            structure = _make_structure(generator, pattern)
            prompt = generator.render_prompt(structure)
            assert len(prompt) <= 12000, (
                f"pattern={pattern!r}: prompt length {len(prompt)} exceeds 12000"
            )

    def test_deep_patterns_have_resource_backed_quality_sections(self, generator: CodingGenerator):
        for pattern in DEEP_CODE_PATTERNS:
            structure = _make_structure(generator, pattern)
            prompt = generator.render_prompt(structure)
            assert structure.assets
            assert structure.reference_code
            for required in (
                "Background Scenario:",
                "Input Resources:",
                "Algorithmic Requirements:",
                "Deliverable:",
                "Why this prompt is hard:",
                "Why this is a good prompt:",
                "/app/output/",
            ):
                assert required in prompt, f"{pattern}: missing {required!r}"


# ---------------------------------------------------------------------------
# Tests: get_difficulty_inputs
# ---------------------------------------------------------------------------


class TestGetDifficultyInputs:
    def test_returns_dict(self, generator: CodingGenerator):
        for pattern in CODE_PATTERNS:
            structure = _make_structure(generator, pattern)
            inputs = generator.get_difficulty_inputs(structure)
            assert isinstance(inputs, dict)

    def test_has_pattern_key(self, generator: CodingGenerator):
        for pattern in CODE_PATTERNS:
            structure = _make_structure(generator, pattern)
            inputs = generator.get_difficulty_inputs(structure)
            assert "pattern" in inputs, (
                f"pattern={pattern!r}: 'pattern' missing from difficulty inputs"
            )

    def test_has_params_key(self, generator: CodingGenerator):
        for pattern in CODE_PATTERNS:
            structure = _make_structure(generator, pattern)
            inputs = generator.get_difficulty_inputs(structure)
            assert "params" in inputs, (
                f"pattern={pattern!r}: 'params' missing from difficulty inputs"
            )

    def test_pattern_value_matches_structure(self, generator: CodingGenerator):
        for pattern in CODE_PATTERNS:
            structure = _make_structure(generator, pattern)
            inputs = generator.get_difficulty_inputs(structure)
            assert inputs["pattern"] == pattern

    def test_params_value_matches_structure(self, generator: CodingGenerator):
        for pattern in CODE_PATTERNS:
            structure = _make_structure(generator, pattern)
            inputs = generator.get_difficulty_inputs(structure)
            assert inputs["params"] == structure.params
