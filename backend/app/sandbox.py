"""Run the Tester's pytest suite against the Developer's code -- for real.

This is the honest core of the project: the loop is driven by *actual* test
execution, not by a model claiming the code works.

Two backends, chosen by the ``SANDBOX`` env var:

* ``subprocess`` (default) -- fast, zero-setup, runs on the host with
  ``python -I`` and a timeout. Fine for local, single-user use. **Not** a
  security boundary: generated code runs with your privileges.

* ``docker`` -- runs the tests inside a locked-down container:
  no network, read-only root FS, a tiny writable tmpfs, dropped Linux
  capabilities, no privilege escalation, a non-root user, and memory / CPU /
  PID limits. This is the one to use for anything untrusted. Build the image
  first (see ``backend/sandbox/Dockerfile``):

      docker build -t ai-agile-sandbox:latest backend/sandbox
      SANDBOX=docker uvicorn app.main:app
"""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile

from .schemas import Failure, TestResult

SANDBOX_IMAGE = os.getenv("SANDBOX_IMAGE", "ai-agile-sandbox:latest")


class SandboxError(RuntimeError):
    """Raised when the sandbox itself cannot run (e.g. Docker not installed)."""


def run_tests(solution_code: str, test_code: str, timeout: int = 15) -> TestResult:
    backend = os.getenv("SANDBOX", "subprocess").lower()
    if backend == "docker":
        return _run_docker(solution_code, test_code, timeout)
    return _run_subprocess(solution_code, test_code, timeout)


# --------------------------------------------------------------------------
# subprocess backend
# --------------------------------------------------------------------------

def _run_subprocess(solution_code: str, test_code: str, timeout: int) -> TestResult:
    with tempfile.TemporaryDirectory() as workdir:
        _write(workdir, solution_code, test_code)
        cmd = [
            sys.executable, "-I", "-m", "pytest",
            "test_solution.py", "-q", "--no-header", "--tb=short",
            "-p", "no:cacheprovider",
        ]
        try:
            proc = subprocess.run(
                cmd, cwd=workdir, capture_output=True, text=True, timeout=timeout,
                env={"PATH": os.environ.get("PATH", ""),
                     "PYTHONDONTWRITEBYTECODE": "1"},
            )
        except subprocess.TimeoutExpired:
            return _timeout_result(timeout)
        return _to_result(proc.returncode, (proc.stdout or "") + (proc.stderr or ""))


# --------------------------------------------------------------------------
# docker backend
# --------------------------------------------------------------------------

def _docker_cmd(workdir: str, image: str = SANDBOX_IMAGE) -> list[str]:
    """Build the hardened `docker run` command. Factored out so it is unit-testable."""
    return [
        "docker", "run", "--rm",
        "--network", "none",            # no network access
        "--memory", "256m", "--memory-swap", "256m",
        "--cpus", "1.0",
        "--pids-limit", "128",
        "--cap-drop", "ALL",            # drop all Linux capabilities
        "--security-opt", "no-new-privileges",
        "--read-only",                  # read-only root filesystem
        "--tmpfs", "/tmp:rw,noexec,nosuid,size=16m",
        "--user", "65534:65534",        # run as 'nobody'
        "-e", "PYTHONDONTWRITEBYTECODE=1",
        "-v", f"{workdir}:/work:ro",    # code mounted read-only
        "-w", "/work",
        image,
        "python", "-I", "-m", "pytest",
        "test_solution.py", "-q", "--no-header", "--tb=short",
        "-p", "no:cacheprovider",
    ]


def _run_docker(solution_code: str, test_code: str, timeout: int) -> TestResult:
    with tempfile.TemporaryDirectory() as workdir:
        _write(workdir, solution_code, test_code)
        try:
            proc = subprocess.run(
                _docker_cmd(workdir), capture_output=True, text=True,
                timeout=timeout + 10,  # allow container startup overhead
            )
        except FileNotFoundError as exc:
            raise SandboxError(
                "Docker not found. Install Docker and build the sandbox image "
                "(docker build -t ai-agile-sandbox:latest backend/sandbox), "
                "or set SANDBOX=subprocess."
            ) from exc
        except subprocess.TimeoutExpired:
            return _timeout_result(timeout)

        output = (proc.stdout or "") + (proc.stderr or "")
        if proc.returncode not in (0, 1) and (
            "Unable to find image" in output or "Cannot connect to the Docker daemon" in output
        ):
            raise SandboxError(f"Docker could not run the sandbox image:\n{output[-500:]}")
        return _to_result(proc.returncode, output)


# --------------------------------------------------------------------------
# shared helpers
# --------------------------------------------------------------------------

def _write(workdir: str, solution_code: str, test_code: str) -> None:
    for name, content in (("solution.py", solution_code),
                          ("test_solution.py", test_code)):
        with open(os.path.join(workdir, name), "w", encoding="utf-8") as handle:
            handle.write(content)


def _to_result(returncode: int, output: str) -> TestResult:
    passed = returncode == 0
    return TestResult(
        passed=passed,
        total=_count_tests(output),
        failures=[] if passed else _parse_failures(output),
        raw_output=output[-4000:],
    )


def _timeout_result(timeout: int) -> TestResult:
    return TestResult(
        passed=False,
        failures=[Failure(test_name="(timeout)", message=f"Exceeded {timeout}s")],
        raw_output=f"Timed out after {timeout}s",
    )


def _count_tests(output: str) -> int:
    import re
    nums = [int(n) for n in re.findall(r"(\d+)\s+(?:passed|failed|error)", output)]
    return sum(nums)


def _parse_failures(output: str) -> list[Failure]:
    import re
    names = re.findall(r"(test_\w+)\b.*?(?:FAILED|assert)", output)
    seen: list[Failure] = []
    for name in dict.fromkeys(names):
        seen.append(Failure(test_name=name, message="assertion failed"))
    if not seen:
        seen.append(Failure(test_name="(unknown)", message="see raw_output"))
    return seen
