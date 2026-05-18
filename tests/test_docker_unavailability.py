"""Unit tests for Docker unavailability handling (task 8.3).

Tests cover:
- SandboxUnavailableError is a subclass of Exception
- check_availability() returns True when Docker is available
- check_availability() raises SandboxUnavailableError when is_available() returns False
- execute() raises SandboxUnavailableError when self._client is None
- execute() raises SandboxUnavailableError when containers.run raises DockerException

Requirements: 11.5, 11.6
"""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import docker.errors
import pytest

from axiombench.sandbox.docker_sandbox import DockerSandbox, SandboxUnavailableError


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_sandbox_with_client() -> tuple[DockerSandbox, MagicMock]:
    """Return a DockerSandbox backed by a mock Docker client."""
    mock_client = MagicMock()
    with patch("docker.from_env", return_value=mock_client):
        sandbox = DockerSandbox()
    return sandbox, mock_client


def _make_sandbox_no_client() -> DockerSandbox:
    """Return a DockerSandbox where Docker was unavailable at construction time."""
    with patch("docker.from_env", side_effect=Exception("Docker not running")):
        sandbox = DockerSandbox()
    return sandbox


# ---------------------------------------------------------------------------
# SandboxUnavailableError class
# ---------------------------------------------------------------------------


class TestSandboxUnavailableError:
    def test_is_subclass_of_exception(self):
        assert issubclass(SandboxUnavailableError, Exception)

    def test_can_be_raised_and_caught_as_exception(self):
        with pytest.raises(Exception):
            raise SandboxUnavailableError("Docker is not available")

    def test_message_is_preserved(self):
        with pytest.raises(SandboxUnavailableError, match="Docker is not available"):
            raise SandboxUnavailableError("Docker is not available")


# ---------------------------------------------------------------------------
# check_availability
# ---------------------------------------------------------------------------


class TestCheckAvailability:
    def test_returns_true_when_docker_is_available(self):
        sandbox, mock_client = _make_sandbox_with_client()
        mock_client.ping.return_value = True

        result = sandbox.check_availability()

        assert result is True

    def test_raises_sandbox_unavailable_error_when_is_available_returns_false(self):
        sandbox, mock_client = _make_sandbox_with_client()
        mock_client.ping.side_effect = Exception("connection refused")

        with pytest.raises(SandboxUnavailableError):
            sandbox.check_availability()

    def test_raises_sandbox_unavailable_error_when_client_is_none(self):
        sandbox = _make_sandbox_no_client()

        with pytest.raises(SandboxUnavailableError):
            sandbox.check_availability()

    def test_error_message_mentions_docker(self):
        sandbox = _make_sandbox_no_client()

        with pytest.raises(SandboxUnavailableError, match="Docker"):
            sandbox.check_availability()


# ---------------------------------------------------------------------------
# execute — SandboxUnavailableError when _client is None
# ---------------------------------------------------------------------------


class TestExecuteClientNone:
    def test_raises_sandbox_unavailable_error_when_client_is_none(self):
        sandbox = _make_sandbox_no_client()

        with pytest.raises(SandboxUnavailableError):
            sandbox.execute("print('hello')")

    def test_raises_sandbox_unavailable_error_not_generic_exception(self):
        sandbox = _make_sandbox_no_client()

        # Must be specifically SandboxUnavailableError, not just any Exception
        with pytest.raises(SandboxUnavailableError):
            sandbox.execute("print('hello')")

    def test_client_is_none_after_failed_docker_init(self):
        sandbox = _make_sandbox_no_client()

        assert sandbox._client is None


# ---------------------------------------------------------------------------
# execute — SandboxUnavailableError when containers.run raises DockerException
# ---------------------------------------------------------------------------


class TestExecuteDockerExceptionMidRun:
    def test_raises_sandbox_unavailable_error_when_containers_run_raises_docker_exception(self):
        sandbox, mock_client = _make_sandbox_with_client()
        mock_client.containers.run.side_effect = docker.errors.DockerException(
            "Docker daemon stopped"
        )

        with pytest.raises(SandboxUnavailableError):
            sandbox.execute("print('hello')")

    def test_original_docker_exception_is_chained(self):
        sandbox, mock_client = _make_sandbox_with_client()
        original_exc = docker.errors.DockerException("daemon gone")
        mock_client.containers.run.side_effect = original_exc

        with pytest.raises(SandboxUnavailableError) as exc_info:
            sandbox.execute("print('hello')")

        assert exc_info.value.__cause__ is original_exc

    def test_raises_sandbox_unavailable_error_when_containers_run_raises_api_error(self):
        """APIError is a subclass of DockerException and should also trigger the error."""
        sandbox, mock_client = _make_sandbox_with_client()
        mock_client.containers.run.side_effect = docker.errors.APIError("API failure")

        with pytest.raises(SandboxUnavailableError):
            sandbox.execute("print('hello')")
