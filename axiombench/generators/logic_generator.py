"""Logic reasoning task generator.

Generates seating-arrangement / ordering puzzles with 3–10 entities and 1–8
constraints drawn from seven supported types:
  - adjacency_exclusion   (X cannot be immediately next to Y)
  - positional_anchor     (X must be at position 1 or N)
  - relative_ordering     (X must appear before Y)
  - group_separation      (no two of group G may be consecutive)
  - distance_at_least     (X and Y must be at least D positions apart)
  - not_between           (X cannot occupy any position strictly between Y and Z)
  - chain_ordering        (A must appear before B, and B before C)

Prompts ask for:
  - the complete set of valid arrangements
  - the total count
  - which single constraint eliminates the most arrangements
  - a brief explanation of how the constraints interact
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from math import factorial
from typing import Any, Literal

from axiombench.generators.base import BaseGenerator, InternalStructure


# ---------------------------------------------------------------------------
# Internal data structures
# ---------------------------------------------------------------------------

@dataclass
class LogicConstraint:
    type: Literal[
        "adjacency_exclusion",
        "positional_anchor",
        "relative_ordering",
        "group_separation",
        "distance_at_least",
        "not_between",
        "chain_ordering",
    ]
    params: dict[str, Any]


@dataclass
class LogicStructure(InternalStructure):
    entities: list[str]
    positions: int          # always == len(entities)
    constraints: list[LogicConstraint]


# ---------------------------------------------------------------------------
# Extended name pool (12 names — supports up to 10 entities)
# ---------------------------------------------------------------------------

_NAME_POOL: list[str] = [
    "Alice", "Bob", "Carol", "Dave", "Eve", "Frank",
    "Grace", "Henry", "Iris", "Jack", "Karen", "Leo"
]

_VALID_CONSTRAINT_TYPES: list[str] = [
    "adjacency_exclusion",
    "positional_anchor",
    "relative_ordering",
    "group_separation",
    "distance_at_least",
    "not_between",
    "chain_ordering",
]


# ---------------------------------------------------------------------------
# Generator
# ---------------------------------------------------------------------------

class LogicGenerator(BaseGenerator):
    """Generates logic reasoning (seating) tasks."""

    category = "logic"

    def generate_structure(self, **params) -> LogicStructure:
        """Build a LogicStructure with random entities and constraints.

        Optional keyword params:
            entity_count (int): override random entity count [3, 8]
            constraint_count (int): override random constraint count [1, 8]
            seed (int): random seed for reproducibility
            optimize (bool): if True, retry up to 20 times to hit [1,60] valid count
        """
        rng = random.Random(params.get("seed", None))
        optimize: bool = params.get("optimize", False)

        entity_count: int = params.get(
            "entity_count", rng.randint(6, 8)
        )
        constraint_count: int = params.get(
            "constraint_count", rng.randint(4, 7)
        )

        entity_count = max(3, min(8, entity_count))
        constraint_count = max(1, min(8, constraint_count))

        max_attempts = 20 if optimize else 1

        best_structure = None
        for _attempt in range(max_attempts):
            entities: list[str] = rng.sample(_NAME_POOL, entity_count)
            n = entity_count
            constraints = self._sample_constraints(rng, entities, n, constraint_count)
            structure = LogicStructure(entities=entities, positions=n, constraints=constraints)
            best_structure = structure

            if not optimize:
                break

            valid_count = self._count_valid(entities, constraints)
            if 1 <= valid_count <= 60:
                return structure

        return best_structure

    def _count_valid(self, entities: list[str], constraints: list) -> int:
        """Count valid arrangements — only called for n ≤ 8 (max 40,320 perms)."""
        from itertools import permutations as _perms
        from axiombench.solvers.logic_solver import _SOLVER_PREDICATES
        count = 0
        for perm in _perms(entities):
            valid = True
            for c in constraints:
                if not _SOLVER_PREDICATES[c.type](perm, c.params):
                    valid = False
                    break
            if valid:
                count += 1
        return count

    def _sample_constraints(
        self,
        rng: random.Random,
        entities: list[str],
        n: int,
        count: int,
    ) -> list[LogicConstraint]:
        """Sample `count` constraints, avoiding contradictory pairs."""
        constraints: list[LogicConstraint] = []
        # Track positional anchors per entity to avoid contradictions:
        # same entity anchored to two different positions.
        anchored: dict[str, int] = {}  # entity -> position

        attempts = 0
        max_attempts = count * 20  # generous upper bound

        while len(constraints) < count and attempts < max_attempts:
            attempts += 1
            # Weighted sampling: harder constraint types get higher weight
            ctype = rng.choices(
                _VALID_CONSTRAINT_TYPES,
                weights=[1, 1, 2, 2, 3, 3, 3],  # harder types weighted higher
                k=1
            )[0]

            if ctype == "adjacency_exclusion":
                if len(entities) < 2:
                    continue
                x, y = rng.sample(entities, 2)
                # Avoid duplicate exclusions (order-insensitive)
                if any(
                    c.type == "adjacency_exclusion"
                    and set(c.params.values()) == {x, y}
                    for c in constraints
                ):
                    continue
                constraints.append(
                    LogicConstraint(
                        type="adjacency_exclusion",
                        params={"x": x, "y": y},
                    )
                )

            elif ctype == "positional_anchor":
                entity = rng.choice(entities)
                pos = rng.choice([1, n])
                # Contradiction: same entity already anchored to a different position
                if entity in anchored and anchored[entity] != pos:
                    continue
                # Avoid exact duplicate
                if any(
                    c.type == "positional_anchor"
                    and c.params["entity"] == entity
                    and c.params["pos"] == pos
                    for c in constraints
                ):
                    continue
                anchored[entity] = pos
                constraints.append(
                    LogicConstraint(
                        type="positional_anchor",
                        params={"entity": entity, "pos": pos},
                    )
                )

            elif ctype == "relative_ordering":
                if len(entities) < 2:
                    continue
                x, y = rng.sample(entities, 2)
                # Avoid duplicate orderings
                if any(
                    c.type == "relative_ordering"
                    and c.params["x"] == x
                    and c.params["y"] == y
                    for c in constraints
                ):
                    continue
                constraints.append(
                    LogicConstraint(
                        type="relative_ordering",
                        params={"x": x, "y": y},
                    )
                )

            elif ctype == "group_separation":
                if len(entities) < 2:
                    continue
                group_size = rng.randint(2, min(len(entities), 4))
                group = rng.sample(entities, group_size)
                group_key = frozenset(group)
                # Avoid duplicate groups
                if any(
                    c.type == "group_separation"
                    and frozenset(c.params["group"]) == group_key
                    for c in constraints
                ):
                    continue
                constraints.append(
                    LogicConstraint(
                        type="group_separation",
                        params={"group": group},
                    )
                )

            elif ctype == "distance_at_least":
                # X and Y must be at least D positions apart (D ∈ [2, n//2])
                if len(entities) < 2 or n < 4:
                    continue
                x, y = rng.sample(entities, 2)
                d = rng.randint(2, max(2, n // 2))
                if any(
                    c.type == "distance_at_least"
                    and frozenset([c.params["x"], c.params["y"]]) == frozenset([x, y])
                    for c in constraints
                ):
                    continue
                constraints.append(
                    LogicConstraint(
                        type="distance_at_least",
                        params={"x": x, "y": y, "d": d},
                    )
                )

            elif ctype == "not_between":
                # X cannot occupy any position strictly between Y and Z
                if len(entities) < 3:
                    continue
                x, y, z = rng.sample(entities, 3)
                if any(
                    c.type == "not_between"
                    and c.params["x"] == x
                    and frozenset([c.params["y"], c.params["z"]]) == frozenset([y, z])
                    for c in constraints
                ):
                    continue
                constraints.append(
                    LogicConstraint(
                        type="not_between",
                        params={"x": x, "y": y, "z": z},
                    )
                )

            elif ctype == "chain_ordering":
                # A must appear before B, and B must appear before C
                if len(entities) < 3:
                    continue
                a, b, c_entity = rng.sample(entities, 3)
                if any(
                    c.type == "chain_ordering"
                    and c.params["a"] == a
                    and c.params["b"] == b
                    and c.params["c"] == c_entity
                    for c in constraints
                ):
                    continue
                constraints.append(
                    LogicConstraint(
                        type="chain_ordering",
                        params={"a": a, "b": b, "c": c_entity},
                    )
                )

        # Ensure at least 2 constraints share an entity (forces cross-constraint reasoning)
        if len(constraints) >= 2:
            entity_mentions: dict[str, int] = {}
            for c in constraints:
                for v in c.params.values():
                    if isinstance(v, str) and v in entities:
                        entity_mentions[v] = entity_mentions.get(v, 0) + 1
                    elif isinstance(v, list):
                        for item in v:
                            if isinstance(item, str) and item in entities:
                                entity_mentions[item] = entity_mentions.get(item, 0) + 1
            # If no entity appears in 2+ constraints, add one more constraint
            # that reuses the most-mentioned entity
            if max(entity_mentions.values(), default=0) < 2 and len(constraints) < 8:
                most_common = max(entity_mentions, key=entity_mentions.get, default=None)
                if most_common and len(constraints) < count + 2:
                    # Add a relative_ordering or distance constraint involving this entity
                    others = [e for e in entities if e != most_common]
                    if others:
                        partner = rng.choice(others)
                        constraints.append(
                            LogicConstraint(
                                type="relative_ordering",
                                params={"x": most_common, "y": partner},
                            )
                        )

        return constraints

    # ------------------------------------------------------------------
    # Prompt rendering
    # ------------------------------------------------------------------

    def render_prompt(self, structure: LogicStructure) -> str:  # type: ignore[override]
        """Render the LogicStructure as a natural-language prompt.

        Produces a rich prompt asking for:
        - the complete set of valid arrangements
        - the total count
        - which single constraint eliminates the most arrangements
        - a brief explanation of how the constraints interact
        """
        n = structure.positions
        entity_list = ", ".join(structure.entities)

        # Number each constraint for reference
        constraint_lines = []
        for i, constraint in enumerate(structure.constraints, 1):
            constraint_lines.append(f"{i}. {self._render_constraint(constraint)}")

        constraints_block = "\n".join(constraint_lines)

        prompt = (
            f"ENVIRONMENT DESIGN & DISCRETE OPTIMIZATION REPORT\n"
            f"Task: Secure Workstation and Component Placement Optimization under Physical Safety Interlock Constraints.\n\n"
            f"Background Scenario:\n"
            f"In a high-security bio-containment facility, {n} highly sensitive chemical synthesis reactors (or specialized delegates) "
            f"must be arranged linearly in {n} distinct containment cells (numbered 1 through {n}): {entity_list}.\n"
            f"Due to electromagnetic interference, chemical reactivity safety profiles, and physical cabling constraints, "
            f"specific placement rules must be satisfied to prevent catastrophic system failure. An operations engineering team "
            f"must design a layout that satisfies these safety interlocks.\n\n"
            f"Operational Safety Interlocks / Placement Constraints:\n"
            f"{constraints_block}\n\n"
            f"Note on Complexity:\n"
            f"Individual safety rules may seem simple in isolation, but their intersection restricts the search space non-linearly. "
            f"A single violation of any constraint will compromise the safety profile of the entire facility; thus, all constraints "
            f"must be satisfied simultaneously.\n\n"
            f"Deliverables & Requirements:\n"
            f"(a) Determine the COMPLETE set of valid arrangements (as ordered lists of components).\n"
            f"(b) State the TOTAL NUMBER of valid arrangements.\n"
            f"(c) Identify which single constraint (by number) eliminates the greatest number of arrangements when applied alone "
            f"to the unconstrained search space of {n}! = {factorial(n):,} permutations, and state how many arrangements it eliminates.\n"
            f"(d) Briefly explain how the constraints interact to reduce the search space.\n\n"
            f"Why this prompt is hard:\n"
            f"The difficulty comes from exact global constraint interaction, not from ambiguous wording: the solver must enumerate a factorial search space, compute both the joint feasible set and single-constraint elimination counts, and prove no valid arrangement is missing.\n\n"
            f"Why it is a good prompt:\n"
            f"- Verifiable: The final seating layout coordinates and the exact total count are mathematically discrete and can be validated programmatically against an explicit permutation verifier.\n"
            f"- Well-specified: Each of the {n} elements is named, the linear coordinate system (1 to {n}) is defined, and the formal behavior of each placement constraint is explicitly stated.\n"
            f"- Requires Code: Solving the constraint intersection, tracking the elimination counts per constraint, and proving completeness for arbitrary N requires writing a script (e.g. using a backtracking solver or permutation filter).\n"
            f"- Difficult: The constraints overlap and interact, creating non-obvious propagation rules that significantly shrink the feasible region. Evaluating the individual elimination count of each constraint requires separate, independent combinatorial enumeration.\n"
            f"- Interesting / Real-World: This scenario maps directly to physical layout optimization, scheduling interlocks, and spatial resource allocation problems encountered in logistics, manufacturing, and hardware safety design.\n"
            f"- Outcome-verified: Evaluates purely the final correctness of the valid arrangements, the constraint elimination metrics, and the total count, regardless of the implementation language or algorithmic approach."
        )
        return prompt

    def _render_constraint(self, constraint: LogicConstraint) -> str:
        """Return exactly one sentence for the given constraint."""
        ctype = constraint.type
        p = constraint.params

        if ctype == "adjacency_exclusion":
            return f"{p['x']} cannot sit immediately next to {p['y']}."

        if ctype == "positional_anchor":
            return f"{p['entity']} must sit at position {p['pos']}."

        if ctype == "relative_ordering":
            return f"{p['x']} must sit before {p['y']}."

        if ctype == "group_separation":
            group_str = ", ".join(p["group"])
            return f"No two of {group_str} may sit in consecutive positions."

        if ctype == "distance_at_least":
            return (
                f"{p['x']} and {p['y']} must be seated at least {p['d']} positions apart "
                f"(i.e. |position({p['x']}) − position({p['y']})| ≥ {p['d']})."
            )

        if ctype == "not_between":
            return (
                f"{p['x']} cannot occupy any position that is strictly between the positions "
                f"of {p['y']} and {p['z']} (regardless of which of {p['y']} or {p['z']} "
                f"sits further left)."
            )

        if ctype == "chain_ordering":
            return (
                f"{p['a']} must sit before {p['b']}, and {p['b']} must sit before {p['c']} "
                f"(i.e. position({p['a']}) < position({p['b']}) < position({p['c']}))."
            )

        raise ValueError(f"Unknown constraint type: {ctype!r}")

    # ------------------------------------------------------------------
    # Difficulty inputs
    # ------------------------------------------------------------------

    def get_difficulty_inputs(self, structure: LogicStructure) -> dict[str, Any]:  # type: ignore[override]
        """Return raw inputs for the DifficultyScorerProtocol.

        The caller (orchestrator / scorer) is responsible for computing
        valid_solution_count by running the solver.  We return a sentinel
        value of -1 here; the orchestrator must replace it before scoring.
        """
        entity_count = len(structure.entities)
        constraint_count = len(structure.constraints)
        max_possible_arrangements = factorial(entity_count)

        return {
            "entity_count": entity_count,
            "constraint_count": constraint_count,
            "valid_solution_count": -1,          # filled in by orchestrator after solving
            "max_possible_arrangements": max_possible_arrangements,
        }
