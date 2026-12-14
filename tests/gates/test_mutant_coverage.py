import mutant_coverage
import repo_checks
from files import write_tree

LOGIC_SOURCE = "def f():\n    return 1\n"
CONSTANT_SOURCE = '__version__ = "0.0.0"\n'
MUTANT_OF_LOGIC = {"demo": ((), (("flip", "src/willitharness/a.py", "return 1", "return 2"),))}


def test_a_source_file_with_no_mutant_row_is_reported_with_its_path(tmp_path):
    write_tree(tmp_path, {"src/willitharness/a.py": LOGIC_SOURCE, "src/willitharness/b.py": LOGIC_SOURCE})
    errors = mutant_coverage.unmutated_source_errors(tmp_path, MUTANT_OF_LOGIC)
    assert errors == ["src/willitharness/b.py holds logic and has no mutant row. Rule: every source file has a row in the mutant table. Fix: add a row for it in scripts/gates/mutant_modules."], f"got {errors}"


def test_source_files_that_each_have_a_mutant_row_have_no_errors(tmp_path):
    write_tree(tmp_path, {"src/willitharness/a.py": LOGIC_SOURCE})
    errors = mutant_coverage.unmutated_source_errors(tmp_path, MUTANT_OF_LOGIC)
    assert errors == [], f"a file with a mutant row must pass, got {errors}"


def test_a_file_of_constants_listed_as_exempt_needs_no_mutant_row(tmp_path):
    write_tree(tmp_path, {"src/willitharness/__init__.py": CONSTANT_SOURCE, "src/willitharness/a.py": LOGIC_SOURCE})
    errors = mutant_coverage.unmutated_source_errors(tmp_path, MUTANT_OF_LOGIC)
    assert errors == [], f"the exempt file of constants must pass, got {errors}"


def test_an_exempt_file_that_gains_logic_is_reported(tmp_path):
    write_tree(tmp_path, {"src/willitharness/__init__.py": "__version__ = open('v').read()\n", "src/willitharness/a.py": LOGIC_SOURCE})
    errors = mutant_coverage.unmutated_source_errors(tmp_path, MUTANT_OF_LOGIC)
    assert len(errors) == 1 and errors[0].startswith("src/willitharness/__init__.py is exempt"), f"got {errors}"


def test_a_file_of_constants_that_is_not_listed_as_exempt_is_reported(tmp_path):
    write_tree(tmp_path, {"src/willitharness/a.py": LOGIC_SOURCE, "src/willitharness/limits.py": "LIMIT = 3\n"})
    errors = mutant_coverage.unmutated_source_errors(tmp_path, MUTANT_OF_LOGIC)
    assert len(errors) == 1 and errors[0].startswith("src/willitharness/limits.py holds logic"), f"got {errors}"


def test_the_registered_check_reads_the_real_mutant_table_and_runs_with_the_repository_checks(tmp_path):
    write_tree(tmp_path, {"src/willitharness/zz_without_a_mutant.py": LOGIC_SOURCE})
    errors = repo_checks.CHECKS["source-files-have-mutants"](tmp_path)
    assert len(errors) == 1 and "zz_without_a_mutant.py holds logic and has no mutant row" in errors[0], f"got {errors}"
