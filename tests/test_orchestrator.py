"""Unit tests for the run_pipeline orchestrator.

Covers:
- Successful pipeline returns a Task
- Generator exception → returns None, logs exception
- Solver timeout → returns None, logs rejection
- Solver memory limit → returns None, logs rejection
- Solver runtime error → returns None, logs rejection
- Infeasible → returns None, logs rejection
- SandboxUnavailableError → re-raised
- Verifier mismatch → returns None, logs rejection
- Schema validation failure → returns None, logs rejection
- Task has correct generation_method in metadata
- recompute_difficulty=True recomputes after render_prompt
"""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

from axiombench.generators.base import BaseGenerator, InternalStructure
from axiombench.logging.structured_logger import StructuredLogger
from axiombench.orchestrator import run_pipeline
from axiombench.sandbox.docker_sandbox import SandboxUnavailableError
from axiombench.schema import Task
from axiombench.scoring.difficulty_scorer import DifficultyScorer
from axiombench.solvers.base import BaseSolver
from axiombench.verifiers.base import BaseVerifier


# ---------------------------------------------------------------------------
# Minimal concrete implementations for testing
# ---------------------------------------------------------------------------

from dataclasses import dataclass

@dataclass
class SimpleStructure(InternalStructure):
    value: int = 42


class SimpleGenerator(BaseGenerator):
    category = "logic"

    def generate_structure(self, **params) -> SimpleStructure:
        return SimpleStructure(value=params.get("value", 42))

    def render_prompt(self, structure: SimpleStructure) -> str:
        return "What is the answer?"

    def get_difficulty_inputs(self, structure: SimpleStructure) -> dict:
        return {
            "entity_count": 3,
            "constraint_count": 2,
            "valid_solution_count": 1,
            "max_possible_arrangements": 6,
        }


class SimpleSolver(BaseSolver):
    def solve(self, structure: InternalStructure):
        return [("A", "B", "C")]


class SimpleVerifier(BaseVerifier):
    def verify(self, structure: InternalStructure, solver_answer) -> bool:
        return True


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def make_logger(tmp_path) -> StructuredLogger:
    return StructuredLogger(run_timestamp="20240101T120000", log_dir=str(tmp_path / "logs"))


def make_scorer() -> DifficultyScorer:
    return DifficultyScorer()


# ---------------------------------------------------------------------------
# Successful pipeline
# ---------------------------------------------------------------------------

class TestRunPipelineSuccess:
    def test_returns_task_on_success(self, tmp_path):
        logger = make_logger(tmp_path)
        task = run_pipeline(
            generator=SimpleGenerator(),
            solver=SimpleSolver(),
            verifier=SimpleVerifier(),
            scorer=make_scorer(),
            logger=logger,
            params={},
        )
        logger.close()
        assert isinstance(task, Task)

    def test_task_has_correct_category(self, tmp_path):
        logger = make_logger(tmp_path)
        task = run_pipeline(
            generator=SimpleGenerator(),
            solver=SimpleSolver(),
            verifier=SimpleVerifier(),
            scorer=make_scorer(),
            logger=logger,
            params={},
        )
        logger.close()
        assert task.category == "logic"

    def test_task_has_generation_method_in_metadata(self, tmp_path):
        logger = make_logger(tmp_path)
        task = run_pipeline(
            generator=SimpleGenerator(),
            solver=SimpleSolver(),
            verifier=SimpleVerifier(),
            scorer=make_scorer(),
            logger=logger,
            params={},
            generation_method="adversarial",
        )
        logger.close()
        assert task.verification.metadata["generation_method"] == "adversarial"

    def test_task_has_standard_generation_method_by_default(self, tmp_path):
        logger = make_logger(tmp_path)
        task = run_pipeline(
            generator=SimpleGenerator(),
            solver=SimpleSolver(),
            verifier=SimpleVerifier(),
            scorer=make_scorer(),
            logger=logger,
            params={},
        )
        logger.close()
        assert task.verification.metadata["generation_method"] == "standard"

    def test_task_difficulty_in_valid_range(self, tmp_path):
        logger = make_logger(tmp_path)
        task = run_pipeline(
            generator=SimpleGenerator(),
            solver=SimpleSolver(),
            verifier=SimpleVerifier(),
            scorer=make_scorer(),
            logger=logger,
            params={},
        )
        logger.close()
        assert 1 <= task.difficulty <= 100


# ---------------------------------------------------------------------------
# Generator exception
# ---------------------------------------------------------------------------

class TestGeneratorException:
    def test_returns_none_on_generator_exception(self, tmp_path):
        class FailingGenerator(SimpleGenerator):
            def generate_structure(self, **params):
                raise RuntimeError("Generator failed")

        logger = make_logger(tmp_path)
        result = run_pipeline(
            generator=FailingGenerator(),
            solver=SimpleSolver(),
            verifier=SimpleVerifier(),
            scorer=make_scorer(),
            logger=logger,
            params={},
        )
        logger.close()
        assert result is None

    def test_logs_exception_on_generator_failure(self, tmp_path):
        class FailingGenerator(SimpleGenerator):
            def generate_structure(self, **params):
                raise RuntimeError("Generator failed")

        mock_logger = MagicMock()
        run_pipeline(
            generator=FailingGenerator(),
            solver=SimpleSolver(),
            verifier=SimpleVerifier(),
            scorer=make_scorer(),
            logger=mock_logger,
            params={},
        )
        mock_logger.log_exception.assert_called_once()


# ---------------------------------------------------------------------------
# Solver exceptions
# ---------------------------------------------------------------------------

class TestSolverExceptions:
    def test_returns_none_on_solver_timeout(self, tmp_path):
        from axiombench.solvers.coding_solver import SolverTimeoutError

        class TimeoutSolver(SimpleSolver):
            def solve(self, structure):
                raise SolverTimeoutError("CPU limit exceeded")

        mock_logger = MagicMock()
        result = run_pipeline(
            generator=SimpleGenerator(),
            solver=TimeoutSolver(),
            verifier=SimpleVerifier(),
            scorer=make_scorer(),
            logger=mock_logger,
            params={},
        )
        assert result is None
        mock_logger.log_rejection.assert_called_once()
        call_kwargs = mock_logger.log_rejection.call_args
        assert call_kwargs.kwargs.get("reason") == "solver_timeout" or (
            len(call_kwargs.args) > 1 and call_kwargs.args[1] == "solver_timeout"
        )

    def test_returns_none_on_solver_memory_error(self, tmp_path):
        from axiombench.solvers.coding_solver import SolverMemoryError

        class MemorySolver(SimpleSolver):
            def solve(self, structure):
                raise SolverMemoryError("Memory limit exceeded")

        mock_logger = MagicMock()
        result = run_pipeline(
            generator=SimpleGenerator(),
            solver=MemorySolver(),
            verifier=SimpleVerifier(),
            scorer=make_scorer(),
            logger=mock_logger,
            params={},
        )
        assert result is None
        mock_logger.log_rejection.assert_called_once()

    def test_returns_none_on_solver_runtime_error(self, tmp_path):
        from axiombench.solvers.coding_solver import SolverRuntimeError

        class RuntimeSolver(SimpleSolver):
            def solve(self, structure):
                raise SolverRuntimeError("Runtime error in code")

        mock_logger = MagicMock()
        result = run_pipeline(
            generator=SimpleGenerator(),
            solver=RuntimeSolver(),
            verifier=SimpleVerifier(),
            scorer=make_scorer(),
            logger=mock_logger,
            params={},
        )
        assert result is None
        mock_logger.log_rejection.assert_called_once()

    def test_returns_none_on_infeasible_error(self, tmp_path):
        from axiombench.solvers.constraint_solver import InfeasibleError

        class InfeasibleSolver(SimpleSolver):
            def solve(self, structure):
                raise InfeasibleError("Model is infeasible")

        mock_logger = MagicMock()
        result = run_pipeline(
            generator=SimpleGenerator(),
            solver=InfeasibleSolver(),
            verifier=SimpleVerifier(),
            scorer=make_scorer(),
            logger=mock_logger,
            params={},
        )
        assert result is None
        mock_logger.log_rejection.assert_called_once()

    def test_reraises_sandbox_unavailable_error(self, tmp_path):
        class UnavailableSolver(SimpleSolver):
            def solve(self, structure):
                raise SandboxUnavailableError("Docker not available")

        mock_logger = MagicMock()
        with pytest.raises(SandboxUnavailableError):
            run_pipeline(
                generator=SimpleGenerator(),
                solver=UnavailableSolver(),
                verifier=SimpleVerifier(),
                scorer=make_scorer(),
                logger=mock_logger,
                params={},
            )


# ---------------------------------------------------------------------------
# Verifier mismatch
# ---------------------------------------------------------------------------

class TestVerifierMismatch:
    def test_returns_none_on_verifier_mismatch(self, tmp_path):
        class FailingVerifier(SimpleVerifier):
            def verify(self, structure, solver_answer) -> bool:
                return False

        mock_logger = MagicMock()
        result = run_pipeline(
            generator=SimpleGenerator(),
            solver=SimpleSolver(),
            verifier=FailingVerifier(),
            scorer=make_scorer(),
            logger=mock_logger,
            params={},
        )
        assert result is None
        mock_logger.log_rejection.assert_called_once()
        call_kwargs = mock_logger.log_rejection.call_args
        reason = call_kwargs.kwargs.get("reason") or call_kwargs.args[1]
        assert reason == "verifier_mismatch"


# ---------------------------------------------------------------------------
# Schema validation failure
# ---------------------------------------------------------------------------

class TestSchemaValidationFailure:
    def test_returns_none_on_schema_failure(self, tmp_path):
        class LongPromptGenerator(SimpleGenerator):
            def render_prompt(self, structure):
                return "x" * 12001  # exceeds schema prompt limit

        mock_logger = MagicMock()
        result = run_pipeline(
            generator=LongPromptGenerator(),
            solver=SimpleSolver(),
            verifier=SimpleVerifier(),
            scorer=make_scorer(),
            logger=mock_logger,
            params={},
        )
        assert result is None
        mock_logger.log_rejection.assert_called_once()
        call_kwargs = mock_logger.log_rejection.call_args
        reason = call_kwargs.kwargs.get("reason") or call_kwargs.args[1]
        assert reason == "schema_validation_failure"


# ---------------------------------------------------------------------------
# recompute_difficulty
# ---------------------------------------------------------------------------

class TestRecomputeDifficulty:
    def test_recompute_difficulty_does_not_crash(self, tmp_path):
        logger = make_logger(tmp_path)
        task = run_pipeline(
            generator=SimpleGenerator(),
            solver=SimpleSolver(),
            verifier=SimpleVerifier(),
            scorer=make_scorer(),
            logger=logger,
            params={},
            recompute_difficulty=True,
        )
        logger.close()
        assert isinstance(task, Task)
        assert 1 <= task.difficulty <= 100
