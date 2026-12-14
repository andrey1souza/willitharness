import os
import subprocess
import sys

import pytest

PYTHON_PATH_VARIABLE = "PYTHONPATH"
COMMAND_TIMEOUT_SECONDS = 60
EXIT_OK = 0
EXIT_PLAN_UNREADABLE = 1


def exit_code_of_module(arguments):
    same_code_as_this_run = {**os.environ, PYTHON_PATH_VARIABLE: os.pathsep.join(path for path in sys.path if path)}
    done = subprocess.run(
        [sys.executable, "-m", "willitharness", *arguments],
        env=same_code_as_this_run,
        capture_output=True,
        text=True,
        timeout=COMMAND_TIMEOUT_SECONDS,
    )
    return done.returncode


@pytest.mark.parametrize(
    ("make_arguments", "expected"),
    [
        (lambda folder: ["load-report", str(folder)], EXIT_OK),
        (lambda folder: ["plan", "check", str(folder / "missing.json")], EXIT_PLAN_UNREADABLE),
    ],
)
def test_the_module_entry_exits_with_the_code_of_the_command(tmp_path, make_arguments, expected):
    code = exit_code_of_module(make_arguments(tmp_path))
    assert code == expected, f"python -m willitharness exited {code}, not {expected}. Rule: the module entry passes the code of the command to the shell. Fix: call sys.exit with the code in __main__.py."
