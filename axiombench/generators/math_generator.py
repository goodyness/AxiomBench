"""Math Generator for AxiomBench.

Generates mathematics tasks across four types:
  - primality_filter
  - polynomial_roots
  - modular_arithmetic
  - expression_simplification

All prompt parameters are derived directly from the internal MathStructure;
no values are invented during prompt rendering (Requirement 3.7).
"""

import random
from dataclasses import dataclass, field
from typing import Any, Literal

import sympy
from sympy import symbols, sin, cos, exp, log

from axiombench.generators.base import BaseGenerator, InternalStructure

# Supported task types
TASK_TYPES = (
    "primality_filter",
    "polynomial_roots",
    "modular_arithmetic",
    "expression_simplification",
)

# Small list of primes in [3, 97] for modular arithmetic modulus sampling
_SMALL_PRIMES = [
    3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37, 41, 43, 47,
    53, 59, 61, 67, 71, 73, 79, 83, 89, 97,
]

# Fixed symbolic variable used throughout
_x = symbols("x")

# Expression templates for expression_simplification (exactly the four from the design spec)
_SIMPLIFICATION_TEMPLATES = [
    # (x**2 - 1) / (x - 1)  simplifies to x + 1
    lambda: (_x**2 - 1) / (_x - 1),
    # sin^2 + cos^2 = 1
    lambda: sin(_x)**2 + cos(_x)**2,
    # (x**3 - x) / x  simplifies to x**2 - 1
    lambda: (_x**3 - _x) / _x,
    # exp(log(x)) simplifies to x
    lambda: exp(log(_x)),
]


@dataclass
class MathStructure(InternalStructure):
    """Internal structure for a mathematics task."""
    task_type: Literal[
        "primality_filter",
        "polynomial_roots",
        "modular_arithmetic",
        "expression_simplification",
    ]
    expression: Any  # SymPy expression or None (for primality_filter / modular_arithmetic)
    params: dict[str, Any] = field(default_factory=dict)


class MathGenerator(BaseGenerator):
    """Generates mathematics benchmark tasks using SymPy."""

    category = "math"

    def generate_structure(self, **params) -> MathStructure:
        """Sample a task type and build the corresponding MathStructure.

        An optional ``task_type`` keyword argument can pin the type for testing.
        All other parameters are sampled randomly.
        """
        task_type: str = params.get("task_type") or random.choice(TASK_TYPES)

        if task_type == "primality_filter":
            return self._build_primality_filter()
        elif task_type == "polynomial_roots":
            return self._build_polynomial_roots()
        elif task_type == "modular_arithmetic":
            return self._build_modular_arithmetic()
        elif task_type == "expression_simplification":
            return self._build_expression_simplification()
        else:
            raise ValueError(f"Unknown task_type: {task_type!r}")

    # ------------------------------------------------------------------
    # Private builders — one per task type
    # ------------------------------------------------------------------

    def _build_primality_filter(self) -> MathStructure:
        """Sample range [low, high] and build a primality_filter structure.

        low ∈ [2, 50], high = low + randint(10, 100)
        """
        low = random.randint(2, 50)
        high = low + random.randint(10, 100)
        return MathStructure(
            task_type="primality_filter",
            expression=None,  # predicate-based; no SymPy expression needed
            params={"low": low, "high": high},
        )

    def _build_polynomial_roots(self) -> MathStructure:
        """Sample degree ∈ [2, 4] with random integer coefficients ∈ [-10, 10].

        Leading coefficient is guaranteed non-zero.
        coefficients list is ordered from highest degree to constant term.
        """
        degree = random.randint(2, 4)
        # Leading coefficient must be non-zero; sample from [-10, 10] \ {0}
        leading = random.choice([c for c in range(-10, 11) if c != 0])
        rest = [random.randint(-10, 10) for _ in range(degree)]
        coefficients = [leading] + rest  # length = degree + 1

        # Build the SymPy polynomial expression:
        # coefficients[0]*x^degree + coefficients[1]*x^(degree-1) + ... + coefficients[-1]
        expr = sum(
            c * _x ** (degree - i) for i, c in enumerate(coefficients)
        )

        return MathStructure(
            task_type="polynomial_roots",
            expression=expr,
            params={
                "coefficients": coefficients,
                "variable": "x",
            },
        )

    def _build_modular_arithmetic(self) -> MathStructure:
        """Sample a ∈ [2, 100], b ∈ [1, 100], m from small primes.

        expression = None (the equation is a*x ≡ b (mod m))
        """
        a = random.randint(2, 100)
        b = random.randint(1, 100)
        m = random.choice(_SMALL_PRIMES)  # prime modulus in [3, 97]

        return MathStructure(
            task_type="modular_arithmetic",
            expression=None,  # the congruence is fully described by params
            params={"a": a, "b": b, "modulus": m},
        )

    def _build_expression_simplification(self) -> MathStructure:
        """Build a SymPy expression from the four canonical simplifiable templates."""
        template = random.choice(_SIMPLIFICATION_TEMPLATES)
        expr = template()
        return MathStructure(
            task_type="expression_simplification",
            expression=expr,
            params={"expression_str": str(expr)},
        )

    # ------------------------------------------------------------------
    # Prompt rendering — all parameters derived from internal structure
    # ------------------------------------------------------------------

    def render_prompt(self, structure: MathStructure) -> str:  # type: ignore[override]
        """Convert a MathStructure to a natural-language prompt.

        Every parameter in the prompt is derived from ``structure.params``;
        no value is invented here (Requirement 3.7).
        """
        task_type = structure.task_type
        p = structure.params

        if task_type == "primality_filter":
            return f"List all prime numbers in the range [{p['low']}, {p['high']}]."

        elif task_type == "polynomial_roots":
            # Render the polynomial string from the SymPy expression
            poly_str = str(structure.expression)
            return f"Find all roots of the polynomial: {poly_str} = 0."

        elif task_type == "modular_arithmetic":
            return (
                f"Find all x in [0, {p['modulus']}-1] such that "
                f"{p['a']}*x \u2261 {p['b']} (mod {p['modulus']})."
            )

        elif task_type == "expression_simplification":
            return f"Simplify the expression: {p['expression_str']}."

        else:
            raise ValueError(f"Unknown task_type: {task_type!r}")

    # ------------------------------------------------------------------
    # Difficulty inputs
    # ------------------------------------------------------------------

    def get_difficulty_inputs(self, structure: MathStructure) -> dict[str, Any]:  # type: ignore[override]
        """Return raw inputs for the DifficultyScorerProtocol.

        Includes at minimum ``task_type`` and ``params`` so the scorer can
        derive degree, range size, and answer count.
        """
        return {
            "task_type": structure.task_type,
            "params": structure.params,
        }
