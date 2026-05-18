"""Unit tests for DockerSandbox.execute (mock-based, no real Docker)."""

from __future__ import annotations

from unittest.mock import MagicMock, call, patch

import docker.errors
import pytest

from axiombench.sandbox.docker_sandbox import DockerSandbox, SandboxResult


def _make_sandbox() -> tuple[DockerSandbox, MagicMock]:
    """Return a DockerSandbox instance backed by a mock Docker client."""
    mock_client = MagicMock()
    with patch("docker.from_env", return_value=mock_client):
        sandbox = DockerSandbox()
    return sandbox, mock_client


def _make_container(
    stdout_bytes: bytes = b"",
    stderr_bytes: bytes = b"",
    exit_code: int = 0,
    oom_killed: bool = False,
) -> MagicMock:
    """Build a mock container that behaves like a real Docker container."""
    container = MagicMock()
    container.wait.return_value = {"StatusCode": exit_code}
    container.logs.side_effect = lambda stdout=False, stderr=False: (
        stdout_bytes if stdout else stderr_bytes
    )
    container.attrs = {"State": {"OOMKilled": oom_killed}}
    # reload() updates attrs in place — keep the same dict so OOMKilled is visible
    container.reload.return_value = None
    return container


# ---------------------------------------------------------------------------
# Successful execution
# ---------------------------------------------------------------------------


class TestExecuteSuccess:
    def test_returns_sandbox_result_with_correct_stdout(self):
        sandbox, mock_client = _make_sandbox()
        container = _make_container(stdout_bytes=b"hello world\n")
        mock_client.containers.run.return_value = container

        result = sandbox.execute("print('hello world')")

        assert isinstance(result, SandboxResult)
        assert result.stdout == "hello world\n"

    def test_returns_exit_code_zero_for_successful_execution(self):
        sandbox, mock_client = _make_sandbox()
        container = _make_container(stdout_bytes=b"42\n", exit_code=0)
        mock_client.containers.run.return_value = container

        result = sandbox.execute("print(42)")

        assert result.exit_code == 0

    def test_limit_exceeded_is_none_for_normal_execution(self):
        sandbox, mock_client = _make_sandbox()
        container = _make_container(stdout_bytes=b"ok\n", exit_code=0)
        mock_client.containers.run.return_value = container

        result = sandbox.execute("print('ok')")

        assert result.limit_exceeded is None

    def test_stderr_is_captured(self):
        sandbox, mock_client = _make_sandbox()
        container = _make_container(
            stdout_bytes=b"",
            stderr_bytes=b"some warning\n",
            exit_code=0,
        )
        mock_client.containers.run.return_value = container

        result = sandbox.execute("import sys; print('warning', file=sys.stderr)")

        assert result.stderr == "some warning\n"


# ---------------------------------------------------------------------------
# CPU limit (timeout)
# ---------------------------------------------------------------------------


class TestExecuteCpuLimit:
    def test_returns_limit_exceeded_cpu_when_wait_times_out(self):
        sandbox, mock_client = _make_sandbox()
        container = MagicMock()
        container.wait.side_effect = Exception("timed out")
        mock_client.containers.run.return_value = container

        result = sandbox.execute("while True: pass")

        assert result.limit_exceeded == "cpu"
        assert result.exit_code == -1
        assert result.stdout == ""
        assert result.stderr == ""

    def test_kills_container_on_timeout(self):
        sandbox, mock_client = _make_sandbox()
        container = MagicMock()
        container.wait.side_effect = Exception("timed out")
        mock_client.containers.run.return_value = container

        sandbox.execute("while True: pass")

        container.kill.assert_called_once()


# ---------------------------------------------------------------------------
# Memory limit (OOM killed)
# ---------------------------------------------------------------------------


class TestExecuteMemoryLimit:
    def test_returns_limit_exceeded_memory_when_oom_killed(self):
        sandbox, mock_client = _make_sandbox()
        container = _make_container(exit_code=137, oom_killed=True)
        mock_client.containers.run.return_value = container

        result = sandbox.execute("x = bytearray(10**9)")

        assert result.limit_exceeded == "memory"

    def test_returns_limit_exceeded_memory_on_api_error(self):
        """APIError from containers.run now raises SandboxUnavailableError (task 8.3).

        Previously this returned a memory-limit SandboxResult, but per requirement 11.6
        any DockerException (including APIError) during containers.run signals Docker
        unavailability and raises SandboxUnavailableError instead.
        """
        from axiombench.sandbox.docker_sandbox import SandboxUnavailableError

        sandbox, mock_client = _make_sandbox()
        mock_client.containers.run.side_effect = docker.errors.APIError("OOM")

        with pytest.raises(SandboxUnavailableError):
            sandbox.execute("x = bytearray(10**9)")


# ---------------------------------------------------------------------------
# Container cleanup
# ---------------------------------------------------------------------------


class TestExecuteContainerCleanup:
    def test_removes_container_after_successful_execution(self):
        sandbox, mock_client = _make_sandbox()
        container = _make_container(stdout_bytes=b"done\n", exit_code=0)
        mock_client.containers.run.return_value = container

        sandbox.execute("print('done')")

        container.remove.assert_called_once_with(force=True)

    def test_removes_container_even_when_wait_raises_exception(self):
        sandbox, mock_client = _make_sandbox()
        container = MagicMock()
        container.wait.side_effect = Exception("timeout")
        mock_client.containers.run.return_value = container

        sandbox.execute("while True: pass")

        container.remove.assert_called_once_with(force=True)

    def test_does_not_raise_if_remove_fails(self):
        sandbox, mock_client = _make_sandbox()
        container = _make_container(stdout_bytes=b"ok\n", exit_code=0)
        container.remove.side_effect = Exception("already removed")
        mock_client.containers.run.return_value = container

        # Should not propagate the remove exception
        result = sandbox.execute("print('ok')")
        assert result.exit_code == 0


# ---------------------------------------------------------------------------
# Output truncation
# ---------------------------------------------------------------------------


class TestExecuteOutputTruncation:
    def test_stdout_is_truncated_to_output_truncate_bytes(self):
        sandbox, mock_client = _make_sandbox()
        # Generate output larger than OUTPUT_TRUNCATE_BYTES
        large_output = b"x" * (DockerSandbox.OUTPUT_TRUNCATE_BYTES + 1000)
        container = _make_container(stdout_bytes=large_output, exit_code=0)
        mock_client.containers.run.return_value = container

        result = sandbox.execute("print('x' * 600000)")

        assert len(result.stdout) == DockerSandbox.OUTPUT_TRUNCATE_BYTES

    def test_stdout_not_truncated_when_within_limit(self):
        sandbox, mock_client = _make_sandbox()
        small_output = b"hello\n"
        container = _make_container(stdout_bytes=small_output, exit_code=0)
        mock_client.containers.run.return_value = container

        result = sandbox.execute("print('hello')")

        assert result.stdout == "hello\n"
