"""
Difficulty scoring system for AxiomBench.

Provides the DifficultyScorerProtocol, DifficultyScorer class, and standalone
score/renormalize functions used by all domain generators.
"""

from typing import Protocol, runtime_checkable


def score(components: dict[str, float], weights: dict[str, float]) -> int:
    """
    Compute a difficulty score from normalized component values and weights.

    Args:
        components: Mapping of component name to value in [0.0, 1.0].
        weights: Mapping of component name to weight. Must sum to 1.0 (within 1e-9).

    Returns:
        Integer difficulty score in [1, 100].

    Raises:
        AssertionError: If weights do not sum to 1.0 within tolerance 1e-9.
        ValueError: If any component value is outside [0.0, 1.0].
    """
    assert abs(sum(weights.values()) - 1.0) < 1e-9, "weights must sum to 1.0"

    for name, value in components.items():
        if value < 0.0 or value > 1.0:
            raise ValueError(
                f"Component '{name}' has value {value!r} outside [0.0, 1.0]"
            )

    raw = sum(weights[k] * components[k] for k in components)
    return max(1, min(100, round(raw * 10)))


def renormalize(weights: dict[str, float], missing: set[str]) -> dict[str, float]:
    """
    Renormalize weights after removing missing components.

    Filters out any key in *missing* from *weights*, then scales the remaining
    weights so they sum to 1.0.

    Args:
        weights: Original weight mapping (should sum to 1.0).
        missing: Set of component names that are unavailable and should be dropped.

    Returns:
        New dict of renormalized weights that sum to 1.0.

    Raises:
        ValueError: If all weights are missing (nothing left to renormalize).
    """
    active = {k: v for k, v in weights.items() if k not in missing}
    if not active:
        raise ValueError(
            "All weight components are missing; cannot renormalize an empty weight set."
        )
    total = sum(active.values())
    return {k: v / total for k, v in active.items()}


@runtime_checkable
class DifficultyScorerProtocol(Protocol):
    """
    Protocol for difficulty scorers.

    Any class implementing score() and audit_metadata() satisfies this protocol.
    """

    def score(
        self,
        components: dict[str, float],
        weights: dict[str, float],
    ) -> int:
        """
        Compute the difficulty score.

        Args:
            components: Normalized component values in [0.0, 1.0].
            weights: Component weights summing to 1.0.

        Returns:
            Integer difficulty score in [1, 100].
        """
        ...

    def audit_metadata(
        self,
        components: dict[str, float],
        weights: dict[str, float],
    ) -> dict:
        """
        Return metadata for storing in verification.metadata.

        Args:
            components: Normalized component values in [0.0, 1.0].
            weights: Component weights summing to 1.0.

        Returns:
            Dict with keys 'difficulty_components' and 'difficulty_weights'.
        """
        ...


class DifficultyScorer:
    """
    Concrete implementation of DifficultyScorerProtocol.

    Uses the module-level score() and renormalize() functions internally.
    """

    def score(
        self,
        components: dict[str, float],
        weights: dict[str, float],
    ) -> int:
        """
        Compute the difficulty score.

        Delegates to the module-level score() function.

        Args:
            components: Normalized component values in [0.0, 1.0].
            weights: Component weights summing to 1.0.

        Returns:
            Integer difficulty score in [1, 100].
        """
        return score(components, weights)

    def audit_metadata(
        self,
        components: dict[str, float],
        weights: dict[str, float],
    ) -> dict:
        """
        Return audit metadata for verification.metadata.

        Args:
            components: Normalized component values in [0.0, 1.0].
            weights: Component weights summing to 1.0.

        Returns:
            Dict with 'difficulty_components' and 'difficulty_weights' keys.
        """
        return {
            "difficulty_components": dict(components),
            "difficulty_weights": dict(weights),
        }
