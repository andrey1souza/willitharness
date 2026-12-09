import sys

import pytest

import mutants

MUTANT = ("abort-ignored", "target.py", "value = 1", "value = 2")
ABORT_EXIT_CODE = -6
IMPORT_BREAK_EXIT_CODE = 2
FAILED_EXIT_CODE = 1
PASSED_EXIT_CODE = 0
NO_TESTS_EXIT_CODE = 5
USAGE_EXIT_CODE = 4

ABORT_AFTER_REPORT = "import os\n\n\ndef pytest_unconfigure(config):\n    os.abort()\n"
FAILING_TEST = "def test_fails():\n    assert False, 'planted failure'\n"
PASSING_TEST = "def test_passes():\n    assert True\n"
ABORTING_TEST = "import os\n\n\ndef test_aborts():\n    os.abort()\n"
BROKEN_IMPORT = "import module_that_does_not_exist\n\n\ndef test_never_runs():\n    assert True\n"
NO_CONFTEST = ""

REPORT_WITH_FAILURE = '<testsuite><testcase name="t"><failure message="m"/></testcase></testsuite>'
REPORT_WITH_ERROR = '<testsuite><testcase name="t"><error message="m"/></testcase></testsuite>'
REPORT_ALL_PASSED = '<testsuite><testcase name="t"/></testsuite>'
REPORT_FAILURE_OUTSIDE_TESTCASE = '<testsuite><failure message="m"/></testsuite>'
REPORT_NOT_XML = "not xml at all"
NO_REPORT = None


def planted(tmp_path, test_text, conftest_text):
    source = tmp_path / "source"
    source.mkdir()
    (source / "target.py").write_text("value = 1\n")
    tests = tmp_path / "tests"
    tests.mkdir()
    (tests / "test_planted.py").write_text(test_text)
    (tests / "conftest.py").write_text(conftest_text)
    return source, [str(tests)]


def test_a_failed_test_kills_the_mutant_although_the_process_aborts_after_the_report(tmp_path, capsys):
    source, tests = planted(tmp_path, FAILING_TEST, ABORT_AFTER_REPORT)
    planted_code = mutants.run_tests(source, tests).returncode
    assert planted_code == ABORT_EXIT_CODE, f"the planted project must die by a signal after pytest wrote its report, got exit {planted_code}"
    killed = mutants.is_killed(source, tests, MUTANT)
    assert killed, f"a failed test in the report must kill mutant {MUTANT[0]}, is_killed returned {killed!r} for tests {tests}"
    output = capsys.readouterr().out
    assert f"mutant abort-ignored killed through exit code {ABORT_EXIT_CODE}" in output, f"the abnormal exit must be logged, got {output!r}"


def test_a_passing_test_with_an_abort_after_the_report_is_not_a_kill(tmp_path):
    source, tests = planted(tmp_path, PASSING_TEST, ABORT_AFTER_REPORT)
    with pytest.raises(AssertionError) as raised:
        mutants.is_killed(source, tests, MUTANT)
    assert f"pytest exited {ABORT_EXIT_CODE} on mutant abort-ignored" in str(raised.value), f"expected the refusal for exit {ABORT_EXIT_CODE}, got {raised.value}"


def test_an_import_break_is_not_a_kill(tmp_path):
    source, tests = planted(tmp_path, BROKEN_IMPORT, NO_CONFTEST)
    with pytest.raises(AssertionError) as raised:
        mutants.is_killed(source, tests, MUTANT)
    assert f"pytest exited {IMPORT_BREAK_EXIT_CODE} on mutant abort-ignored" in str(raised.value), f"expected the refusal for exit {IMPORT_BREAK_EXIT_CODE}, got {raised.value}"


def test_an_import_break_with_an_abort_after_the_report_is_not_a_kill(tmp_path):
    source, tests = planted(tmp_path, BROKEN_IMPORT, ABORT_AFTER_REPORT)
    with pytest.raises(AssertionError) as raised:
        mutants.is_killed(source, tests, MUTANT)
    assert f"pytest exited {ABORT_EXIT_CODE} on mutant abort-ignored" in str(raised.value), f"expected the refusal for exit {ABORT_EXIT_CODE}, got {raised.value}"


def test_an_abort_before_pytest_writes_the_report_is_not_a_kill(tmp_path):
    source, tests = planted(tmp_path, ABORTING_TEST, NO_CONFTEST)
    with pytest.raises(AssertionError) as raised:
        mutants.is_killed(source, tests, MUTANT)
    assert f"pytest exited {ABORT_EXIT_CODE} on mutant abort-ignored" in str(raised.value), f"expected the refusal for exit {ABORT_EXIT_CODE}, got {raised.value}"


@pytest.mark.parametrize(
    ("code", "report", "expected"),
    [
        (FAILED_EXIT_CODE, NO_REPORT, mutants.VERDICT_KILLED),
        (FAILED_EXIT_CODE, REPORT_WITH_FAILURE, mutants.VERDICT_KILLED),
        (PASSED_EXIT_CODE, REPORT_ALL_PASSED, mutants.VERDICT_SURVIVED),
        (PASSED_EXIT_CODE, REPORT_WITH_FAILURE, mutants.VERDICT_SURVIVED),
        (NO_TESTS_EXIT_CODE, NO_REPORT, mutants.VERDICT_SURVIVED),
        (ABORT_EXIT_CODE, REPORT_WITH_FAILURE, mutants.VERDICT_KILLED_AFTER_ABNORMAL_EXIT),
        (ABORT_EXIT_CODE, REPORT_ALL_PASSED, mutants.VERDICT_BROKEN),
        (ABORT_EXIT_CODE, REPORT_WITH_ERROR, mutants.VERDICT_BROKEN),
        (ABORT_EXIT_CODE, REPORT_FAILURE_OUTSIDE_TESTCASE, mutants.VERDICT_BROKEN),
        (ABORT_EXIT_CODE, REPORT_NOT_XML, mutants.VERDICT_BROKEN),
        (ABORT_EXIT_CODE, NO_REPORT, mutants.VERDICT_BROKEN),
        (IMPORT_BREAK_EXIT_CODE, REPORT_WITH_FAILURE, mutants.VERDICT_BROKEN),
        (USAGE_EXIT_CODE, REPORT_WITH_FAILURE, mutants.VERDICT_BROKEN),
    ],
)
def test_the_verdict_follows_the_exit_code_and_the_report(code, report, expected):
    verdict = mutants.run_verdict(code, report)
    assert verdict == expected, f"exit {code} with report {report!r} gave {verdict!r}, expected {expected!r}"


def test_tests_that_fail_and_then_abort_on_unmutated_code_stop_the_gate(tmp_path, capsys):
    (tmp_path / "test_planted.py").write_text(FAILING_TEST)
    (tmp_path / "conftest.py").write_text(ABORT_AFTER_REPORT)
    code = mutants.main(["stats", "--tests", str(tmp_path)], sys.platform, mutants.run_module)
    output = capsys.readouterr().out
    assert code == mutants.EXIT_BASELINE_BROKEN, f"expected exit {mutants.EXIT_BASELINE_BROKEN}, got {code}; output {output!r}"
    assert "mutants killed" not in output, f"no mutant may run on a broken baseline, got {output!r}"
