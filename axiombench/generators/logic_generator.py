"""Logic reasoning task generator.

Generates seating-arrangement / ordering puzzles with 3–8 entities and 1–6
constraints drawn from four supported types:
  - adjacency_exclusion
  - positional_anchor
  - relative_ordering
  - group_separation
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
    ]
    params: dict[str, Any]


@dataclass
class LogicStructure(InternalStructure):
    entities: list[str]
    positions: int          # always == len(entities)
    constraints: list[LogicConstraint]


# ---------------------------------------------------------------------------
# Fixed name pool (8 names — one per maximum entity count)
# ---------------------------------------------------------------------------

_NAME_POOL: list[str] = [
    "Alice", "Bob", "Carol", "Dave", "Eve", "Frank", "Grace", "Henry"
]

_VALID_CONSTRAINT_TYPES: list[str] = [
    "adjacency_exclusion",
    "positional_anchor",
    "relative_ordering",
    "group_separation",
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
            constraint_count (int): override random constraint count [1, 6]
            seed (int): random seed for reproducibility
        """
        rng = random.Random(params.get("seed", None))

        entity_count: int = params.get(
            "entity_count", rng.randint(3, 8)
        )
        constraint_count: int = params.get(
            "constraint_count", rng.randint(1, 6)
        )

        # Clamp to valid ranges (defensive)
        entity_count = max(3, min(8, entity_count))
        constraint_count = max(1, min(6, constraint_count))

        entities: list[str] = rng.sample(_NAME_POOL, entity_count)
        n = entity_count

        constraints = self._sample_constraints(rng, entities, n, constraint_count)

        return LogicStructure(
            entities=entities,
            positions=n,
            constraints=constraints,
        )

    # ------------------------------------------------------------------
    # Constraint sampling
    # ------------------------------------------------------------------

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
            ctype = rng.choice(_VALID_CONSTRAINT_TYPES)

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

        return constraints

    # ------------------------------------------------------------------
    # Prompt rendering
    # ------------------------------------------------------------------

    def render_prompt(self, structure: LogicStructure) -> str:  # type: ignore[override]
        """Render the LogicStructure as a natural-language prompt.

        Produces exactly one sentence per constraint — no more, no less.
        """
        n = structure.positions
        entity_list = ", ".join(structure.entities)

        lines: list[str] = [
            f"There are {n} people to be seated in {n} positions: {entity_list}. "
            f"Determine the valid seating arrangement(s) given the following constraints:"
        ]

        for constraint in structure.constraints:
            lines.append(self._render_constraint(constraint))

        return "\n".join(lines)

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
