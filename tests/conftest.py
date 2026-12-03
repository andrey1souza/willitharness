import os
import sys

import pytest
from git_environment import git_variable_names

from willitharness.plan import PlanError
from willitharness.real_runner import check_ancestors, workspace_base

HIDE_GLOBAL_GIT_CONFIG = "GIT_CONFIG_GLOBAL"
HIDE_SYSTEM_GIT_CONFIG = "GIT_CONFIG_NOSYSTEM"
UV_PYTHON_VARIABLE = "UV_PYTHON"
TESTS_FAILED_EXIT_CODE = 1


@pytest.fixture(autouse=True, scope="session")
def temp_root_without_instruction_file():
    base = workspace_base(None)
    try:
        check_ancestors(base)
    except PlanError as error:
        pytest.exit(f"The temp root {base} is not usable for tests. {error}", returncode=TESTS_FAILED_EXIT_CODE)
    assert base.is_dir(), f"the temp root {base} is not a folder. Fix: set TMPDIR to an existing folder."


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
