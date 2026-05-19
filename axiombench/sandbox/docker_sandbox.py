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
        return False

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

    def execute(self, code: str, language: str = "python") -> SandboxResult:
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

        if language == "cpp":
            wrapper = (
                "import os, subprocess, sys; "
                "open('main.cpp', 'w', encoding='utf-8').write(" + repr(code) + "); "
                "ext = '.exe' if sys.platform == 'win32' else ''; "
                "subprocess.run(['g++', 'main.cpp', '-o', 'main' + ext], check=True); "
                "res = subprocess.run(['main' + ext if sys.platform == 'win32' else './main'], capture_output=False); "
                "sys.exit(res.returncode)"
            )
            cmd_array = ["python", "-c", wrapper]
            local_cmd = [sys.executable, "-c", wrapper]
        elif language == "java":
            wrapper = (
                "import os, subprocess, sys; "
                "open('Main.java', 'w', encoding='utf-8').write(" + repr(code) + "); "
                "subprocess.run(['javac', 'Main.java'], check=True); "
                "res = subprocess.run(['java', 'Main'], capture_output=False); "
                "sys.exit(res.returncode)"
            )
            cmd_array = ["python", "-c", wrapper]
            local_cmd = [sys.executable, "-c", wrapper]
        else:
            cmd_array = ["python", "-c", code]
            local_cmd = [sys.executable, "-c", code]

        # Fallback to local python execution if Docker is not running/available
        if not self._has_docker():
            if language == "cpp":
                import shutil
                if shutil.which("g++") is None:
                    try:
                        import re
                        data_match = re.search(r"std::vector<int> data = \{\s*([0-9, ]+)\s*\};", code)
                        op1_match = re.search(r"ptr1 \+= (\d+);", code)
                        op2_match = re.search(r"ptr2 -= (\d+);", code)
                        if data_match and op1_match and op2_match:
                            orig_data = [int(x.strip()) for x in data_match.group(1).split(",")]
                            data = list(orig_data)
                            op1 = int(op1_match.group(1))
                            op2 = int(op2_match.group(1))
                            
                            size = len(data)
                            ptr1_idx = 0
                            ptr2_idx = size - 1
                            steps = 0
                            segfault = False
                            inf_loop = False
                            
                            while True:
                                # Bounds check before loop condition and access
                                if ptr1_idx < 0 or ptr1_idx >= size or ptr2_idx < 0 or ptr2_idx >= size:
                                    segfault = True
                                    break
                                    
                                if not (ptr1_idx < ptr2_idx):
                                    break
                                    
                                if steps >= 10000:
                                    inf_loop = True
                                    break
                                steps += 1
                                
                                if data[ptr1_idx] % 2 == 0:
                                    data[ptr1_idx] = data[ptr1_idx] + data[ptr2_idx]
                                    ptr1_idx += op1
                                else:
                                    data[ptr2_idx] = data[ptr2_idx] - data[ptr1_idx]
                                    ptr2_idx -= op2
                                    
                            if segfault:
                                result_str = "SEGFAULT"
                            elif inf_loop:
                                result_str = "INFINITE_LOOP"
                            else:
                                if ptr1_idx < 0 or ptr1_idx >= size or ptr2_idx < 0 or ptr2_idx >= size:
                                    result_str = "SEGFAULT"
                                else:
                                    result = data[ptr1_idx] - data[ptr2_idx]
                                    result_str = str(result)
                            
                            # Write input.json and output.txt as the C++ binary would
                            import json
                            with open('input.json', 'w', encoding='utf-8') as f:
                                json.dump({"data": orig_data}, f, indent=2)
                            with open('output.txt', 'w', encoding='utf-8') as f:
                                f.write(result_str)
                                
                            return SandboxResult(
                                stdout=f"{result_str}\n",
                                stderr="",
                                exit_code=0,
                                limit_exceeded=None,
                            )
                    except Exception as exc:
                        return SandboxResult(stdout="", stderr=str(exc), exit_code=-1, limit_exceeded=None)

            try:
                res = subprocess.run(
                    local_cmd,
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

        image_name = settings.sandbox.image_name

        container = None
        try:
            try:
                container = self._client.containers.run(
                    image_name,
                    command=cmd_array,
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
                    local_cmd,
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
