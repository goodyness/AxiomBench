"""Math Solver for AxiomBench.

Computes deterministic answers for all four math task types using SymPy.
Implements Requirement 3.2.
"""

from math import gcd
from typing import Any

import sympy
from sympy import Symbol, symbols

from axiombench.generators.base import InternalStructure
from axiombench.generators.math_generator import MathStructure
from axiombench.solvers.base import BaseSolver

_x = symbols("x")


class MathSolver(BaseSolver):
    """SymPy-based solver for math tasks."""

    def solve(self, structure: InternalStructure) -> Any:
        """Compute the answer for a MathStructure.

        Returns:
            - primality_filter: list[int] of primes in [low, high]
            - polynomial_roots: list of SymPy expressions (exact roots)
            - modular_arithmetic: list[int] of solutions x in [0, m-1]
            - expression_simplification: SymPy expression (simplified form)
        """
        if not isinstance(structure, MathStructure):
            raise TypeError(f"Expected MathStructure, got {type(structure)!r}")

        task_type = structure.task_type

        if task_type == "primality_filter":
            return self._solve_primality_filter(structure)
        elif task_type == "polynomial_roots":
            return self._solve_polynomial_roots(structure)
        elif task_type == "modular_arithmetic":
            return self._solve_modular_arithmetic(structure)
        elif task_type == "expression_simplification":
            return self._solve_expression_simplification(structure)
        else:
            raise ValueError(f"Unknown task_type: {task_type!r}")

    # ------------------------------------------------------------------
    # Private solvers — one per task type
    # ------------------------------------------------------------------

    def _solve_primality_filter(self, structure: MathStructure) -> list[int]:
        """Return all primes in [low, high] inclusive."""
        low: int = structure.params["low"]
        high: int = structure.params["high"]
        return [n for n in range(low, high + 1) if sympy.isprime(n)]

    def _solve_polynomial_roots(self, structure: MathStructure) -> list[Any]:
        """Return all roots of the polynomial expression."""
        expr = structure.expression
        return sympy.solve(expr, Symbol("x"))

    def _solve_modular_arithmetic(self, structure: MathStructure) -> list[int]:
        """Solve a*x ≡ b (mod m) and return all solutions in [0, m-1].

        If gcd(a, m) == 1, there is exactly one solution: mod_inverse(a, m) * b % m.
        Otherwise, solutions exist iff gcd(a, m) divides b; there are gcd(a, m)
        solutions spaced m // gcd(a, m) apart.
        """
        a: int = structure.params["a"]
        b: int = structure.params["b"]
        m: int = structure.params["modulus"]

        g = gcd(a, m)
        if g == 1:
            # Unique solution
            x0 = int(sympy.mod_inverse(a, m)) * b % m
            return [x0]
        else:
            # Solutions exist iff g divides b
            if b % g != 0:
                return []
            # Reduce: (a/g)*x ≡ (b/g) (mod m/g)
            a2, b2, m2 = a // g, b // g, m // g
            x0 = int(sympy.mod_inverse(a2, m2)) * b2 % m2
            # All solutions: x0, x0 + m2, x0 + 2*m2, ..., x0 + (g-1)*m2
            return sorted([(x0 + i * m2) % m for i in range(g)])

    def _solve_expression_simplification(self, structure: MathStructure) -> Any:
        """Return the simplified SymPy expression."""
        return sympy.simplify(structure.expression)
