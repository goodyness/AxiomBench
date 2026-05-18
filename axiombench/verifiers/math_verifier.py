"""Math Verifier for AxiomBench.

Independently verifies solver answers for all four math task types using
per-type substitution / re-enumeration strategies.
Implements Requirement 3.3.
"""

from typing import Any

import sympy
from sympy import Symbol, symbols

from axiombench.generators.base import InternalStructure
from axiombench.generators.math_generator import MathStructure
from axiombench.verifiers.base import BaseVerifier

_x = symbols("x")


class MathVerifier(BaseVerifier):
    """Per-type substitution/re-enumeration verifier for math tasks."""

    def verify(self, structure: InternalStructure, solver_answer: Any) -> bool:
        """Independently confirm the solver's answer.

        Returns True if the check passes, False otherwise.
        Any exception during verification is caught and returns False.
        """
        if not isinstance(structure, MathStructure):
            return False

        try:
            task_type = structure.task_type

            if task_type == "primality_filter":
                return self._verify_primality_filter(structure, solver_answer)
            elif task_type == "polynomial_roots":
                return self._verify_polynomial_roots(structure, solver_answer)
            elif task_type == "modular_arithmetic":
                return self._verify_modular_arithmetic(structure, solver_answer)
            elif task_type == "expression_simplification":
                return self._verify_expression_simplification(structure, solver_answer)
            else:
                return False
        except Exception:
            return False

    # ------------------------------------------------------------------
    # Private verifiers — one per task type
    # ------------------------------------------------------------------

    def _verify_primality_filter(
        self, structure: MathStructure, solver_answer: Any
    ) -> bool:
        """Re-enumerate the range and re-apply sympy.isprime; compare result sets."""
        low: int = structure.params["low"]
        high: int = structure.params["high"]
        expected = [n for n in range(low, high + 1) if sympy.isprime(n)]
        return sorted(solver_answer) == sorted(expected)

    def _verify_polynomial_roots(
        self, structure: MathStructure, solver_answer: Any
    ) -> bool:
        """Substitute each root back into the expression and confirm it equals zero.

        Returns True only if ALL roots verify AND the count matches the expected
        number of roots (per Requirement 3.3).
        """
        expr = structure.expression
        x = Symbol("x")

        # Independently compute expected roots to check count
        expected_roots = sympy.solve(expr, x)

        if len(solver_answer) != len(expected_roots):
            return False

        if not solver_answer:
            # Both are empty — no roots to verify, counts match
            return True

        for root in solver_answer:
            substituted = sympy.simplify(expr.subs(x, root))
            if substituted != 0:
                return False
        return True

    def _verify_modular_arithmetic(
        self, structure: MathStructure, solver_answer: Any
    ) -> bool:
        """For each solution x, confirm (a * x - b) % m == 0.

        Returns True if all solutions pass (vacuously True for empty list).
        """
        a: int = structure.params["a"]
        b: int = structure.params["b"]
        m: int = structure.params["modulus"]

        for sol in solver_answer:
            if (a * int(sol) - b) % m != 0:
                return False
        return True

    def _verify_expression_simplification(
        self, structure: MathStructure, solver_answer: Any
    ) -> bool:
        """Confirm sympy.simplify(solver_result - expected_simplified) == 0."""
        expected = sympy.simplify(structure.expression)
        diff = sympy.simplify(solver_answer - expected)
        return diff == 0
