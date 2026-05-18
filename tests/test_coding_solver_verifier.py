"""Unit tests for CodingSolver and CodingVerifier.

All tests use mock DockerSandbox instances — no real Docker required.

Covers:
- Solver returns stdout string for successful execution
- Solver raises SolverTimeoutError when limit_exceeded == "cpu"
- Solver raises SolverMemoryError when limit_exceeded == "memory"
- Solver raises SolverRuntimeError when exit_code != 0
- Solver re-raises SandboxUnavailableError
- Verifier returns True when second execution stdout matches solver_answer
- Verifier returns False when second execution stdout differs
- Verifier returns False when second execution fails (non-zero exit code)
- Verifier returns False when second execution raises an exception
"""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest

from axiombench.generators.coding_generator import CodingStructure
from axiombench.sandbox.docker_sandbox import SandboxResult, SandboxUnavailableError
from axiombench.solvers.coding_solver import (
    CodingSolver,
    SolverMemoryError,
    SolverRuntimeError,
    SolverTimeoutError,
)
from axiombench.verifiers.coding_verifier import CodingVerifier


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def make_structure(code: str = "print('hello')") -> CodingStructure:
    """Create a minimal CodingStructure with the given rendered_code."""
    s = CodingStructure(
        pattern="recursive",
        template_id="factorial_v1",
        params={"n": 5},
        rendered_code=code,
    )
    return s


def make_sandbox(
    stdout: str = "",
    stderr: str = "",
    exit_code: int = 0,
    limit_exceeded=None,
    side_effect=None,
) -> MagicMock:
    """Return a mock DockerSandbox whose execute() returns the given SandboxResult."""
    sandbox = MagicMock()
    if side_effect is not None:
        sandbox.execute.side_effect = side_effect
    else:
        sandbox.execute.return_value = SandboxResult(
            stdout=stdout,
            stderr=stderr,
            exit_code=exit_code,
            limit_exceeded=limit_exceeded,
        )
    return sandbox


# ---------------------------------------------------------------------------
# CodingSolver tests
# ---------------------------------------------------------------------------

class TestCodingSolverSuccess:
    """Solver returns stdout string for a successful execution."""

    def test_returns_stdout_string(self):
        sandbox = make_sandbox(stdout="120\n", exit_code=0)
        solver = CodingSolver(sandbox)
        structure = make_structure("print(120)")
        result = solver.solve(structure)
        assert result == "120\n"

    def test_returns_empty_stdout(self):
        sandbox = make_sandbox(stdout="", exit_code=0)
        solver = CodingSolver(sandbox)
        structure = make_structure("pass")
        result = solver.solve(structure)
        assert result == ""

    def test_sandbox_execute_called_with_rendered_code(self):
        sandbox = make_sandbox(stdout="42\n", exit_code=0)
        solver = CodingSolver(sandbox)
        code = "print(42)"
        structure = make_structure(code)
        solver.solve(structure)
        sandbox.execute.assert_called_once_with(code)


class TestCodingSolverTimeoutError:
    """Solver raises SolverTimeoutError when limit_exceeded == 'cpu'."""

    def test_raises_solver_timeout_error(self):
        sandbox = make_sandbox(stdout="", stderr="", exit_code=-1, limit_exceeded="cpu")
        solver = CodingSolver(sandbox)
        structure = make_structure("while True: pass")
        with pytest.raises(SolverTimeoutError):
            solver.solve(structure)

    def test_timeout_error_not_memory_error(self):
        sandbox = make_sandbox(stdout="", stderr="", exit_code=-1, limit_exceeded="cpu")
        solver = CodingSolver(sandbox)
        structure = make_structure("while True: pass")
        with pytest.raises(SolverTimeoutError):
            solver.solve(structure)
        # Ensure it is NOT a SolverMemoryError
        try:
            solver.solve(structure)
        except SolverTimeoutError:
            pass
        except SolverMemoryError:
            pytest.fail("Should have raised SolverTimeoutError, not SolverMemoryError")


class TestCodingSolverMemoryError:
    """Solver raises SolverMemoryError when limit_exceeded == 'memory'."""

    def test_raises_solver_memory_error(self):
        sandbox = make_sandbox(stdout="", stderr="", exit_code=-1, limit_exceeded="memory")
        solver = CodingSolver(sandbox)
        structure = make_structure("x = [0] * 10**9")
        with pytest.raises(SolverMemoryError):
            solver.solve(structure)

    def test_memory_error_not_timeout_error(self):
        sandbox = make_sandbox(stdout="", stderr="", exit_code=-1, limit_exceeded="memory")
        solver = CodingSolver(sandbox)
        structure = make_structure("x = [0] * 10**9")
        try:
            solver.solve(structure)
        except SolverMemoryError:
            pass
        except SolverTimeoutError:
            pytest.fail("Should have raised SolverMemoryError, not SolverTimeoutError")


class TestCodingSolverRuntimeError:
    """Solver raises SolverRuntimeError when exit_code != 0."""

    def test_raises_solver_runtime_error(self):
        stderr_msg = "Traceback (most recent call last):\n  ...\nZeroDivisionError: division by zero\n"
        sandbox = make_sandbox(stdout="", stderr=stderr_msg, exit_code=1)
        solver = CodingSolver(sandbox)
        structure = make_structure("print(1/0)")
        with pytest.raises(SolverRuntimeError):
            solver.solve(structure)

    def test_runtime_error_message_contains_stderr(self):
        stderr_msg = "NameError: name 'x' is not defined"
        sandbox = make_sandbox(stdout="", stderr=stderr_msg, exit_code=1)
        solver = CodingSolver(sandbox)
        structure = make_structure("print(x)")
        with pytest.raises(SolverRuntimeError) as exc_info:
            solver.solve(structure)
        assert stderr_msg in str(exc_info.value)

    def test_nonzero_exit_code_2(self):
        sandbox = make_sandbox(stdout="", stderr="SyntaxError", exit_code=2)
        solver = CodingSolver(sandbox)
        structure = make_structure("def f(: pass")
        with pytest.raises(SolverRuntimeError):
            solver.solve(structure)


class TestCodingSolverUnavailableError:
    """Solver re-raises SandboxUnavailableError."""

    def test_reraises_sandbox_unavailable_error(self):
        sandbox = make_sandbox(side_effect=SandboxUnavailableError("Docker not available"))
        solver = CodingSolver(sandbox)
        structure = make_structure("print('hello')")
        with pytest.raises(SandboxUnavailableError):
            solver.solve(structure)

    def test_unavailable_error_not_swallowed(self):
        """Ensure SandboxUnavailableError is not converted to another exception type."""
        sandbox = make_sandbox(side_effect=SandboxUnavailableError("mid-run failure"))
        solver = CodingSolver(sandbox)
        structure = make_structure("print('hello')")
        exc = None
        try:
            solver.solve(structure)
        except SandboxUnavailableError as e:
            exc = e
        except Exception as e:
            pytest.fail(f"Expected SandboxUnavailableError, got {type(e).__name__}: {e}")
        assert exc is not None


# ---------------------------------------------------------------------------
# CodingVerifier tests
# ---------------------------------------------------------------------------

class TestCodingVerifierTrue:
    """Verifier returns True when second execution stdout matches solver_answer."""

    def test_returns_true_on_exact_match(self):
        sandbox = make_sandbox(stdout="120\n", exit_code=0)
        verifier = CodingVerifier(sandbox)
        structure = make_structure("print(120)")
        assert verifier.verify(structure, "120\n") is True

    def test_returns_true_on_empty_stdout_match(self):
        sandbox = make_sandbox(stdout="", exit_code=0)
        verifier = CodingVerifier(sandbox)
        structure = make_structure("pass")
        assert verifier.verify(structure, "") is True

    def test_sandbox_execute_called_with_rendered_code(self):
        sandbox = make_sandbox(stdout="hello\n", exit_code=0)
        verifier = CodingVerifier(sandbox)
        code = "print('hello')"
        structure = make_structure(code)
        verifier.verify(structure, "hello\n")
        sandbox.execute.assert_called_once_with(code)


class TestCodingVerifierFalseDifferentStdout:
    """Verifier returns False when second execution stdout differs from solver_answer."""

    def test_returns_false_on_stdout_mismatch(self):
        sandbox = make_sandbox(stdout="different output\n", exit_code=0)
        verifier = CodingVerifier(sandbox)
        structure = make_structure("print('hello')")
        assert verifier.verify(structure, "hello\n") is False

    def test_returns_false_on_trailing_newline_difference(self):
        """Byte-for-byte comparison: 'hello\n' != 'hello'."""
        sandbox = make_sandbox(stdout="hello", exit_code=0)
        verifier = CodingVerifier(sandbox)
        structure = make_structure("print('hello')")
        assert verifier.verify(structure, "hello\n") is False

    def test_returns_false_on_empty_vs_nonempty(self):
        sandbox = make_sandbox(stdout="", exit_code=0)
        verifier = CodingVerifier(sandbox)
        structure = make_structure("print('hello')")
        assert verifier.verify(structure, "hello\n") is False


class TestCodingVerifierFalseNonZeroExitCode:
    """Verifier returns False when second execution fails (non-zero exit code)."""

    def test_returns_false_on_exit_code_1(self):
        sandbox = make_sandbox(stdout="", stderr="RuntimeError", exit_code=1)
        verifier = CodingVerifier(sandbox)
        structure = make_structure("raise RuntimeError()")
        assert verifier.verify(structure, "") is False

    def test_returns_false_on_exit_code_2(self):
        sandbox = make_sandbox(stdout="", stderr="SyntaxError", exit_code=2)
        verifier = CodingVerifier(sandbox)
        structure = make_structure("def f(: pass")
        assert verifier.verify(structure, "") is False

    def test_returns_false_on_cpu_limit_exceeded(self):
        sandbox = make_sandbox(stdout="", stderr="", exit_code=-1, limit_exceeded="cpu")
        verifier = CodingVerifier(sandbox)
        structure = make_structure("while True: pass")
        assert verifier.verify(structure, "") is False

    def test_returns_false_on_memory_limit_exceeded(self):
        sandbox = make_sandbox(stdout="", stderr="", exit_code=-1, limit_exceeded="memory")
        verifier = CodingVerifier(sandbox)
        structure = make_structure("x = [0] * 10**9")
        assert verifier.verify(structure, "") is False


class TestCodingVerifierFalseOnException:
    """Verifier returns False when second execution raises an exception."""

    def test_returns_false_on_sandbox_unavailable_error(self):
        sandbox = make_sandbox(side_effect=SandboxUnavailableError("Docker not available"))
        verifier = CodingVerifier(sandbox)
        structure = make_structure("print('hello')")
        assert verifier.verify(structure, "hello\n") is False

    def test_returns_false_on_generic_exception(self):
        sandbox = make_sandbox(side_effect=RuntimeError("unexpected error"))
        verifier = CodingVerifier(sandbox)
        structure = make_structure("print('hello')")
        assert verifier.verify(structure, "hello\n") is False

    def test_returns_false_on_os_error(self):
        sandbox = make_sandbox(side_effect=OSError("connection refused"))
        verifier = CodingVerifier(sandbox)
        structure = make_structure("print('hello')")
        assert verifier.verify(structure, "hello\n") is False
