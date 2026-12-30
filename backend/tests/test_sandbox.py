"""Tests for the execution sandbox.

The subprocess path runs real pytest. The docker path is verified at the
command-builder level so it needs no Docker daemon in CI.
"""

from app.sandbox import _docker_cmd, run_tests

GOOD = "def add(a, b):\n    return a + b\n"
TEST = "from solution import add\n\ndef test_add():\n    assert add(2, 3) == 5\n"
BAD = "def add(a, b):\n    return a - b\n"


def test_subprocess_runs_real_tests_pass():
    result = run_tests(GOOD, TEST)
    assert result.passed is True
    assert result.total >= 1


def test_subprocess_runs_real_tests_fail():
    result = run_tests(BAD, TEST)
    assert result.passed is False
    assert result.failures


def test_docker_command_is_locked_down():
    cmd = _docker_cmd("/tmp/work", image="ai-agile-sandbox:latest")
    joined = " ".join(cmd)
    # The security-critical flags must all be present.
    for flag in [
        "--network none",
        "--read-only",
        "--cap-drop ALL",
        "--security-opt no-new-privileges",
        "--user 65534:65534",
        "--pids-limit",
        "--memory",
    ]:
        assert flag in joined, f"missing hardening flag: {flag}"
    # Code is mounted read-only.
    assert "/tmp/work:/work:ro" in joined
