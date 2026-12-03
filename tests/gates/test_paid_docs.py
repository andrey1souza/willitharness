from pathlib import Path

import paid_docs
import repo_checks
from files import write_tree

REPO_ROOT = Path(__file__).resolve().parents[2]
README = "README.md"
PAID = "src/willitharness/paid_step.py"
CLI = "src/willitharness/cli.py"
COMMAND = "paid-x"
SUMMARY = "Runs one plan."
CAP = "It needs a cap."
WORST = "It refuses below the worst case."
REPORT = "It adds a section."
STATE = "It writes state outside DIR."
SOURCE = f'PAID_COMMAND = "{COMMAND}"\nPAID_SUMMARY_SENTENCE = "{SUMMARY}"\nCAP_SENTENCE = "{CAP}"\nWORST_CASE_SENTENCE = "{WORST}"\nREPORT_SENTENCE = "{REPORT}"\nSTATE_SENTENCE = "{STATE}"\n'
GOOD_ROW = f"| `willitharness {COMMAND} DIR` | {SUMMARY} {CAP} {WORST} {REPORT} {STATE} | works |\n"
USAGE_SOURCE = f'USAGE = "usage: willitharness plan check <plan.json> | willitharness {COMMAND} DIR --plan PLAN"\n'
GOOD_FILES = {README: "# tool\n\n| Command | What | Status |\n|---|---|---|\n" + GOOD_ROW, PAID: SOURCE, CLI: USAGE_SOURCE}


def paid_docs_errors_for(tmp_path, overrides):
    write_tree(tmp_path, {**GOOD_FILES, **overrides})
    return paid_docs.paid_docs_errors(tmp_path)


def test_a_good_tree_has_no_errors(tmp_path):
    errors = paid_docs_errors_for(tmp_path, {})
    assert errors == [], f"a good tree must pass, got {errors}"


def test_the_real_readme_matches_the_real_paid_step():
    errors = paid_docs.paid_docs_errors(REPO_ROOT)
    assert errors == [], f"the README paid row must match the source, got {errors}"


def test_the_gate_is_registered_in_the_repo_checks():
    assert repo_checks.CHECKS["paid-docs"] is paid_docs.paid_docs_errors, f"the repo checks lack paid-docs, got {sorted(repo_checks.CHECKS)}"


def test_a_changed_sentence_in_the_source_is_reported(tmp_path):
    errors = paid_docs_errors_for(tmp_path, {PAID: SOURCE.replace(CAP, "It needs no cap.")})
    assert len(errors) == 1 and "It needs no cap." in errors[0], f"got {errors}"


def test_a_changed_sentence_in_the_readme_is_reported(tmp_path):
    errors = paid_docs_errors_for(tmp_path, {README: GOOD_FILES[README].replace(WORST, "It never refuses.")})
    assert len(errors) == 1 and "It never refuses." in errors[0], f"got {errors}"


def test_an_extra_claim_in_the_row_is_reported(tmp_path):
    errors = paid_docs_errors_for(tmp_path, {README: GOOD_FILES[README].replace(" | works |", " It is free. | works |")})
    assert len(errors) == 1 and "It is free." in errors[0], f"got {errors}"


def test_a_missing_row_is_reported(tmp_path):
    errors = paid_docs_errors_for(tmp_path, {README: "# tool\n"})
    assert len(errors) == 1 and "holds 0 rows" in errors[0], f"got {errors}"


def test_a_renamed_command_in_the_source_is_reported(tmp_path):
    errors = paid_docs_errors_for(tmp_path, {PAID: SOURCE.replace(COMMAND, "paid-y")})
    assert len(errors) == 1 and "paid-y" in errors[0], f"got {errors}"


def test_a_usage_text_without_the_command_is_reported(tmp_path):
    errors = paid_docs_errors_for(tmp_path, {CLI: USAGE_SOURCE.replace(COMMAND, "paid-y")})
    assert len(errors) == 1 and "lists no command" in errors[0] and COMMAND in errors[0], f"got {errors}"
