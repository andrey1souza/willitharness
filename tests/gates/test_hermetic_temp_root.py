import os
import subprocess
import sys
from pathlib import Path

import pytest
from temp_root import CONFTEST_PATH, instruction_holder_above, product_imports_of

from willitharness.real_runner import INSTRUCTION_DIRECTORY, INSTRUCTION_FILES, TEMP_VARIABLE, instruction_holder

REPO_ROOT = Path(__file__).resolve().parents[2]
SAMPLE_TEST = "tests/unit/test_isolation_unit.py"
INSTRUCTION_FILE = INSTRUCTION_FILES[0]
INSTRUCTION_TEXT = "# Rules\n"
PYTEST_PASSED = 0
FAILURE_COUNT_MARKER = " failed"


def run_pytest_with_temp_root(temp_root):
    assert temp_root.is_dir(), f"{temp_root} is not a folder. Fix: create it first."
    environment = {**os.environ, TEMP_VARIABLE: str(temp_root)}
    result = subprocess.run(
        [sys.executable, "-m", "pytest", SAMPLE_TEST, "-p", "no:cacheprovider"],
        cwd=REPO_ROOT, capture_output=True, text=True, env=environment,
    )
    assert isinstance(result.returncode, int), f"the pytest run gave exit {result.returncode!r}, not a number"
    return result


def test_a_temp_root_with_an_instruction_file_stops_the_session_once(tmp_path):
    dirty = tmp_path / "dirty"
    dirty.mkdir()
    (dirty / INSTRUCTION_FILE).write_text(INSTRUCTION_TEXT)
    stopped = run_pytest_with_temp_root(dirty)
    output = stopped.stdout + stopped.stderr
    assert stopped.returncode != PYTEST_PASSED, f"pytest ran with {dirty / INSTRUCTION_FILE} in its temp root, got exit {stopped.returncode}. Rule: a temp root with an instruction file stops the session. Fix: check it in tests/conftest.py."
    assert str(dirty / INSTRUCTION_FILE) in output and "Fix:" in output, f"the stop message names no file or fix: {output!r}"
    assert FAILURE_COUNT_MARKER not in output, f"the session ran tests before it stopped: {output!r}"


def test_a_temp_root_without_an_instruction_file_runs_the_tests(tmp_path):
    clean = tmp_path / "clean"
    clean.mkdir()
    ran = run_pytest_with_temp_root(clean)
    assert ran.returncode == PYTEST_PASSED, f"pytest stopped on a clean temp root {clean}: {ran.stdout!r} {ran.stderr!r}. Rule: only an instruction file stops the session."


def test_the_conftest_imports_no_product_module():
    imported = product_imports_of(CONFTEST_PATH)
    assert imported == [], f"{CONFTEST_PATH} imports {imported}. Rule: a mutant that breaks the product import must fail tests, not the conftest, or the mutation run exits 4. Fix: keep the check in tests/support/temp_root.py."


@pytest.mark.parametrize("holder_name", [*INSTRUCTION_FILES, INSTRUCTION_DIRECTORY, None])
def test_the_test_support_check_finds_the_same_holder_as_the_product(tmp_path, holder_name):
    folder = tmp_path / "root" / "inner"
    folder.mkdir(parents=True)
    if holder_name == INSTRUCTION_DIRECTORY:
        (tmp_path / "root" / holder_name).mkdir()
    elif holder_name is not None:
        (tmp_path / "root" / holder_name).write_text(INSTRUCTION_TEXT)
    resolved = folder.resolve()
    assert instruction_holder_above(resolved) == instruction_holder(resolved), f"the support check and the product disagree for {holder_name!r} above {resolved}"
