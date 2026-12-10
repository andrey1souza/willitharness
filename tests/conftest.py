import os
import sys
import threading

import pytest
from git_environment import git_variable_names
from temp_root import machine_temp_root, refusal_for

HIDE_GLOBAL_GIT_CONFIG = "GIT_CONFIG_GLOBAL"
HIDE_SYSTEM_GIT_CONFIG = "GIT_CONFIG_NOSYSTEM"
UV_PYTHON_VARIABLE = "UV_PYTHON"
TESTS_FAILED_EXIT_CODE = 1
THREAD_JOIN_SECONDS = 10


@pytest.fixture(autouse=True, scope="session")
def temp_root_without_instruction_file():
    base = machine_temp_root()
    refusal = refusal_for(base)
    if refusal is not None:
        pytest.exit(refusal, returncode=TESTS_FAILED_EXIT_CODE)
    assert refusal is None, f"the temp root {base} was refused: {refusal}"


@pytest.fixture(autouse=True)
def no_thread_outlives_the_test():
    before = set(threading.enumerate())
    yield
    started = [thread for thread in threading.enumerate() if thread not in before]
    for thread in started:
        thread.join(THREAD_JOIN_SECONDS)
    leaked = [thread.name for thread in started if thread.is_alive()]
    assert not leaked, f"threads {leaked} are still alive {THREAD_JOIN_SECONDS} seconds after the test. Rule: a thread that outlives its test can write to stdout while the interpreter exits and abort it. Fix: stop the thread and join it before the test ends."


@pytest.fixture
def empty_home(tmp_path, monkeypatch):
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    assert home.is_dir(), f"empty_home did not create {home}"
    return home


@pytest.fixture(autouse=True, scope="session")
def no_inherited_git_environment():
    inherited = {name: os.environ[name] for name in git_variable_names(os.environ)}
    for name in inherited:
        del os.environ[name]
    remaining = git_variable_names(os.environ)
    assert not remaining, f"git variables {remaining} are still set. Rule: a test repository must not see the real repository. Fix: delete every GIT_ variable."
    os.environ[HIDE_GLOBAL_GIT_CONFIG] = os.devnull
    os.environ[HIDE_SYSTEM_GIT_CONFIG] = "1"
    yield
    del os.environ[HIDE_GLOBAL_GIT_CONFIG]
    del os.environ[HIDE_SYSTEM_GIT_CONFIG]
    os.environ.update(inherited)


@pytest.fixture(autouse=True, scope="session")
def scripts_use_the_python_of_this_run():
    assert UV_PYTHON_VARIABLE not in os.environ or os.environ[UV_PYTHON_VARIABLE], f"{UV_PYTHON_VARIABLE} is set but empty. Fix: unset it or give it a Python path."
    inherited = os.environ.get(UV_PYTHON_VARIABLE)
    os.environ[UV_PYTHON_VARIABLE] = sys.executable
    assert os.environ[UV_PYTHON_VARIABLE] == sys.executable, f"{UV_PYTHON_VARIABLE} is not the Python of this run. Rule: a script run by a test uses the Python of the test run. Fix: set it to sys.executable."
    yield
    del os.environ[UV_PYTHON_VARIABLE]
    if inherited is not None:
        os.environ[UV_PYTHON_VARIABLE] = inherited
