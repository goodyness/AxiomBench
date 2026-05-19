"""Math Solver for AxiomBench — Hard Edition.

Computes deterministic answers for all six hard math task types.
"""

from math import gcd
from typing import Any

import sympy
from sympy import Symbol, symbols, Poly, gcd as sym_gcd, isprime

from axiombench.generators.base import InternalStructure
from axiombench.generators.math_generator import MathStructure
from axiombench.solvers.base import BaseSolver

_x = symbols("x")


class MathSolver(BaseSolver):
    """Solver for hard math tasks."""

    def solve(self, structure: InternalStructure) -> Any:
        if not isinstance(structure, MathStructure):
            raise TypeError(f"Expected MathStructure, got {type(structure)!r}")

        task_type = structure.task_type
        p = structure.params

        if task_type == "chinese_remainder_theorem":
            return self._solve_crt(p)
        elif task_type == "polynomial_composition":
            return self._solve_poly_composition(structure)
        elif task_type == "diophantine_filter":
            return self._solve_diophantine(p)
        elif task_type == "modular_chain":
            return self._solve_modular_chain(p)
        elif task_type == "polynomial_gcd_roots":
            return self._solve_poly_gcd_roots(structure)
        elif task_type == "number_theory_filter":
            return self._solve_number_theory_filter(p)
        else:
            raise ValueError(f"Unknown task_type: {task_type!r}")

    def _solve_crt(self, p: dict) -> dict:
        """Solve system of congruences via CRT. Returns solutions in range."""
        congs = p["congruences"]
        lo, hi = p["search_range"]

        # Compute CRT solution
        x = sympy.Integer(0)
        M = sympy.Integer(1)
        for r, m in congs:
            M *= m

        # Use sympy's crt
        remainders = [c[0] for c in congs]
        moduli = [c[1] for c in congs]
        try:
            x0, lcm = sympy.nthroot_mod(0, 1, 1), 1  # placeholder
            # Manual CRT
            x0 = 0
            M_total = 1
            for m in moduli:
                M_total *= m
            for r, m in congs:
                Mi = M_total // m
                yi = int(sympy.mod_inverse(Mi, m))
                x0 += r * Mi * yi
            x0 = x0 % M_total
        except Exception:
            x0 = 0
            M_total = 1
            for m in moduli:
                M_total *= m

        solutions = []
        k = lo // M_total
        for offset in range(-1, (hi - lo) // M_total + 2):
            candidate = x0 + (k + offset) * M_total
            if lo <= candidate <= hi:
                solutions.append(int(candidate))

        return {
            "solutions": sorted(solutions),
            "modulus": int(M_total),
            "general_form": f"x ≡ {int(x0)} (mod {int(M_total)})",
        }

    def _solve_poly_composition(self, structure: MathStructure) -> dict:
        """Find all real roots of f(g(x)) = 0."""
        expr = structure.expression
        roots = sympy.solve(expr, _x)
        real_roots = [r for r in roots if r.is_real]
        rational_roots = [r for r in real_roots if r.is_rational]
        irrational_roots = [r for r in real_roots if not r.is_rational]
        return {
            "all_roots": [str(r) for r in real_roots],
            "rational_roots": [str(r) for r in rational_roots],
            "irrational_roots": [str(r) for r in irrational_roots],
            "count": len(real_roots),
        }

    def _solve_diophantine(self, p: dict) -> dict:
        """Find all integer (x, y) in [-R, R]² satisfying ax + by = c."""
        a, b, c, R = p["a"], p["b"], p["c"], p["range"]
        g = gcd(abs(a), abs(b))
        solutions = []
        if c % g != 0:
            return {"solutions": [], "count": 0, "general_form": "No solutions (gcd does not divide c)"}

        for xi in range(-R, R + 1):
            remainder = c - a * xi
            if remainder % b == 0:
                yi = remainder // b
                if -R <= yi <= R:
                    solutions.append((xi, yi))

        # General form
        a2, b2 = a // g, b // g
        # Particular solution
        if solutions:
            x0, y0 = solutions[0]
            general = f"x = {x0} + {b2}t, y = {y0} - {a2}t, for integer t"
        else:
            general = "No solutions in range"

        return {
            "solutions": solutions,
            "count": len(solutions),
            "general_form": general,
        }

    def _solve_modular_chain(self, p: dict) -> dict:
        """Solve a*s ≡ b (mod m), then compute f(s) = s² + ps + q, check primality."""
        a, b, m = p["a"], p["b"], p["modulus"]
        p_coeff, q_coeff = p["p"], p["q"]

        # Step 1: find all s in [0, m-1]
        solutions_s = [s for s in range(m) if (a * s - b) % m == 0]

        # Step 2 & 3: compute f(s) and check primality
        results = []
        for s in solutions_s:
            fs = s * s + p_coeff * s + q_coeff
            results.append({
                "s": s,
                "f_s": fs,
                "is_prime": bool(isprime(fs)),
            })

        return {
            "step1_solutions": solutions_s,
            "step2_3_results": results,
            "prime_f_values": [r for r in results if r["is_prime"]],
        }

    def _solve_poly_gcd_roots(self, structure: MathStructure) -> dict:
        """Compute GCD of two polynomials and find its roots."""
        p = structure.params
        p1_expr = sympy.sympify(p["p1_str"])
        p2_expr = sympy.sympify(p["p2_str"])

        p1_poly = Poly(p1_expr, _x)
        p2_poly = Poly(p2_expr, _x)
        gcd_poly = sympy.gcd(p1_poly, p2_poly)
        gcd_expr = gcd_poly.as_expr()

        roots = sympy.solve(gcd_expr, _x)
        return {
            "gcd_polynomial": str(gcd_expr),
            "roots": [str(r) for r in roots],
            "count": len(roots),
        }

    def _solve_number_theory_filter(self, p: dict) -> dict:
        """Find all n in [low, high] satisfying all three conditions."""
        lo, hi = p["low"], p["high"]
        excl = p["exclude_primes"]
        m, r = p["modulus"], p["residue"]

        def digit_sum(n: int) -> int:
            return sum(int(d) for d in str(n))

        solutions = []
        for n in range(lo, hi + 1):
            if any(n % q == 0 for q in excl):
                continue
            if n % m != r:
                continue
            if not isprime(digit_sum(n)):
                continue
            solutions.append(n)

        # Count how many each condition eliminates independently
        elim_i = sum(1 for n in range(lo, hi + 1) if any(n % q == 0 for q in excl))
        elim_ii = sum(1 for n in range(lo, hi + 1) if n % m != r)
        elim_iii = sum(1 for n in range(lo, hi + 1) if not isprime(digit_sum(n)))

        return {
            "solutions": solutions,
            "count": len(solutions),
            "eliminated_by_condition": {
                "i": elim_i,
                "ii": elim_ii,
                "iii": elim_iii,
            },
        }
