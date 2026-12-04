import os
import subprocess
from pathlib import Path

REPOSITORY = Path(__file__).resolve().parents[2]
UV_WARNING_COMMAND = ["uv", "run", "--no-sync", "python", "-c", "print('python')"]
OUTER_ENVIRONMENT_VARIABLE = "VIRTUAL_ENV"
OUTER_ENVIRONMENT_PATH = "outer-environment-of-the-runner"


def environment_without_outer_virtual_environment():
    return {name: value for name, value in os.environ.items() if name != OUTER_ENVIRONMENT_VARIABLE}


def run_uv_without_sync():
    done = subprocess.run(
        UV_WARNING_COMMAND,
        cwd=REPOSITORY,
        capture_output=True,
        text=True,
        env=environment_without_outer_virtual_environment(),
    )
    assert done.args == UV_WARNING_COMMAND, f"uv ran {done.args!r}"
    return done


def test_uv_in_a_test_asks_for_the_python_of_the_environment_that_runs_the_tests():
    done = run_uv_without_sync()
    assert done.returncode == 0, f"uv failed with {done.returncode}: {done.stderr!r}"
    assert done.stderr == "", f"uv warns {done.stderr!r}. Rule: a script run by a test uses the Python of the test run, or uv rebuilds .venv and deletes the installed packages mid-run. Fix: set UV_PYTHON in tests/conftest.py."


def test_uv_in_a_test_ignores_the_outer_environment_of_a_runner_that_uses_uv_run_with(monkeypatch):
    monkeypatch.setenv(OUTER_ENVIRONMENT_VARIABLE, OUTER_ENVIRONMENT_PATH)
    done = run_uv_without_sync()
    assert done.returncode == 0, f"uv failed with {done.returncode}: {done.stderr!r}"
    assert done.stderr == "", f"uv warns {done.stderr!r}. Rule: the check of the uv warning must not depend on {OUTER_ENVIRONMENT_VARIABLE} of the runner. Fix: drop it from the environment of the child."
