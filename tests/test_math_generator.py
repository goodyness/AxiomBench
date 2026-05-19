"""Unit tests for MathGenerator (hard edition).

Covers the six new task types:
- chinese_remainder_theorem
- polynomial_composition
- diophantine_filter
- modular_chain
- polynomial_gcd_roots
- number_theory_filter
"""

from __future__ import annotations

import pytest

from axiombench.generators.math_generator import (
    MathGenerator,
    MathStructure,
    TASK_TYPES,
)

VALID_TASK_TYPES = set(TASK_TYPES)


@pytest.fixture
def generator() -> MathGenerator:
    return MathGenerator()


def _make(generator: MathGenerator, task_type: str) -> MathStructure:
    return generator.generate_structure(task_type=task_type)


class TestGenerateStructureGeneral:
    def test_returns_math_structure(self, generator):
        s = generator.generate_structure()
        assert isinstance(s, MathStructure)

    def test_task_type_is_valid(self, generator):
        for _ in range(20):
            s = generator.generate_structure()
            assert s.task_type in VALID_TASK_TYPES

    def test_all_task_types_can_be_generated(self, generator):
        for tt in TASK_TYPES:
            s = _make(generator, tt)
            assert s.task_type == tt

    def test_params_is_dict(self, generator):
        for tt in TASK_TYPES:
            s = _make(generator, tt)
            assert isinstance(s.params, dict)


class TestCRT:
    def test_has_congruences_key(self, generator):
        s = _make(generator, "chinese_remainder_theorem")
        assert "congruences" in s.params
        assert len(s.params["congruences"]) == 3

    def test_has_search_range(self, generator):
        s = _make(generator, "chinese_remainder_theorem")
        assert "search_range" in s.params
        lo, hi = s.params["search_range"]
        assert hi > lo


class TestPolynomialComposition:
    def test_has_expression(self, generator):
        s = _make(generator, "polynomial_composition")
        assert s.expression is not None

    def test_has_required_params(self, generator):
        s = _make(generator, "polynomial_composition")
        for key in ("f_roots", "g_coeffs", "composed_str"):
            assert key in s.params


class TestDiophantine:
    def test_has_required_params(self, generator):
        s = _make(generator, "diophantine_filter")
        for key in ("a", "b", "c", "range"):
            assert key in s.params

    def test_range_is_positive(self, generator):
        for _ in range(10):
            s = _make(generator, "diophantine_filter")
            assert s.params["range"] > 0


class TestModularChain:
    def test_has_required_params(self, generator):
        s = _make(generator, "modular_chain")
        for key in ("a", "b", "modulus", "p", "q"):
            assert key in s.params

    def test_modulus_is_prime(self, generator):
        import sympy
        for _ in range(10):
            s = _make(generator, "modular_chain")
            assert sympy.isprime(s.params["modulus"])


class TestPolynomialGCDRoots:
    def test_has_required_params(self, generator):
        s = _make(generator, "polynomial_gcd_roots")
        for key in ("p1_str", "p2_str", "common_roots"):
            assert key in s.params

    def test_common_roots_is_list(self, generator):
        s = _make(generator, "polynomial_gcd_roots")
        assert isinstance(s.params["common_roots"], list)


class TestNumberTheoryFilter:
    def test_has_required_params(self, generator):
        s = _make(generator, "number_theory_filter")
        for key in ("low", "high", "exclude_primes", "modulus", "residue"):
            assert key in s.params

    def test_range_is_valid(self, generator):
        for _ in range(10):
            s = _make(generator, "number_theory_filter")
            assert s.params["high"] > s.params["low"]


class TestRenderPrompt:
    def test_returns_non_empty_string(self, generator):
        for tt in TASK_TYPES:
            s = _make(generator, tt)
            prompt = generator.render_prompt(s)
            assert isinstance(prompt, str) and len(prompt) > 0

    def test_prompt_within_schema_limit(self, generator):
        for tt in TASK_TYPES:
            s = _make(generator, tt)
            prompt = generator.render_prompt(s)
            assert len(prompt) <= 12000, f"{tt}: prompt too long ({len(prompt)})"

    def test_prompt_contains_task_key(self, generator):
        checks = {
            "chinese_remainder_theorem": "congruences",
            "polynomial_composition": "f(g(x))",
            "diophantine_filter": "Diophantine",
            "modular_chain": "multi-step",
            "polynomial_gcd_roots": "gcd",
            "number_theory_filter": "simultaneously",
        }
        for tt, keyword in checks.items():
            s = _make(generator, tt)
            prompt = generator.render_prompt(s)
            assert keyword.lower() in prompt.lower(), f"{tt}: '{keyword}' not in prompt"

    def test_prompt_contains_deep_quality_sections(self, generator):
        for tt in TASK_TYPES:
            s = _make(generator, tt)
            prompt = generator.render_prompt(s)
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
                assert required in prompt, f"{tt}: missing {required!r}"


class TestGetDifficultyInputs:
    def test_returns_dict_with_task_type(self, generator):
        for tt in TASK_TYPES:
            s = _make(generator, tt)
            inputs = generator.get_difficulty_inputs(s)
            assert isinstance(inputs, dict)
            assert inputs["task_type"] == tt
