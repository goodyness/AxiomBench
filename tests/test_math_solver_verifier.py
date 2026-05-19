"""Unit tests for MathSolver (hard edition).

Covers all six task types with known inputs and expected outputs.
"""

from __future__ import annotations

import pytest

from axiombench.generators.math_generator import MathGenerator, MathStructure, TASK_TYPES
from axiombench.solvers.math_solver import MathSolver

generator = MathGenerator()
solver = MathSolver()


def _make(task_type: str) -> MathStructure:
    return generator.generate_structure(task_type=task_type)


class TestCRTSolver:
    def test_returns_dict_with_solutions(self):
        s = _make("chinese_remainder_theorem")
        result = solver.solve(s)
        assert isinstance(result, dict)
        assert "solutions" in result
        assert "modulus" in result
        assert "general_form" in result

    def test_solutions_satisfy_all_congruences(self):
        s = _make("chinese_remainder_theorem")
        result = solver.solve(s)
        congs = s.params["congruences"]
        lo, hi = s.params["search_range"]
        for x in result["solutions"]:
            assert lo <= x <= hi
            for r, m in congs:
                assert x % m == r, f"x={x} fails x≡{r}(mod {m})"

    def test_known_crt(self):
        """x≡2(mod 3), x≡3(mod 5), x≡2(mod 7) → x≡23(mod 105)"""
        s = MathStructure(
            task_type="chinese_remainder_theorem",
            expression=None,
            params={"congruences": [(2, 3), (3, 5), (2, 7)], "search_range": (0, 210)},
        )
        result = solver.solve(s)
        assert 23 in result["solutions"]
        assert 128 in result["solutions"]


class TestPolynomialCompositionSolver:
    def test_returns_dict_with_roots(self):
        s = _make("polynomial_composition")
        result = solver.solve(s)
        assert isinstance(result, dict)
        assert "all_roots" in result
        assert "count" in result

    def test_roots_satisfy_equation(self):
        import sympy
        from sympy import symbols, sympify
        x = symbols("x")
        s = _make("polynomial_composition")
        result = solver.solve(s)
        for root_str in result["all_roots"]:
            root = sympify(root_str)
            val = sympy.simplify(s.expression.subs(x, root))
            assert abs(complex(val)) < 1e-6 or val == 0


class TestDiophantineSolver:
    def test_returns_dict_with_solutions(self):
        s = _make("diophantine_filter")
        result = solver.solve(s)
        assert isinstance(result, dict)
        assert "solutions" in result
        assert "count" in result

    def test_solutions_satisfy_equation(self):
        s = _make("diophantine_filter")
        result = solver.solve(s)
        a, b, c, R = s.params["a"], s.params["b"], s.params["c"], s.params["range"]
        for xi, yi in result["solutions"]:
            assert a * xi + b * yi == c
            assert -R <= xi <= R
            assert -R <= yi <= R

    def test_known_diophantine(self):
        """3x + 5y = 1, range 10 → many solutions"""
        s = MathStructure(
            task_type="diophantine_filter",
            expression=None,
            params={"a": 3, "b": 5, "c": 1, "range": 10},
        )
        result = solver.solve(s)
        assert result["count"] > 0
        for xi, yi in result["solutions"]:
            assert 3 * xi + 5 * yi == 1


class TestModularChainSolver:
    def test_returns_dict_with_steps(self):
        s = _make("modular_chain")
        result = solver.solve(s)
        assert "step1_solutions" in result
        assert "step2_3_results" in result

    def test_step1_solutions_satisfy_congruence(self):
        s = _make("modular_chain")
        result = solver.solve(s)
        a, b, m = s.params["a"], s.params["b"], s.params["modulus"]
        for sol in result["step1_solutions"]:
            assert (a * sol - b) % m == 0

    def test_f_values_computed_correctly(self):
        s = _make("modular_chain")
        result = solver.solve(s)
        p_c, q_c = s.params["p"], s.params["q"]
        for entry in result["step2_3_results"]:
            s_val = entry["s"]
            expected_f = s_val * s_val + p_c * s_val + q_c
            assert entry["f_s"] == expected_f


class TestPolynomialGCDRootsSolver:
    def test_returns_dict_with_gcd_and_roots(self):
        s = _make("polynomial_gcd_roots")
        result = solver.solve(s)
        assert "gcd_polynomial" in result
        assert "roots" in result
        assert "count" in result

    def test_common_roots_are_in_result(self):
        import sympy
        s = _make("polynomial_gcd_roots")
        result = solver.solve(s)
        expected = s.params["common_roots"]
        result_roots = [int(sympy.sympify(r)) for r in result["roots"]
                        if sympy.sympify(r).is_integer]
        for r in expected:
            assert r in result_roots, f"Expected root {r} not found in {result_roots}"


class TestNumberTheoryFilterSolver:
    def test_returns_dict_with_solutions(self):
        s = _make("number_theory_filter")
        result = solver.solve(s)
        assert "solutions" in result
        assert "count" in result
        assert "eliminated_by_condition" in result

    def test_solutions_satisfy_all_conditions(self):
        import sympy
        s = _make("number_theory_filter")
        result = solver.solve(s)
        lo, hi = s.params["low"], s.params["high"]
        excl = s.params["exclude_primes"]
        m, r = s.params["modulus"], s.params["residue"]

        def digit_sum(n):
            return sum(int(d) for d in str(n))

        for n in result["solutions"]:
            assert lo <= n <= hi
            assert all(n % q != 0 for q in excl)
            assert n % m == r
            assert sympy.isprime(digit_sum(n))

    def test_count_matches_solutions_length(self):
        s = _make("number_theory_filter")
        result = solver.solve(s)
        assert result["count"] == len(result["solutions"])


class TestSolverAllTaskTypes:
    def test_solver_runs_for_all_task_types(self):
        for tt in TASK_TYPES:
            s = generator.generate_structure(task_type=tt)
            result = solver.solve(s)
            assert result is not None
