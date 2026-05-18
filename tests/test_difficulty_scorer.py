"""
Unit tests for axiombench.scoring.difficulty_scorer.

Covers:
- score() clamping (min and max)
- score() weight validation
- score() component range validation
- score() formula correctness
- score() return type
- renormalize() with one missing key
- renormalize() with all keys missing
- renormalize() with no missing keys
- DifficultyScorer.audit_metadata() structure
- DifficultyScorerProtocol structural subtyping
"""

import math
import pytest

from axiombench.scoring.difficulty_scorer import (
    DifficultyScorer,
    DifficultyScorerProtocol,
    renormalize,
    score,
)


# ---------------------------------------------------------------------------
# score() — clamping
# ---------------------------------------------------------------------------


def test_score_all_zero_components_returns_1():
    """All components = 0.0 → raw = 0.0 → round(0.0 * 10) = 0 → clamped to 1."""
    components = {"a": 0.0, "b": 0.0}
    weights = {"a": 0.5, "b": 0.5}
    assert score(components, weights) == 1


def test_score_all_one_components_returns_10():
    """All components = 1.0 with equal weights → raw = 1.0 → round(10) = 10."""
    components = {"a": 1.0, "b": 1.0}
    weights = {"a": 0.5, "b": 0.5}
    assert score(components, weights) == 10


# ---------------------------------------------------------------------------
# score() — weight validation
# ---------------------------------------------------------------------------


def test_score_weights_not_summing_to_one_raises_assertion_error():
    """Weights that do not sum to 1.0 must raise AssertionError."""
    components = {"a": 0.5, "b": 0.5}
    weights = {"a": 0.4, "b": 0.4}  # sum = 0.8
    with pytest.raises(AssertionError):
        score(components, weights)


# ---------------------------------------------------------------------------
# score() — component range validation
# ---------------------------------------------------------------------------


def test_score_component_above_one_raises_value_error():
    """A component value > 1.0 must raise ValueError."""
    components = {"a": 1.1, "b": 0.5}
    weights = {"a": 0.5, "b": 0.5}
    with pytest.raises(ValueError):
        score(components, weights)


def test_score_component_below_zero_raises_value_error():
    """A component value < 0.0 must raise ValueError."""
    components = {"a": -0.1, "b": 0.5}
    weights = {"a": 0.5, "b": 0.5}
    with pytest.raises(ValueError):
        score(components, weights)


# ---------------------------------------------------------------------------
# score() — formula correctness
# ---------------------------------------------------------------------------


def test_score_formula_mixed_components():
    """
    components = {"a": 0.5, "b": 0.5}, weights = {"a": 0.4, "b": 0.6}
    raw = 0.4*0.5 + 0.6*0.5 = 0.2 + 0.3 = 0.5
    result = round(0.5 * 10) = round(5.0) = 5
    """
    components = {"a": 0.5, "b": 0.5}
    weights = {"a": 0.4, "b": 0.6}
    assert score(components, weights) == 5


def test_score_returns_integer():
    """score() must always return a Python int."""
    components = {"x": 0.3, "y": 0.7}
    weights = {"x": 0.6, "y": 0.4}
    result = score(components, weights)
    assert isinstance(result, int)


def test_score_always_in_range_1_to_100():
    """score() must always return a value in [1, 100]."""
    # Boundary: all zeros → 1
    assert score({"a": 0.0}, {"a": 1.0}) == 1
    # Boundary: all ones → 10 (not 100, because raw * 10 = 10 for components=1.0)
    assert score({"a": 1.0}, {"a": 1.0}) == 10
    # Verify the upper clamp: artificially construct a case where raw * 10 > 100
    # is impossible with components in [0,1] and weights summing to 1, so max is 10.
    # The clamp to 100 is a safety net; verify it doesn't exceed 100.
    result = score({"a": 1.0}, {"a": 1.0})
    assert 1 <= result <= 100


# ---------------------------------------------------------------------------
# renormalize()
# ---------------------------------------------------------------------------


def test_renormalize_one_missing_key():
    """Removing one key should renormalize remaining weights to sum to 1.0."""
    weights = {"a": 0.4, "b": 0.3, "c": 0.3}
    result = renormalize(weights, missing={"c"})
    assert set(result.keys()) == {"a", "b"}
    assert math.isclose(sum(result.values()), 1.0, abs_tol=1e-9)
    # Proportions should be preserved: a/(a+b) = 0.4/0.7, b/(a+b) = 0.3/0.7
    assert math.isclose(result["a"], 0.4 / 0.7, rel_tol=1e-9)
    assert math.isclose(result["b"], 0.3 / 0.7, rel_tol=1e-9)


def test_renormalize_all_keys_missing_raises_value_error():
    """Removing all keys must raise ValueError."""
    weights = {"a": 0.5, "b": 0.5}
    with pytest.raises(ValueError):
        renormalize(weights, missing={"a", "b"})


def test_renormalize_no_missing_keys_returns_weights_summing_to_one():
    """With no missing keys the result should be proportionally identical and sum to 1.0."""
    weights = {"a": 0.4, "b": 0.3, "c": 0.3}
    result = renormalize(weights, missing=set())
    assert set(result.keys()) == {"a", "b", "c"}
    assert math.isclose(sum(result.values()), 1.0, abs_tol=1e-9)
    # Values should be unchanged (already sum to 1.0)
    for k in weights:
        assert math.isclose(result[k], weights[k], rel_tol=1e-9)


# ---------------------------------------------------------------------------
# DifficultyScorer.audit_metadata()
# ---------------------------------------------------------------------------


def test_audit_metadata_contains_required_keys():
    """audit_metadata() must return a dict with 'difficulty_components' and 'difficulty_weights'."""
    scorer = DifficultyScorer()
    components = {"a": 0.5, "b": 0.5}
    weights = {"a": 0.4, "b": 0.6}
    metadata = scorer.audit_metadata(components, weights)
    assert "difficulty_components" in metadata
    assert "difficulty_weights" in metadata


def test_audit_metadata_values_match_inputs():
    """audit_metadata() values must equal the inputs passed in."""
    scorer = DifficultyScorer()
    components = {"x": 0.3, "y": 0.7}
    weights = {"x": 0.6, "y": 0.4}
    metadata = scorer.audit_metadata(components, weights)
    assert metadata["difficulty_components"] == components
    assert metadata["difficulty_weights"] == weights


# ---------------------------------------------------------------------------
# DifficultyScorerProtocol structural subtyping
# ---------------------------------------------------------------------------


def test_difficulty_scorer_satisfies_protocol():
    """DifficultyScorer must be recognized as an instance of DifficultyScorerProtocol."""
    scorer = DifficultyScorer()
    assert isinstance(scorer, DifficultyScorerProtocol)
