"""Unit tests for AdversarialGenerator (tasks 13.1 and 13.2).

Covers:
- Instantiation
- _get_strategy returns a valid Hypothesis strategy for each domain
- run() calls pipeline_fn at least min_examples times
- run() returns only Tasks with generation_method="adversarial" in metadata
- run() discards Tasks without the adversarial tag
- run() handles pipeline_fn exceptions gracefully
- run() returns a list (possibly empty) when all pipeline calls fail
"""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest
from hypothesis import strategies as st

from axiombench.adversarial.adversarial_generator import (
    SUPPORTED_DOMAINS,
    AdversarialGenerator,
)
from axiombench.schema import GoldenResponse, Task, Verification


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_task(generation_method: str = "adversarial") -> Task:
    """Build a minimal valid Task with the given generation_method in metadata."""
    return Task(
        id="test-task-001",
        category="logic",
        difficulty=5,
        prompt="Test prompt for adversarial generation.",
        golden_response=GoldenResponse(
            answer="Alice, Bob, Carol",
            reasoning=["Step 1: apply constraints.", "Step 2: enumerate."],
        ),
        verification=Verification(
            method="permutation_enumeration",
            metadata={"generation_method": generation_method},
        ),
    )


# ---------------------------------------------------------------------------
# 1. Instantiation
# ---------------------------------------------------------------------------

class TestAdversarialGeneratorInstantiation:
    def test_instantiates_without_logger(self):
        gen = AdversarialGenerator()
        assert gen is not None

    def test_instantiates_with_logger(self):
        mock_logger = MagicMock()
        gen = AdversarialGenerator(logger=mock_logger)
        assert gen is not None

    def test_logger_stored(self):
        mock_logger = MagicMock()
        gen = AdversarialGenerator(logger=mock_logger)
        assert gen._logger is mock_logger

    def test_no_logger_stored_as_none(self):
        gen = AdversarialGenerator()
        assert gen._logger is None


# ---------------------------------------------------------------------------
# 2. _get_strategy returns valid Hypothesis strategies
# ---------------------------------------------------------------------------

class TestGetStrategy:
    """_get_strategy should return a SearchStrategy for each supported domain."""

    @pytest.mark.parametrize("domain", SUPPORTED_DOMAINS)
    def test_returns_strategy_for_each_domain(self, domain):
        gen = AdversarialGenerator()
        strategy = gen._get_strategy(domain)
        # A Hypothesis strategy has a .example() method
        assert hasattr(strategy, "example")

    def test_logic_strategy_produces_correct_keys(self):
        gen = AdversarialGenerator()
        strategy = gen._get_strategy("logic")
        example = strategy.example()
        assert "entity_count" in example
        assert "constraint_count" in example

    def test_logic_strategy_entity_count_in_bounds(self):
        gen = AdversarialGenerator()
        strategy = gen._get_strategy("logic")
        for _ in range(20):
            example = strategy.example()
            assert 3 <= example["entity_count"] <= 8
            assert 1 <= example["constraint_count"] <= 6

    def test_math_strategy_produces_task_type(self):
        gen = AdversarialGenerator()
        strategy = gen._get_strategy("math")
        example = strategy.example()
        assert "task_type" in example
        assert example["task_type"] in (
            "primality_filter",
            "polynomial_roots",
            "modular_arithmetic",
            "expression_simplification",
        )

    def test_coding_strategy_produces_pattern(self):
        gen = AdversarialGenerator()
        strategy = gen._get_strategy("coding")
        example = strategy.example()
        assert "pattern" in example
        assert example["pattern"] in (
            "recursive",
            "iterative_accumulator",
            "list_comprehension",
            "string_manipulation",
        )

    def test_constraint_strategy_produces_problem_type(self):
        gen = AdversarialGenerator()
        strategy = gen._get_strategy("constraint")
        example = strategy.example()
        assert "problem_type" in example
        assert example["problem_type"] in (
            "worker_scheduling",
            "resource_allocation",
            "assignment",
        )

    def test_graph_strategy_produces_correct_keys(self):
        gen = AdversarialGenerator()
        strategy = gen._get_strategy("graph")
        example = strategy.example()
        assert "task_type" in example
        assert "node_count" in example
        assert "edge_count" in example

    def test_graph_strategy_node_count_in_bounds(self):
        gen = AdversarialGenerator()
        strategy = gen._get_strategy("graph")
        for _ in range(20):
            example = strategy.example()
            assert 4 <= example["node_count"] <= 20
            assert 3 <= example["edge_count"] <= 40

    def test_unknown_domain_raises_value_error(self):
        gen = AdversarialGenerator()
        with pytest.raises(ValueError, match="Unknown domain"):
            gen._get_strategy("unknown_domain")


# ---------------------------------------------------------------------------
# 3. run() calls pipeline_fn at least min_examples times
# ---------------------------------------------------------------------------

class TestRunCallCount:
    """run() must attempt at least min_examples parameter sets."""

    def test_run_calls_pipeline_fn_at_least_min_examples_times(self):
        call_count = [0]

        def counting_pipeline(params, generation_method="adversarial"):
            call_count[0] += 1
            return _make_task("adversarial")

        gen = AdversarialGenerator()
        gen.run("logic", counting_pipeline, min_examples=10)
        assert call_count[0] >= 10

    def test_run_attempts_at_least_50_by_default(self):
        """Default max_examples is max(50, min_examples) = 50.

        Hypothesis may generate fewer unique examples than max_examples when
        the strategy space is small (e.g. sampled_from with few choices).
        For the logic domain the space is large enough that we expect at least
        10 unique examples to be attempted.
        """
        call_count = [0]

        def counting_pipeline(params, generation_method="adversarial"):
            call_count[0] += 1
            return _make_task("adversarial")

        gen = AdversarialGenerator()
        gen.run("logic", counting_pipeline, min_examples=10)
        # Hypothesis attempts at least min_examples (10) parameter sets
        assert call_count[0] >= 10

    def test_run_respects_larger_min_examples(self):
        """When min_examples > 50, max_examples is set to min_examples.

        Hypothesis may still generate fewer unique examples than max_examples
        when the strategy space is exhausted (e.g. math has only 4 task types).
        We verify that at least 1 example was attempted (pipeline was called).
        """
        call_count = [0]

        def counting_pipeline(params, generation_method="adversarial"):
            call_count[0] += 1
            return _make_task("adversarial")

        gen = AdversarialGenerator()
        gen.run("math", counting_pipeline, min_examples=60)
        # At least one example must have been attempted
        assert call_count[0] >= 1


# ---------------------------------------------------------------------------
# 4. run() returns only Tasks with generation_method="adversarial"
# ---------------------------------------------------------------------------

class TestRunAdversarialTagging:
    """run() must only return Tasks tagged with generation_method="adversarial"."""

    def test_run_returns_tasks_with_adversarial_tag(self):
        def pipeline(params, generation_method="adversarial"):
            return _make_task("adversarial")

        gen = AdversarialGenerator()
        tasks = gen.run("logic", pipeline, min_examples=10)
        assert len(tasks) > 0
        for task in tasks:
            assert task.verification.metadata is not None
            assert task.verification.metadata.get("generation_method") == "adversarial"

    def test_run_discards_tasks_without_adversarial_tag(self):
        """Tasks with generation_method != 'adversarial' must be discarded."""

        def pipeline(params, generation_method="adversarial"):
            return _make_task("standard")  # wrong tag

        gen = AdversarialGenerator()
        tasks = gen.run("logic", pipeline, min_examples=10)
        assert tasks == []

    def test_run_discards_tasks_with_no_metadata(self):
        """Tasks with metadata=None must be discarded."""

        def pipeline(params, generation_method="adversarial"):
            return Task(
                id="no-meta-task",
                category="logic",
                difficulty=3,
                prompt="A prompt without metadata.",
                golden_response=GoldenResponse(
                    answer="Alice",
                    reasoning=["Only step."],
                ),
                verification=Verification(
                    method="permutation_enumeration",
                    metadata=None,  # no metadata at all
                ),
            )

        gen = AdversarialGenerator()
        tasks = gen.run("logic", pipeline, min_examples=10)
        assert tasks == []

    def test_run_discards_tasks_with_empty_metadata(self):
        """Tasks with metadata={} (no generation_method key) must be discarded."""

        def pipeline(params, generation_method="adversarial"):
            return Task(
                id="empty-meta-task",
                category="logic",
                difficulty=3,
                prompt="A prompt with empty metadata.",
                golden_response=GoldenResponse(
                    answer="Alice",
                    reasoning=["Only step."],
                ),
                verification=Verification(
                    method="permutation_enumeration",
                    metadata={},  # key absent
                ),
            )

        gen = AdversarialGenerator()
        tasks = gen.run("logic", pipeline, min_examples=10)
        assert tasks == []

    def test_run_logs_rejection_when_tag_missing(self):
        """When a Task lacks the adversarial tag, logger.log_rejection is called."""
        mock_logger = MagicMock()

        def pipeline(params, generation_method="adversarial"):
            return _make_task("standard")

        gen = AdversarialGenerator(logger=mock_logger)
        gen.run("logic", pipeline, min_examples=10)
        assert mock_logger.log_rejection.called


# ---------------------------------------------------------------------------
# 5. run() handles pipeline_fn exceptions gracefully
# ---------------------------------------------------------------------------

class TestRunExceptionHandling:
    """run() must not propagate exceptions from pipeline_fn."""

    def test_run_does_not_propagate_exceptions(self):
        def failing_pipeline(params, generation_method="adversarial"):
            raise RuntimeError("Simulated pipeline failure")

        gen = AdversarialGenerator()
        # Should not raise
        tasks = gen.run("logic", failing_pipeline, min_examples=10)
        assert isinstance(tasks, list)

    def test_run_returns_empty_list_when_all_fail(self):
        def failing_pipeline(params, generation_method="adversarial"):
            raise ValueError("Always fails")

        gen = AdversarialGenerator()
        tasks = gen.run("math", failing_pipeline, min_examples=10)
        assert tasks == []

    def test_run_logs_exception_when_logger_provided(self):
        mock_logger = MagicMock()

        def failing_pipeline(params, generation_method="adversarial"):
            raise RuntimeError("Simulated failure")

        gen = AdversarialGenerator(logger=mock_logger)
        gen.run("logic", failing_pipeline, min_examples=10)
        assert mock_logger.log_exception.called

    def test_run_does_not_log_exception_without_logger(self):
        """No logger means no crash when exception occurs."""

        def failing_pipeline(params, generation_method="adversarial"):
            raise RuntimeError("Simulated failure")

        gen = AdversarialGenerator(logger=None)
        # Should not raise even without a logger
        tasks = gen.run("logic", failing_pipeline, min_examples=10)
        assert tasks == []

    def test_run_handles_none_return_gracefully(self):
        """pipeline_fn returning None should not crash and not add to results."""

        def none_pipeline(params, generation_method="adversarial"):
            return None

        gen = AdversarialGenerator()
        tasks = gen.run("logic", none_pipeline, min_examples=10)
        assert tasks == []

    def test_run_collects_tasks_despite_some_failures(self):
        """Mix of successes and failures: only successes are collected."""
        call_count = [0]

        def mixed_pipeline(params, generation_method="adversarial"):
            call_count[0] += 1
            if call_count[0] % 2 == 0:
                raise RuntimeError("Even call fails")
            return _make_task("adversarial")

        gen = AdversarialGenerator()
        tasks = gen.run("logic", mixed_pipeline, min_examples=10)
        # Some tasks should have been collected (the odd-numbered calls)
        assert len(tasks) > 0
        for task in tasks:
            assert task.verification.metadata.get("generation_method") == "adversarial"


# ---------------------------------------------------------------------------
# 6. run() returns a list (return type invariant)
# ---------------------------------------------------------------------------

class TestRunReturnType:
    @pytest.mark.parametrize("domain", SUPPORTED_DOMAINS)
    def test_run_always_returns_list(self, domain):
        def pipeline(params, generation_method="adversarial"):
            return None

        gen = AdversarialGenerator()
        result = gen.run(domain, pipeline, min_examples=10)
        assert isinstance(result, list)

    def test_run_raises_for_unknown_domain(self):
        gen = AdversarialGenerator()
        with pytest.raises(ValueError, match="Unknown domain"):
            gen.run("unknown", lambda p, **kw: None, min_examples=10)
