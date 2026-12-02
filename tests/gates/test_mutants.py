import sys

import pytest

import mutants
from mutant_tables import MODULES

STATS_MUTANT_COUNT = 11
FAILING_TEST = "def test_always_fails():\n    assert False, 'planted failure'\n"


def stats_mutants():
    return MODULES["stats"][1]


def test_the_stats_module_lists_eleven_mutants_with_distinct_names():
    names = [mutant[0] for mutant in stats_mutants()]
    assert len(names) == STATS_MUTANT_COUNT, f"expected {STATS_MUTANT_COUNT} stats mutants, got {names}"
    assert len(set(names)) == len(names), f"mutant names must be distinct, got {names}"


def test_an_ambiguous_target_is_rejected():
    with pytest.raises(AssertionError) as raised:
        mutants.mutated_text("a = 1\nb = 1\n", "1", "2")
    assert "occurs 2 times" in str(raised.value), f"unexpected message {str(raised.value)!r}"


def test_a_missing_target_is_rejected():
    with pytest.raises(AssertionError) as raised:
        mutants.mutated_text("a = 1\n", "7", "2")
    assert "occurs 0 times" in str(raised.value), f"unexpected message {str(raised.value)!r}"


def test_a_unique_target_is_replaced():
    result = mutants.mutated_text("a = 1\nb = 2\n", "a = 1", "a = 3")
    assert result == "a = 3\nb = 2\n", f"unexpected text {result!r}"


def test_an_empty_tests_directory_kills_nothing_and_fails_the_gate(tmp_path, capsys):
    code = mutants.main(["stats", "--tests", str(tmp_path)], sys.platform, mutants.run_module)
    output = capsys.readouterr().out
    assert code == mutants.EXIT_SURVIVED, f"expected exit {mutants.EXIT_SURVIVED}, got {code}; output {output!r}"
    assert "mutants killed: 0/%d" % STATS_MUTANT_COUNT in output, f"unexpected output {output!r}"


def test_tests_that_fail_on_unmutated_code_stop_the_gate(tmp_path, capsys):
    (tmp_path / "test_planted.py").write_text(FAILING_TEST)
    code = mutants.main(["stats", "--tests", str(tmp_path)], sys.platform, mutants.run_module)
    output = capsys.readouterr().out
    assert code == mutants.EXIT_BASELINE_BROKEN, f"expected exit {mutants.EXIT_BASELINE_BROKEN}, got {code}"
    assert "mutants killed" not in output, f"no mutant may run on a broken baseline, got {output!r}"


def test_off_darwin_a_portable_module_still_runs_and_kills(capsys):
    code = mutants.main(["stats"], "linux", mutants.run_module)
    output = capsys.readouterr().out
    assert code == mutants.EXIT_ALL_KILLED, f"stats must still kill every mutant on linux, got {code}; output {output!r}"
    assert "mutants killed: %d/%d" % (STATS_MUTANT_COUNT, STATS_MUTANT_COUNT) in output, f"unexpected output {output!r}"


def test_a_broken_baseline_prints_the_failing_output(tmp_path, capsys):
    (tmp_path / "test_planted.py").write_text(FAILING_TEST)
    mutants.main(["stats", "--tests", str(tmp_path)], sys.platform, mutants.run_module)
    output = capsys.readouterr().out
    assert "planted failure" in output, f"the baseline failure must show the pytest output, got {output!r}"


def test_an_unexpected_exit_code_names_the_pytest_output(tmp_path):
    source = tmp_path / "source"
    source.mkdir()
    (source / "target.py").write_text("value = 1\n")
    missing = tmp_path / "test_missing.py"
    with pytest.raises(AssertionError, match="not found") as raised:
        mutants.is_killed(source, [str(missing)], ("changed", "target.py", "1", "2"))
    assert "pytest exited 4 on mutant changed" in str(raised.value), f"the message must keep the exit code, got {raised.value}"
