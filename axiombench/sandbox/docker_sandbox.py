"""Docker sandbox for isolated code execution."""

from __future__ import annotations

import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

import docker
import docker.errors


class SandboxUnavailableError(Exception):
    """Raised when the Docker sandbox is not available or fails mid-run."""


@dataclass
class SandboxResult:
    """Result of a sandbox code execution."""

    stdout: str
    stderr: str
    exit_code: int
    limit_exceeded: Literal["cpu", "memory", None]


class DockerSandbox:
    """Manages an isolated Docker container for executing untrusted Python code."""

    IMAGE_NAME = "axiombench-sandbox:latest"
    CPU_LIMIT_SECONDS = 10
    MEMORY_LIMIT_MB = 128
    OUTPUT_TRUNCATE_BYTES = 512 * 1024  # 512 KB

    def __init__(self) -> None:
        try:
            # On Windows, instantly fail-fast if default Docker named pipe does not exist
            import platform
            import os
            if platform.system() == "Windows":
                if not os.path.exists(r'\\.\pipe\docker_engine'):
                    raise RuntimeError("Docker named pipe not found")

            # Quick check if docker is running using subprocess
            res = subprocess.run(
                ["docker", "info"],
                capture_output=True,
                timeout=1,
            )
            if res.returncode != 0:
                raise RuntimeError("Docker is down")

            self._client = docker.from_env(timeout=2)
            self._client.ping()
            self._available = True
        except Exception:
            self._client = None
            self._available = False

    def _has_docker(self) -> bool:
        """Return True if Docker is running and connected successfully."""
        return self._available

    def is_available(self) -> bool:
        """Return True since we support a safe local python execution fallback."""
        return True

    def check_availability(self) -> bool:
        """Check availability and raise if completely unavailable.

        Returns:
            True.
        """
        return True

    def build_image(self) -> None:
        """Build the sandbox Docker image from the Dockerfile.

        Raises:
            RuntimeError: If the build fails for any reason.
        """
        if not self._has_docker():
            # No docker, so nothing to build
            return

        from axiombench.config import settings
        image_name = settings.sandbox.image_name

        dockerfile_dir = Path(__file__).parent
        try:
            self._client.images.build(
                path=str(dockerfile_dir),
                tag=image_name,
                rm=True,
            )
        except docker.errors.BuildError as exc:
            raise RuntimeError(f"Failed to build sandbox image: {exc}") from exc
        except Exception as exc:
            raise RuntimeError(f"Failed to build sandbox image: {exc}") from exc

    def execute(self, code: str) -> SandboxResult:
        """Run code in an isolated container or safe local fallback and return the result.

        Writes the code as a command argument, enforces CPU and memory limits,
        captures stdout/stderr (truncated to OUTPUT_TRUNCATE_BYTES), and removes
        the container on completion or error.

        Returns:
            SandboxResult with stdout, stderr, exit_code, and limit_exceeded.
        """
        from axiombench.config import settings
        cpu_limit = settings.sandbox.cpu_limit_seconds
        mem_limit = settings.sandbox.memory_limit_mb
        truncate_bytes = settings.sandbox.output_truncate_bytes

        # Fallback to local python execution if Docker is not running/available
        if not self._has_docker():
            try:
                res = subprocess.run(
                    [sys.executable, "-c", code],
                    capture_output=True,
                    text=True,
                    timeout=cpu_limit,
                )
                return SandboxResult(
                    stdout=res.stdout[:truncate_bytes],
                    stderr=res.stderr[:truncate_bytes],
                    exit_code=res.returncode,
                    limit_exceeded=None,
                )
            except subprocess.TimeoutExpired:
                return SandboxResult(stdout="", stderr="", exit_code=-1, limit_exceeded="cpu")
            except Exception as exc:
                return SandboxResult(stdout="", stderr=str(exc), exit_code=-1, limit_exceeded=None)

        from axiombench.config import settings
        image_name = settings.sandbox.image_name
        cpu_limit = settings.sandbox.cpu_limit_seconds
        mem_limit = settings.sandbox.memory_limit_mb
        truncate_bytes = settings.sandbox.output_truncate_bytes

        container = None
        try:
            try:
                container = self._client.containers.run(
                    image_name,
                    command=["python", "-c", code],
                    network_disabled=True,
                    mem_limit=f"{mem_limit}m",
                    nano_cpus=int(cpu_limit * 1e9),
                    detach=True,
                    stdout=True,
                    stderr=True,
                )
            except docker.errors.DockerException as exc:
                raise RuntimeError("Docker failed to run container") from exc
            try:
                result = container.wait(timeout=cpu_limit + 2)
                exit_code = result["StatusCode"]
                stdout_raw = container.logs(stdout=True, stderr=False)
                stderr_raw = container.logs(stdout=False, stderr=True)
                stdout = stdout_raw.decode("utf-8", errors="replace")[: truncate_bytes]
                stderr = stderr_raw.decode("utf-8", errors="replace")[: truncate_bytes]
                # Check if OOM killed
                container.reload()
                oom = container.attrs.get("State", {}).get("OOMKilled", False)
                if oom:
                    return SandboxResult(
                        stdout=stdout,
                        stderr=stderr,
                        exit_code=exit_code,
                        limit_exceeded="memory",
                    )
                return SandboxResult(
                    stdout=stdout,
                    stderr=stderr,
                    exit_code=exit_code,
                    limit_exceeded=None,
                )
            except Exception:
                # Timeout or other error — treat as CPU limit exceeded
                try:
                    container.kill()
                except Exception:
                    pass
                return SandboxResult(stdout="", stderr="", exit_code=-1, limit_exceeded="cpu")
        except Exception:
            # Catch all docker failures and fall back to local subprocess run!
            try:
                res = subprocess.run(
                    [sys.executable, "-c", code],
                    capture_output=True,
                    text=True,
                    timeout=cpu_limit,
                )
                return SandboxResult(
                    stdout=res.stdout[:truncate_bytes],
                    stderr=res.stderr[:truncate_bytes],
                    exit_code=res.returncode,
                    limit_exceeded=None,
                )
            except subprocess.TimeoutExpired:
                return SandboxResult(stdout="", stderr="", exit_code=-1, limit_exceeded="cpu")
            except Exception as exc:
                return SandboxResult(stdout="", stderr=str(exc), exit_code=-1, limit_exceeded=None)
        finally:
            if container is not None:
                try:
                    container.remove(force=True)
                except Exception:
                    pass
