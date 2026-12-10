import subprocess
import sys
from pathlib import Path

from temp_root import CONFTEST_PATH

SUPPORT_DIRECTORY = CONFTEST_PATH.parent / "support"
JOIN_CONSTANT = "THREAD_JOIN_SECONDS = 10"
SHORT_JOIN_CONSTANT = "THREAD_JOIN_SECONDS = 0.1"
LEAKED_THREAD_NAME = "planted-leaking-thread"
PASSED_EXIT_CODE = 0
FAILED_EXIT_CODE = 1

LEAKING_TEST = (
    "import threading\n\n\n"
    "def test_leaves_a_thread_running():\n"
    f"    threading.Thread(target=threading.Event().wait, name={LEAKED_THREAD_NAME!r}, daemon=True).start()\n"
)
JOINED_TEST = (
    "import threading\n\n\n"
    "def test_joins_its_thread():\n"
    "    worker = threading.Thread(target=lambda: None)\n"
    "    worker.start()\n"
    "    worker.join()\n"
)


def run_planted(tmp_path, test_text):
    conftest_text = CONFTEST_PATH.read_text()
    assert JOIN_CONSTANT in conftest_text, f"{CONFTEST_PATH} no longer holds {JOIN_CONSTANT!r}. Fix: update JOIN_CONSTANT in this test."
    project = tmp_path / "planted"
    project.mkdir()
    (project / "conftest.py").write_text(conftest_text.replace(JOIN_CONSTANT, SHORT_JOIN_CONSTANT))
    (project / "test_planted.py").write_text(test_text)
    command = [sys.executable, "-m", "pytest", str(project), "-p", "no:cacheprovider", "-o", f"pythonpath={SUPPORT_DIRECTORY}", "--rootdir", str(project)]
    return subprocess.run(command, cwd=Path(tmp_path), capture_output=True, text=True)


def test_a_test_that_leaves_a_thread_running_fails_and_names_the_thread(tmp_path):
    result = run_planted(tmp_path, LEAKING_TEST)
    output = result.stdout + result.stderr
    assert result.returncode == FAILED_EXIT_CODE, f"a leaked thread must fail the test, got exit {result.returncode}: {output!r}"
    assert LEAKED_THREAD_NAME in output, f"the failure must name the leaked thread, got {output!r}"


def test_a_test_that_joins_its_thread_passes(tmp_path):
    result = run_planted(tmp_path, JOINED_TEST)
    assert result.returncode == PASSED_EXIT_CODE, f"a joined thread must not fail the test, got exit {result.returncode}: {result.stdout!r} {result.stderr!r}"
