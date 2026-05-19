"""Coding Verifier for AxiomBench.

Re-executes the rendered code snippet in a DockerSandbox a second time and
compares the stdout byte-for-byte with the solver's answer.

If the second execution fails for any reason (exception, non-zero exit code,
or any sandbox error), the verifier returns False rather than propagating the
error — the task will be discarded by the pipeline.
"""

from __future__ import annotations

from axiombench.generators.base import InternalStructure
from axiombench.generators.coding_generator import CodingStructure
from axiombench.sandbox.docker_sandbox import DockerSandbox
from axiombench.verifiers.base import BaseVerifier


class CodingVerifier(BaseVerifier):
    """Re-executes a CodingStructure's rendered code and compares stdout.

    Args:
        sandbox: A DockerSandbox instance (injected for testability).
    """

    def __init__(self, sandbox: DockerSandbox) -> None:
        self._sandbox = sandbox

    def verify(self, structure: InternalStructure, solver_answer: str) -> bool:
        """Re-execute the code and compare stdout with ``solver_answer``.

        Args:
            structure: A CodingStructure whose ``rendered_code`` field contains
                the Python code to execute.
            solver_answer: The stdout string returned by the CodingSolver.

        Returns:
            True if the second execution's stdout matches ``solver_answer``
            exactly (byte-for-byte). False in all other cases, including any
            execution failure.
        """
        if not isinstance(structure, CodingStructure):
            return False

        try:
            lang = getattr(structure, "language", "python")
            code = structure.reference_code or structure.rendered_code
            if lang == "python":
                result = self._sandbox.execute(code)
            else:
                result = self._sandbox.execute(code, language=lang)
        except Exception:
            # Any exception (SandboxUnavailableError, etc.) → verification fails
            return False

        # Non-zero exit code or resource limit → verification fails
        if result.exit_code != 0 or result.limit_exceeded is not None:
            return False

        return result.stdout == solver_answer
