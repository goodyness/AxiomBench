"""Unit tests for DockerSandbox and SandboxResult (mock-based, no real Docker)."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import docker.errors
import pytest

from axiombench.sandbox.docker_sandbox import DockerSandbox, SandboxResult


# ---------------------------------------------------------------------------
# SandboxResult tests
# ---------------------------------------------------------------------------


class TestSandboxResult:
    def test_instantiation_with_all_fields(self):
        result = SandboxResult(stdout="hello", stderr="", exit_code=0, limit_exceeded=None)
        assert result.stdout == "hello"
        assert result.stderr == ""
        assert result.exit_code == 0
        assert result.limit_exceeded is None

    def test_limit_exceeded_none(self):
        result = SandboxResult(stdout="", stderr="", exit_code=0, limit_exceeded=None)
        assert result.limit_exceeded is None

    def test_limit_exceeded_cpu(self):
        result = SandboxResult(stdout="", stderr="", exit_code=1, limit_exceeded="cpu")
        assert result.limit_exceeded == "cpu"

    def test_limit_exceeded_memory(self):
        result = SandboxResult(stdout="", stderr="", exit_code=1, limit_exceeded="memory")
        assert result.limit_exceeded == "memory"


# ---------------------------------------------------------------------------
# DockerSandbox.is_available tests
# ---------------------------------------------------------------------------


class TestIsAvailable:
    def test_returns_true_when_docker_available_and_ping_succeeds(self):
        mock_client = MagicMock()
        mock_client.ping.return_value = True

        with patch("docker.from_env", return_value=mock_client):
            sandbox = DockerSandbox()

        assert sandbox.is_available() is True
        mock_client.ping.assert_called_once()

    def test_returns_false_when_docker_from_env_raises_docker_exception(self):
        with patch("docker.from_env", side_effect=docker.errors.DockerException("no docker")):
            sandbox = DockerSandbox()

        assert sandbox.is_available() is False

    def test_returns_false_when_docker_from_env_raises_generic_exception(self):
        with patch("docker.from_env", side_effect=OSError("socket error")):
            sandbox = DockerSandbox()

        assert sandbox.is_available() is False

    def test_returns_false_when_ping_raises_exception(self):
        mock_client = MagicMock()
        mock_client.ping.side_effect = Exception("connection lost")

        with patch("docker.from_env", return_value=mock_client):
            sandbox = DockerSandbox()

        assert sandbox.is_available() is False


# ---------------------------------------------------------------------------
# DockerSandbox.build_image tests
# ---------------------------------------------------------------------------


class TestBuildImage:
    def test_calls_images_build_with_correct_tag(self):
        mock_client = MagicMock()

        with patch("docker.from_env", return_value=mock_client):
            sandbox = DockerSandbox()

        sandbox.build_image()

        mock_client.images.build.assert_called_once()
        call_kwargs = mock_client.images.build.call_args
        assert call_kwargs.kwargs.get("tag") == DockerSandbox.IMAGE_NAME or (
            len(call_kwargs.args) > 1 and call_kwargs.args[1] == DockerSandbox.IMAGE_NAME
        )

    def test_calls_images_build_with_rm_true(self):
        mock_client = MagicMock()

        with patch("docker.from_env", return_value=mock_client):
            sandbox = DockerSandbox()

        sandbox.build_image()

        call_kwargs = mock_client.images.build.call_args
        assert call_kwargs.kwargs.get("rm") is True

    def test_raises_runtime_error_when_build_raises_build_error(self):
        mock_client = MagicMock()
        # BuildError requires a reason and a build_log iterable
        build_error = docker.errors.BuildError(reason="build failed", build_log=iter([]))
        mock_client.images.build.side_effect = build_error

        with patch("docker.from_env", return_value=mock_client):
            sandbox = DockerSandbox()

        with pytest.raises(RuntimeError, match="Failed to build sandbox image"):
            sandbox.build_image()

    def test_raises_runtime_error_when_build_raises_generic_exception(self):
        mock_client = MagicMock()
        mock_client.images.build.side_effect = Exception("unexpected error")

        with patch("docker.from_env", return_value=mock_client):
            sandbox = DockerSandbox()

        with pytest.raises(RuntimeError, match="Failed to build sandbox image"):
            sandbox.build_image()


# ---------------------------------------------------------------------------
# DockerSandbox.execute tests
# ---------------------------------------------------------------------------


class TestExecute:
    def test_execute_returns_sandbox_result(self):
        """execute() returns a SandboxResult (implemented in task 8.2)."""
        mock_client = MagicMock()
        container = MagicMock()
        container.wait.return_value = {"StatusCode": 0}
        container.logs.side_effect = lambda stdout=False, stderr=False: (
            b"hello\n" if stdout else b""
        )
        container.attrs = {"State": {"OOMKilled": False}}
        mock_client.containers.run.return_value = container

        with patch("docker.from_env", return_value=mock_client):
            sandbox = DockerSandbox()

        result = sandbox.execute("print('hello')")
        assert isinstance(result, SandboxResult)
        assert result.stdout == "hello\n"
        assert result.exit_code == 0
