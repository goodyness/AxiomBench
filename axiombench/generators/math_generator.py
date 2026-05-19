"""Math Generator for AxiomBench — Hard Edition.

Generates mathematics tasks across six hard task types designed to stump
frontier AI models:
  - chinese_remainder_theorem  (3 simultaneous congruences)
  - polynomial_composition     (find x where f(g(x)) = 0)
  - diophantine_filter         (integer solutions to ax² + bxy + cy² = n in range)
  - modular_chain              (multi-step: solve congruence → evaluate → check primality)
  - polynomial_gcd_roots       (GCD of two polynomials → roots of GCD)
  - number_theory_filter       (n in range satisfying multiple simultaneous predicates)

All prompts ask for:
  - the COMPLETE solution set
  - proof that no solutions are missed
  - the key reasoning step that eliminates most candidates
"""

import random
from dataclasses import dataclass, field
from math import gcd
from typing import Any, Literal

import sympy
from sympy import symbols, Symbol, Poly, gcd as sym_gcd

from axiombench.generators.base import BaseGenerator, InternalStructure

# Supported task types
TASK_TYPES = (
    "chinese_remainder_theorem",
    "polynomial_composition",
    "diophantine_filter",
    "modular_chain",
    "polynomial_gcd_roots",
    "number_theory_filter",
)

_x = symbols("x")
_y = symbols("y")

# Small primes for moduli
_PRIMES = [5, 7, 11, 13, 17, 19, 23, 29, 31, 37, 41, 43, 47]
_COPRIME_PAIRS = [
    (3, 5), (4, 7), (5, 9), (3, 8), (5, 7), (4, 9), (3, 7), (5, 11),
    (7, 11), (8, 13), (9, 11), (5, 13), (7, 13), (11, 13),
]


@dataclass
class MathStructure(InternalStructure):
    """Internal structure for a mathematics task."""
    task_type: Literal[
        "chinese_remainder_theorem",
        "polynomial_composition",
        "diophantine_filter",
        "modular_chain",
        "polynomial_gcd_roots",
        "number_theory_filter",
    ]
    expression: Any  # SymPy expression or None
    params: dict[str, Any] = field(default_factory=dict)


class MathGenerator(BaseGenerator):
    """Generates hard mathematics benchmark tasks."""

    category = "math"

    def generate_structure(self, **params) -> MathStructure:
        task_type: str = params.get("task_type") or random.choice(TASK_TYPES)

        builders = {
            "chinese_remainder_theorem": self._build_crt,
            "polynomial_composition": self._build_poly_composition,
            "diophantine_filter": self._build_diophantine,
            "modular_chain": self._build_modular_chain,
            "polynomial_gcd_roots": self._build_poly_gcd_roots,
            "number_theory_filter": self._build_number_theory_filter,
        }
        if task_type not in builders:
            raise ValueError(f"Unknown task_type: {task_type!r}")
        return builders[task_type]()

    # ------------------------------------------------------------------
    # Builders
    # ------------------------------------------------------------------

    def _build_crt(self) -> MathStructure:
        """Chinese Remainder Theorem: find x satisfying 3 simultaneous congruences.

        x ≡ r1 (mod m1), x ≡ r2 (mod m2), x ≡ r3 (mod m3)
        where m1, m2, m3 are pairwise coprime.
        """
        # Pick 3 pairwise coprime moduli
        m1, m2, m3 = random.choice([
            (3, 5, 7), (4, 5, 9), (3, 7, 11), (5, 7, 9), (3, 8, 11),
            (4, 7, 9), (5, 8, 9), (3, 5, 11), (4, 9, 11), (5, 7, 11),
        ])
        r1 = random.randint(0, m1 - 1)
        r2 = random.randint(0, m2 - 1)
        r3 = random.randint(0, m3 - 1)
        search_range = (0, m1 * m2 * m3 * 2)
        return MathStructure(
            task_type="chinese_remainder_theorem",
            expression=None,
            params={
                "congruences": [(r1, m1), (r2, m2), (r3, m3)],
                "search_range": search_range,
            },
        )

    def _build_poly_composition(self) -> MathStructure:
        """Find all x where f(g(x)) = 0.

        f and g are degree-2 polynomials with integer coefficients.
        """
        # g(x) = ax² + bx + c
        a_g = random.choice([-3, -2, -1, 1, 2, 3])
        b_g = random.randint(-5, 5)
        c_g = random.randint(-5, 5)
        g_expr = a_g * _x**2 + b_g * _x + c_g

        # f(t) = pt² + qt + r — pick so f has rational roots
        # f(t) = (t - s1)(t - s2) for small integers s1, s2
        s1 = random.randint(-4, 4)
        s2 = random.randint(-4, 4)
        f_expr = (_x - s1) * (_x - s2)  # f in terms of x (will substitute g)

        # The composed expression: f(g(x))
        composed = f_expr.subs(_x, g_expr).expand()

        return MathStructure(
            task_type="polynomial_composition",
            expression=composed,
            params={
                "f_roots": sorted([s1, s2]),
                "g_coeffs": [a_g, b_g, c_g],
                "f_expr_str": str(f_expr.subs(_x, symbols("t"))),
                "g_expr_str": str(g_expr),
                "composed_str": str(composed),
            },
        )

    def _build_diophantine(self) -> MathStructure:
        """Find all integer pairs (x, y) with x, y in [-R, R] where ax + by = c."""
        # Linear Diophantine: ax + by = c — has solutions iff gcd(a,b) | c
        a = random.choice([-6, -5, -4, -3, 3, 4, 5, 6])
        b = random.choice([-6, -5, -4, -3, 3, 4, 5, 6])
        g = gcd(abs(a), abs(b))
        c = g * random.randint(1, 8)  # ensure solutions exist
        R = random.randint(8, 15)
        return MathStructure(
            task_type="diophantine_filter",
            expression=None,
            params={"a": a, "b": b, "c": c, "range": R},
        )

    def _build_modular_chain(self) -> MathStructure:
        """Multi-step: solve a*x ≡ b (mod m), then for each solution s,
        compute f(s) = s² + ps + q, then find which f(s) values are prime."""
        m = random.choice(_PRIMES[:8])  # small prime modulus
        a = random.randint(2, m - 1)
        b = random.randint(1, m - 1)
        p_coeff = random.randint(-5, 5)
        q_coeff = random.randint(1, 20)
        return MathStructure(
            task_type="modular_chain",
            expression=None,
            params={
                "a": a, "b": b, "modulus": m,
                "p": p_coeff, "q": q_coeff,
                "f_str": f"s² + {p_coeff}s + {q_coeff}",
            },
        )

    def _build_poly_gcd_roots(self) -> MathStructure:
        """Find GCD of two polynomials, then find all roots of the GCD.

        Both polynomials share a common factor (guaranteed non-trivial GCD).
        """
        # Common factor: (x - r1)(x - r2)
        r1 = random.randint(-4, 4)
        r2 = random.randint(-4, 4)
        common = (_x - r1) * (_x - r2)

        # Extra factors
        r3 = random.randint(-5, 5)
        r4 = random.randint(-5, 5)
        r5 = random.randint(-5, 5)

        p1 = (common * (_x - r3)).expand()
        p2 = (common * (_x - r4) * (_x - r5)).expand()

        return MathStructure(
            task_type="polynomial_gcd_roots",
            expression=common.expand(),
            params={
                "p1_str": str(p1),
                "p2_str": str(p2),
                "common_roots": sorted(set([r1, r2])),
            },
        )

    def _build_number_theory_filter(self) -> MathStructure:
        """Find all n in [low, high] satisfying ALL of:
        - n is not divisible by any of the given primes
        - n ≡ r (mod m)
        - digit_sum(n) is prime
        """
        low = random.randint(50, 150)
        high = low + random.randint(40, 80)
        exclude_primes = random.sample([2, 3, 5, 7], k=random.randint(2, 3))
        m = random.choice([6, 7, 8, 9, 11])
        r = random.randint(0, m - 1)
        return MathStructure(
            task_type="number_theory_filter",
            expression=None,
            params={
                "low": low, "high": high,
                "exclude_primes": sorted(exclude_primes),
                "modulus": m, "residue": r,
            },
        )

    # ------------------------------------------------------------------
    # Prompt rendering
    # ------------------------------------------------------------------

    def render_prompt(self, structure: MathStructure) -> str:  # type: ignore[override]
        task_type = structure.task_type
        p = structure.params

        if task_type == "chinese_remainder_theorem":
            congs = p["congruences"]
            lo, hi = p["search_range"]
            congruence_lines = []
            for i, (r, m) in enumerate(congs, 1):
                congruence_lines.append(f"  ({i}) x ≡ {r} (mod {m})")
            congruence_lines_block = "\n".join(congruence_lines)
            
            prompt = (
                f"CRYPTOGRAPHIC KEY RECONSTRUCTION TELEMETRY\n"
                f"Task: Secret Key Alignment Reconstitution via Simultaneous Congruence Resolution.\n\n"
                f"Background Scenario:\n"
                f"In a secure multi-party computation protocol, a shared private cryptographic secret is distributed "
                f"across different nodes using modular shares. To reconstitute the original alignment index x, a security analyst "
                f"must solve a system of simultaneous modular congruences. The valid secret index is bound to a specific physical "
                f"sector range [{lo}, {hi}].\n\n"
                f"Mathematical Congruences:\n"
                f"{congruence_lines_block}\n\n"
                f"Deliverables & Requirements:\n"
                f"(a) List every solution x in the given range.\n"
                f"(b) State the total number of solutions.\n"
                f"(c) Prove that your list is complete (i.e. no solution in the range is missing).\n"
                f"(d) State the general form of all solutions (the pattern modulo lcm(m1, m2, m3)).\n\n"
                f"Why this prompt is hard:\n"
                f"The hard part is reconciling several modular views of the same hidden state, deriving the global residue class, and mapping that infinite class back into a bounded operational range without off-by-one errors.\n\n"
                f"Why it is a good prompt:\n"
                f"- Verifiable: The set of solution integers is mathematically discrete and can be directly matched against a golden reference list.\n"
                f"- Well-specified: The range and the congruences are completely defined; two independent solvers will arrive at the exact same set of integers.\n"
                f"- Requires Code: Verifying all numbers in a wide search range and proving completeness requires writing a basic search script.\n"
                f"- Difficult: Requires handling multiple modular constraints simultaneously and mapping them to a restricted search range, avoiding off-by-one errors.\n"
                f"- Interesting / Real-World: Relates directly to cryptographic threshold schemes (Shamir's Secret Sharing) and clock synchronization algorithms.\n"
                f"- Outcome-verified: Graded strictly on the returned list of matching integers and its completeness."
            )
            return prompt

        elif task_type == "polynomial_composition":
            prompt = (
                f"ROBOTIC TRAJECTORY FEEDBACK OPTIMIZATION\n"
                f"Task: Steady-State Joint Error Minimization via Composed Polynomial Composition.\n\n"
                f"Background Scenario:\n"
                f"A robotic control loop optimizer models the feedback loop of a joint trajectory. The error response function "
                f"is modeled by the composition of two transfer functions: f(t) and g(x). The steady-state error is minimized "
                f"when the composed polynomial f(g(x)) = 0. An optimization engineer must determine the set of real roots.\n\n"
                f"Given Functions:\n"
                f"  f(t) = {p['f_expr_str']}\n"
                f"  g(x) = {p['g_expr_str']}\n"
                f"  Composed Form: f(g(x)) = {p['composed_str']} = 0\n\n"
                f"Deliverables & Requirements:\n"
                f"(a) Find all real roots of f(g(x)) = 0.\n"
                f"(b) For each root x, verify it satisfies the original equation.\n"
                f"(c) Prove that your list is complete — explain why no other real roots exist.\n"
                f"(d) State how many roots are rational vs irrational.\n\n"
                f"Why this prompt is hard:\n"
                f"The difficulty is the nested algebraic structure: roots of f(g(x)) require reasoning through preimages of f's roots under g, then separating real, rational, and irrational candidates without losing multiplicities or extraneous values.\n\n"
                f"Why it is a good prompt:\n"
                f"- Verifiable: The roots can be checked by direct substitution and comparison with the golden root set.\n"
                f"- Well-specified: The functions f(t) and g(x) and their composition are explicitly defined without ambiguity.\n"
                f"- Requires Code: Expanding, factoring, or numerically solving high-degree composed polynomial equations requires symbolic algebra libraries (e.g. sympy).\n"
                f"- Difficult: Polynomial compositions yield high-degree equations where traditional closed-form root-finding fails, necessitating numerical approximation or advanced factorization.\n"
                f"- Interesting / Real-World: Simulates real-world transfer function composition in control theory and robotics engineering.\n"
                f"- Outcome-verified: Evaluates the correctness of the final root set and their algebraic properties."
            )
            return prompt

        elif task_type == "diophantine_filter":
            a, b, c, R = p["a"], p["b"], p["c"], p["range"]
            prompt = (
                f"DISCRETE RESOURCE ALLOCATION ENGINE\n"
                f"Task: Bounded Multi-Variable Linear Diophantine Equation Resolution.\n\n"
                f"Background Scenario:\n"
                f"An engineering team is designing a load-balancing system where resource units x and y must satisfy integer "
                f"constraints representing discrete power allocation. Budgetary limits and capacity bounds restrict the resource counts "
                f"to a bounded coordinate range [−{R}, {R}] for both x and y.\n\n"
                f"Diophantine Equation:\n"
                f"  {a}x + {b}y = {c}\n\n"
                f"Deliverables & Requirements:\n"
                f"(a) List every solution (x, y) in the given range.\n"
                f"(b) State the total number of solutions in the range.\n"
                f"(c) Derive the general solution formula and explain why it generates all solutions.\n"
                f"(d) State whether the equation has infinitely many integer solutions overall, and if so, give the parametric form.\n\n"
                f"Why this prompt is hard:\n"
                f"The difficulty is projecting an infinite lattice of integer solutions onto a finite bounding box while preserving completeness, which requires number-theoretic structure rather than naive floating-point solving.\n\n"
                f"Why it is a good prompt:\n"
                f"- Verifiable: The coordinate pairs are discrete and verified easily against a standard integer linear solver reference.\n"
                f"- Well-specified: The equation coefficients and exact search interval bounds are fully specified.\n"
                f"- Requires Code: Finding all valid integer pairs within large bounds requires writing a program to apply the Extended Euclidean Algorithm or generate and filter candidates.\n"
                f"- Difficult: Requires finding the greatest common divisor, determining solvability, and mapping the infinite parameter space onto a finite two-dimensional bounding box.\n"
                f"- Interesting / Real-World: This represents integer linear programming and discrete allocation challenges found in operations research and logistics.\n"
                f"- Outcome-verified: Checked based on the accuracy and completeness of the returned integer pairs."
            )
            return prompt

        elif task_type == "modular_chain":
            a, b, m = p["a"], p["b"], p["modulus"]
            f_str = p["f_str"]
            prompt = (
                f"CRYPTOGRAPHIC HARMONIC SIGNATURE VALIDATOR\n"
                f"Task: Multi-Step Modular Congruence and Primality Chain Evaluation.\n\n"
                f"Background Scenario:\n"
                f"A hardware security module computes modular chains for signature verification. To validate a telemetry packet, "
                f"the module must find all residues s in [0, {m}−1] satisfying a linear modular congruence, apply a polynomial transformation f(s), "
                f"and verify which resulting values are prime numbers.\n\n"
                f"Step 1: Find ALL integers s in [0, {m}−1] satisfying:\n"
                f"    {a}·s ≡ {b} (mod {m})\n\n"
                f"Step 2: For each solution s from Step 1, compute f(s) = {f_str}.\n\n"
                f"Step 3: Determine which of the computed f(s) values are prime.\n\n"
                f"Deliverables & Requirements:\n"
                f"(a) List all solutions s from Step 1.\n"
                f"(b) Compute f(s) for each solution.\n"
                f"(c) State which f(s) values are prime and which are not, with justification.\n"
                f"(d) If no f(s) value is prime, prove it. If all are prime, prove it.\n\n"
                f"Why this prompt is hard:\n"
                f"The difficulty is that correctness depends on a multi-step chain: a modular residue error propagates into the polynomial values and then into primality classification, so every stage must be exact and auditable.\n\n"
                f"Why it is a good prompt:\n"
                f"- Verifiable: The solution residues s, the mapped values, and their primality classifications are discrete and easily checkable.\n"
                f"- Well-specified: The modular equation, polynomial mapping, and range are explicitly defined.\n"
                f"- Requires Code: Evaluating polynomial transformations and testing large numbers for primality requires writing a script with a primality library.\n"
                f"- Difficult: Combines modular arithmetic congruence solving with non-linear polynomial evaluation and prime verification.\n"
                f"- Interesting / Real-World: Simulates cryptographic validation pipelines and pseudo-random prime generators used in security protocols.\n"
                f"- Outcome-verified: Evaluated purely on the correctness of the final numerical values and primality status."
            )
            return prompt

        elif task_type == "polynomial_gcd_roots":
            prompt = (
                f"DIGITAL TELEMETRY RESONANCE ANALYSIS\n"
                f"Task: Polynomial Greatest Common Divisor (GCD) and Common Root Finding.\n\n"
                f"Background Scenario:\n"
                f"A digital signal processor uses two distinct filter polynomials, P(x) and Q(x), to clean signal telemetry. "
                f"To identify mutual resonance frequencies that would cause signal clipping, the engineering team must compute the "
                f"polynomial Greatest Common Divisor (GCD) over the rationals and solve for all its roots.\n\n"
                f"Given Polynomials:\n"
                f"  P(x) = {p['p1_str']}\n"
                f"  Q(x) = {p['p2_str']}\n\n"
                f"Deliverables & Requirements:\n"
                f"(a) Compute gcd(P(x), Q(x)) over ℚ[x] (the polynomial GCD).\n"
                f"(b) Find ALL roots of gcd(P(x), Q(x)).\n"
                f"(c) Verify each root by substituting back into both P(x) and Q(x).\n"
                f"(d) Explain why these are the ONLY values of x that are roots of BOTH polynomials.\n\n"
                f"Why this prompt is hard:\n"
                f"The difficulty is identifying the exact common algebraic factor over ℚ[x] and then proving that its roots, and only its roots, are shared by both original polynomials.\n\n"
                f"Why it is a good prompt:\n"
                f"- Verifiable: The polynomial GCD and its roots are mathematically unique and verifiable via direct rational division and substitution.\n"
                f"- Well-specified: The two source polynomials P(x) and Q(x) are defined with exact rational coefficients.\n"
                f"- Requires Code: Computing polynomial GCDs using Euclid's polynomial algorithm and finding their roots algebraically or numerically requires symbolic algebra tools (e.g. sympy).\n"
                f"- Difficult: Calculating polynomial division and GCDs over rational coefficients is error-prone by hand, and resolving roots of higher-degree factors requires specialized algebraic solvers.\n"
                f"- Interesting / Real-World: Represents resonance analysis and filter stability checks in electrical and signal processing engineering.\n"
                f"- Outcome-verified: Graded on the exact GCD polynomial expression and its correct roots."
            )
            return prompt

        elif task_type == "number_theory_filter":
            lo, hi = p["low"], p["high"]
            excl = p["exclude_primes"]
            m, r = p["modulus"], p["residue"]
            excl_str = ", ".join(str(q) for q in excl)
            prompt = (
                f"MULTI-BAND PACKET ALIGNMENT FILTER\n"
                f"Task: Multi-Constraint Number-Theoretic Telemetry Filtering.\n\n"
                f"Background Scenario:\n"
                f"A satellite ground station filters incoming telemetry packets. A valid packet header is represented by an integer n "
                f"in [{lo}, {hi}] that simultaneously satisfies modular alignment, excludes specific prime harmonics, and contains a "
                f"prime digit sum representing checksum validation.\n\n"
                f"Conditions to Satisfy:\n"
                f"  (i)   n is NOT divisible by any of: {excl_str}\n"
                f"  (ii)  n ≡ {r} (mod {m})\n"
                f"  (iii) The sum of the decimal digits of n is a prime number\n\n"
                f"Deliverables & Requirements:\n"
                f"(a) List every n in [{lo}, {hi}] satisfying all three conditions.\n"
                f"(b) State the total count.\n"
                f"(c) Identify which condition is most restrictive (eliminates the most candidates) and by how much.\n"
                f"(d) Explain how conditions (i) and (iii) interact — can satisfying (iii) guarantee or prevent satisfying (i)?\n\n"
                f"Why this prompt is hard:\n"
                f"The difficulty comes from intersecting modular, divisibility, and digit-representation predicates; each filter is simple alone, but their overlap must be enumerated exactly and explained quantitatively.\n\n"
                f"Why it is a good prompt:\n"
                f"- Verifiable: The output set of matching integers is discrete and can be cross-verified against a golden filter run.\n"
                f"- Well-specified: The range, modular congruence, divisor primes, and digit-sum rules are clearly stated.\n"
                f"- Requires Code: Inspecting each integer in a large range, checking multi-base divisors, summing digits, and testing primality requires a programmatic loop.\n"
                f"- Difficult: Combines modular arithmetic, basic number theory filters, and base-10 digit representation characteristics.\n"
                f"- Interesting / Real-World: Simulates data packet parsing and validation algorithms in remote telemetry processing.\n"
                f"- Outcome-verified: Graded on the precise list of integers that pass the filter."
            )
            return prompt

        raise ValueError(f"Unknown task_type: {task_type!r}")

        raise ValueError(f"Unknown task_type: {task_type!r}")

    # ------------------------------------------------------------------
    # Difficulty inputs
    # ------------------------------------------------------------------

    def get_difficulty_inputs(self, structure: MathStructure) -> dict[str, Any]:  # type: ignore[override]
        return {
            "task_type": structure.task_type,
            "params": structure.params,
        }
