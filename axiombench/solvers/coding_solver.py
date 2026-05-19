"""Coding Solver for AxiomBench.

Executes the rendered code snippet inside a DockerSandbox and captures stdout
as the golden answer.

Custom exceptions:
    SolverTimeoutError  — raised when the sandbox CPU limit is exceeded
    SolverMemoryError   — raised when the sandbox memory limit is exceeded
    SolverRuntimeError  — raised when the code exits with a non-zero exit code
"""

from __future__ import annotations

from axiombench.generators.base import InternalStructure
from axiombench.generators.coding_generator import CodingStructure
from axiombench.sandbox.docker_sandbox import DockerSandbox, SandboxUnavailableError
from axiombench.solvers.base import BaseSolver


# ---------------------------------------------------------------------------
# Custom exceptions
# ---------------------------------------------------------------------------

class SolverTimeoutError(Exception):
    """Raised when the sandbox execution exceeds the CPU time limit."""


class SolverMemoryError(Exception):
    """Raised when the sandbox execution exceeds the memory limit."""


class SolverRuntimeError(Exception):
    """Raised when the code exits with a non-zero exit code (runtime exception)."""


# ---------------------------------------------------------------------------
# Solver
# ---------------------------------------------------------------------------

class CodingSolver(BaseSolver):
    """Executes a CodingStructure's rendered code in a DockerSandbox.

    Args:
        sandbox: A DockerSandbox instance (injected for testability).
    """

    def __init__(self, sandbox: DockerSandbox) -> None:
        self._sandbox = sandbox

    def solve(self, structure: InternalStructure) -> str:
        """Execute the rendered code and return stdout as the golden answer.

        Args:
            structure: A CodingStructure whose ``rendered_code`` field contains
                the Python code to execute.

        Returns:
            The stdout output of the execution as a string.

        Raises:
            SolverTimeoutError: If the sandbox CPU limit is exceeded.
            SolverMemoryError: If the sandbox memory limit is exceeded.
            SolverRuntimeError: If the code exits with a non-zero exit code.
            SandboxUnavailableError: If Docker is not available (re-raised as-is).
            TypeError: If ``structure`` is not a CodingStructure.
        """
        if not isinstance(structure, CodingStructure):
            raise TypeError(f"Expected CodingStructure, got {type(structure).__name__}")

        # SandboxUnavailableError is intentionally not caught — it propagates up.
        lang = getattr(structure, "language", "python")
        code = structure.reference_code or structure.rendered_code
        if lang == "python":
            result = self._sandbox.execute(code)
        else:
            result = self._sandbox.execute(code, language=lang)

        if result.limit_exceeded == "cpu":
            raise SolverTimeoutError(
                f"Sandbox CPU limit exceeded while executing code:\n{structure.reference_code}"
            )

        if result.limit_exceeded == "memory":
            raise SolverMemoryError(
                f"Sandbox memory limit exceeded while executing code:\n{structure.reference_code}"
            )

        if result.exit_code != 0:
            raise SolverRuntimeError(result.stderr)

        return result.stdout
