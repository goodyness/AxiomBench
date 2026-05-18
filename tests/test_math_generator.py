"""Unit tests for MathGenerator.generate_structure, render_prompt, and
get_difficulty_inputs.

Covers (per task 7.1 spec):
- generate_structure returns a MathStructure with a valid task_type
- params dict contains the expected keys for each task type
- render_prompt returns a non-empty string
- All prompt parameters are derived from params
- get_difficulty_inputs returns a dict with task_type and params keys
- For primality_filter: params["high"] > params["low"]
- For polynomial_roots: params["coefficients"] is a non-empty list
- For modular_arithmetic: params["modulus"] is a prime number
- Calling generate_structure multiple times produces valid structures
"""

from __future__ import annotations

import pytest
import sympy

from axiombench.generators.math_generator import (
    MathGenerator,
    MathStructure,
    TASK_TYPES,
    _SMALL_PRIMES,
)

VALID_TASK_TYPES = set(TASK_TYPES)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def generator() -> MathGenerator:
    return MathGenerator()


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_structure(generator: MathGenerator, task_type: str) -> MathStructure:
    """Generate a structure for a specific task type."""
    return generator.generate_structure(task_type=task_type)


# ---------------------------------------------------------------------------
# Tests: generate_structure — general
# ---------------------------------------------------------------------------

class TestGenerateStructureGeneral:
    def test_returns_math_structure(self, generator: MathGenerator):
        structure = generator.generate_structure()
        assert isinstance(structure, MathStructure)

    def test_task_type_is_valid(self, generator: MathGenerator):
        for _ in range(20):
            structure = generator.generate_structure()
            assert structure.task_type in VALID_TASK_TYPES, (
                f"unexpected task_type={structure.task_type!r}"
            )

    def test_params_is_dict(self, generator: MathGenerator):
        for task_type in TASK_TYPES:
            structure = _make_structure(generator, task_type)
            assert isinstance(structure.params, dict)

    def test_multiple_calls_produce_valid_structures(self, generator: MathGenerator):
        """Calling generate_structure many times always yields valid structures."""
        for _ in range(30):
            structure = generator.generate_structure()
            assert isinstance(structure, MathStructure)
            assert structure.task_type in VALID_TASK_TYPES
            assert isinstance(structure.params, dict)

    def test_all_task_types_can_be_generated(self, generator: MathGenerator):
        """Each task type can be explicitly requested."""
        for task_type in TASK_TYPES:
            structure = _make_structure(generator, task_type)
            assert structure.task_type == task_type


# ---------------------------------------------------------------------------
# Tests: generate_structure — primality_filter
# ---------------------------------------------------------------------------

class TestPrimalityFilter:
    def test_params_has_expected_keys(self, generator: MathGenerator):
        for _ in range(10):
            structure = _make_structure(generator, "primality_filter")
            assert "low" in structure.params, "'low' missing from params"
            assert "high" in structure.params, "'high' missing from params"

    def test_high_greater_than_low(self, generator: MathGenerator):
        for _ in range(20):
            structure = _make_structure(generator, "primality_filter")
            assert structure.params["high"] > structure.params["low"], (
                f"high={structure.params['high']} not > low={structure.params['low']}"
            )

    def test_low_in_valid_range(self, generator: MathGenerator):
        for _ in range(20):
            structure = _make_structure(generator, "primality_filter")
            low = structure.params["low"]
            assert 2 <= low <= 50, f"low={low} out of [2, 50]"

    def test_high_at_least_low_plus_10(self, generator: MathGenerator):
        for _ in range(20):
            structure = _make_structure(generator, "primality_filter")
            low = structure.params["low"]
            high = structure.params["high"]
            assert high >= low + 10, (
                f"high={high} should be at least low+10={low + 10}"
            )

    def test_expression_is_none(self, generator: MathGenerator):
        structure = _make_structure(generator, "primality_filter")
        assert structure.expression is None


# ---------------------------------------------------------------------------
# Tests: generate_structure — polynomial_roots
# ---------------------------------------------------------------------------

class TestPolynomialRoots:
    def test_params_has_expected_keys(self, generator: MathGenerator):
        for _ in range(10):
            structure = _make_structure(generator, "polynomial_roots")
            assert "coefficients" in structure.params, "'coefficients' missing from params"
            assert "variable" in structure.params, "'variable' missing from params"

    def test_coefficients_is_non_empty_list(self, generator: MathGenerator):
        for _ in range(20):
            structure = _make_structure(generator, "polynomial_roots")
            coeffs = structure.params["coefficients"]
            assert isinstance(coeffs, list), "coefficients should be a list"
            assert len(coeffs) > 0, "coefficients list should be non-empty"

    def test_variable_is_x(self, generator: MathGenerator):
        structure = _make_structure(generator, "polynomial_roots")
        assert structure.params["variable"] == "x"

    def test_leading_coefficient_is_nonzero(self, generator: MathGenerator):
        for _ in range(20):
            structure = _make_structure(generator, "polynomial_roots")
            coeffs = structure.params["coefficients"]
            assert coeffs[0] != 0, "leading coefficient must be non-zero"

    def test_degree_in_valid_range(self, generator: MathGenerator):
        """Degree ∈ [2, 4] means coefficients list has length 3–5."""
        for _ in range(20):
            structure = _make_structure(generator, "polynomial_roots")
            coeffs = structure.params["coefficients"]
            # degree = len(coeffs) - 1
            degree = len(coeffs) - 1
            assert 2 <= degree <= 4, (
                f"degree={degree} out of [2, 4]"
            )

    def test_expression_is_sympy_expr(self, generator: MathGenerator):
        structure = _make_structure(generator, "polynomial_roots")
        assert structure.expression is not None
        # Should be a SymPy expression
        assert isinstance(structure.expression, sympy.Basic)

    def test_coefficients_are_integers(self, generator: MathGenerator):
        for _ in range(10):
            structure = _make_structure(generator, "polynomial_roots")
            for c in structure.params["coefficients"]:
                assert isinstance(c, int), f"coefficient {c!r} is not an int"

    def test_coefficients_in_valid_range(self, generator: MathGenerator):
        """All coefficients ∈ [-10, 10], leading coeff ≠ 0."""
        for _ in range(20):
            structure = _make_structure(generator, "polynomial_roots")
            for c in structure.params["coefficients"]:
                assert -10 <= c <= 10, f"coefficient {c} out of [-10, 10]"


# ---------------------------------------------------------------------------
# Tests: generate_structure — modular_arithmetic
# ---------------------------------------------------------------------------

class TestModularArithmetic:
    def test_params_has_expected_keys(self, generator: MathGenerator):
        for _ in range(10):
            structure = _make_structure(generator, "modular_arithmetic")
            assert "a" in structure.params, "'a' missing from params"
            assert "b" in structure.params, "'b' missing from params"
            assert "modulus" in structure.params, "'modulus' missing from params"

    def test_modulus_is_prime(self, generator: MathGenerator):
        for _ in range(20):
            structure = _make_structure(generator, "modular_arithmetic")
            m = structure.params["modulus"]
            assert sympy.isprime(m), f"modulus={m} is not prime"

    def test_modulus_is_from_small_primes(self, generator: MathGenerator):
        for _ in range(20):
            structure = _make_structure(generator, "modular_arithmetic")
            m = structure.params["modulus"]
            assert m in _SMALL_PRIMES, f"modulus={m} not in _SMALL_PRIMES"

    def test_a_in_valid_range(self, generator: MathGenerator):
        for _ in range(20):
            structure = _make_structure(generator, "modular_arithmetic")
            a = structure.params["a"]
            assert 2 <= a <= 100, f"a={a} out of [2, 100]"

    def test_b_in_valid_range(self, generator: MathGenerator):
        for _ in range(20):
            structure = _make_structure(generator, "modular_arithmetic")
            b = structure.params["b"]
            assert 1 <= b <= 100, f"b={b} out of [1, 100]"

    def test_expression_is_none(self, generator: MathGenerator):
        structure = _make_structure(generator, "modular_arithmetic")
        assert structure.expression is None


# ---------------------------------------------------------------------------
# Tests: generate_structure — expression_simplification
# ---------------------------------------------------------------------------

class TestExpressionSimplification:
    def test_params_has_expression_str(self, generator: MathGenerator):
        for _ in range(10):
            structure = _make_structure(generator, "expression_simplification")
            assert "expression_str" in structure.params, (
                "'expression_str' missing from params"
            )

    def test_expression_str_is_non_empty(self, generator: MathGenerator):
        for _ in range(10):
            structure = _make_structure(generator, "expression_simplification")
            assert len(structure.params["expression_str"]) > 0

    def test_expression_is_sympy_expr(self, generator: MathGenerator):
        for _ in range(10):
            structure = _make_structure(generator, "expression_simplification")
            assert structure.expression is not None
            assert isinstance(structure.expression, sympy.Basic)

    def test_expression_str_matches_expression(self, generator: MathGenerator):
        """expression_str in params should equal str(expression)."""
        for _ in range(10):
            structure = _make_structure(generator, "expression_simplification")
            assert structure.params["expression_str"] == str(structure.expression)


# ---------------------------------------------------------------------------
# Tests: render_prompt
# ---------------------------------------------------------------------------

class TestRenderPrompt:
    def test_returns_non_empty_string(self, generator: MathGenerator):
        for task_type in TASK_TYPES:
            structure = _make_structure(generator, task_type)
            prompt = generator.render_prompt(structure)
            assert isinstance(prompt, str)
            assert len(prompt) > 0, f"Empty prompt for task_type={task_type!r}"

    def test_prompt_length_within_schema_limit(self, generator: MathGenerator):
        """Prompt must be ≤ 4000 characters (Task schema constraint)."""
        for task_type in TASK_TYPES:
            structure = _make_structure(generator, task_type)
            prompt = generator.render_prompt(structure)
            assert len(prompt) <= 4000, (
                f"task_type={task_type!r}: prompt length {len(prompt)} exceeds 4000"
            )

    def test_all_task_types_render_without_error(self, generator: MathGenerator):
        for _ in range(10):
            for task_type in TASK_TYPES:
                structure = _make_structure(generator, task_type)
                prompt = generator.render_prompt(structure)
                assert isinstance(prompt, str) and len(prompt) > 0

    # --- primality_filter prompt ---

    def test_primality_filter_prompt_contains_low_and_high(
        self, generator: MathGenerator
    ):
        for _ in range(10):
            structure = _make_structure(generator, "primality_filter")
            prompt = generator.render_prompt(structure)
            assert str(structure.params["low"]) in prompt, (
                f"'low' value not in prompt: {prompt!r}"
            )
            assert str(structure.params["high"]) in prompt, (
                f"'high' value not in prompt: {prompt!r}"
            )

    def test_primality_filter_prompt_mentions_prime(self, generator: MathGenerator):
        structure = _make_structure(generator, "primality_filter")
        prompt = generator.render_prompt(structure)
        assert "prime" in prompt.lower()

    def test_primality_filter_prompt_derived_from_params(
        self, generator: MathGenerator
    ):
        """Verify prompt uses params values, not invented ones."""
        structure = _make_structure(generator, "primality_filter")
        prompt = generator.render_prompt(structure)
        expected = (
            f"List all prime numbers in the range "
            f"[{structure.params['low']}, {structure.params['high']}]."
        )
        assert prompt == expected

    # --- polynomial_roots prompt ---

    def test_polynomial_roots_prompt_contains_poly_str(
        self, generator: MathGenerator
    ):
        for _ in range(10):
            structure = _make_structure(generator, "polynomial_roots")
            prompt = generator.render_prompt(structure)
            poly_str = str(structure.expression)
            assert poly_str in prompt, (
                f"poly_str not in prompt: {prompt!r}"
            )

    def test_polynomial_roots_prompt_mentions_roots(self, generator: MathGenerator):
        structure = _make_structure(generator, "polynomial_roots")
        prompt = generator.render_prompt(structure)
        assert "roots" in prompt.lower() or "root" in prompt.lower()

    # --- modular_arithmetic prompt ---

    def test_modular_arithmetic_prompt_contains_a_b_m(
        self, generator: MathGenerator
    ):
        for _ in range(10):
            structure = _make_structure(generator, "modular_arithmetic")
            prompt = generator.render_prompt(structure)
            assert str(structure.params["a"]) in prompt
            assert str(structure.params["b"]) in prompt
            assert str(structure.params["modulus"]) in prompt

    def test_modular_arithmetic_prompt_derived_from_params(
        self, generator: MathGenerator
    ):
        """Verify prompt uses params values, not invented ones."""
        structure = _make_structure(generator, "modular_arithmetic")
        prompt = generator.render_prompt(structure)
        a = structure.params["a"]
        b = structure.params["b"]
        m = structure.params["modulus"]
        expected = (
            f"Find all x in [0, {m}-1] such that {a}*x \u2261 {b} (mod {m})."
        )
        assert prompt == expected

    # --- expression_simplification prompt ---

    def test_expression_simplification_prompt_contains_expression_str(
        self, generator: MathGenerator
    ):
        for _ in range(10):
            structure = _make_structure(generator, "expression_simplification")
            prompt = generator.render_prompt(structure)
            assert structure.params["expression_str"] in prompt, (
                f"expression_str not in prompt: {prompt!r}"
            )

    def test_expression_simplification_prompt_mentions_simplify(
        self, generator: MathGenerator
    ):
        structure = _make_structure(generator, "expression_simplification")
        prompt = generator.render_prompt(structure)
        assert "simplif" in prompt.lower()

    def test_expression_simplification_prompt_derived_from_params(
        self, generator: MathGenerator
    ):
        """Verify prompt uses params values, not invented ones."""
        structure = _make_structure(generator, "expression_simplification")
        prompt = generator.render_prompt(structure)
        expected = f"Simplify the expression: {structure.params['expression_str']}."
        assert prompt == expected


# ---------------------------------------------------------------------------
# Tests: get_difficulty_inputs
# ---------------------------------------------------------------------------

class TestGetDifficultyInputs:
    def test_returns_dict(self, generator: MathGenerator):
        for task_type in TASK_TYPES:
            structure = _make_structure(generator, task_type)
            inputs = generator.get_difficulty_inputs(structure)
            assert isinstance(inputs, dict)

    def test_has_task_type_key(self, generator: MathGenerator):
        for task_type in TASK_TYPES:
            structure = _make_structure(generator, task_type)
            inputs = generator.get_difficulty_inputs(structure)
            assert "task_type" in inputs, (
                f"task_type={task_type!r}: 'task_type' missing from difficulty inputs"
            )

    def test_has_params_key(self, generator: MathGenerator):
        for task_type in TASK_TYPES:
            structure = _make_structure(generator, task_type)
            inputs = generator.get_difficulty_inputs(structure)
            assert "params" in inputs, (
                f"task_type={task_type!r}: 'params' missing from difficulty inputs"
            )

    def test_task_type_value_matches_structure(self, generator: MathGenerator):
        for task_type in TASK_TYPES:
            structure = _make_structure(generator, task_type)
            inputs = generator.get_difficulty_inputs(structure)
            assert inputs["task_type"] == task_type

    def test_params_value_matches_structure(self, generator: MathGenerator):
        for task_type in TASK_TYPES:
            structure = _make_structure(generator, task_type)
            inputs = generator.get_difficulty_inputs(structure)
            assert inputs["params"] == structure.params
