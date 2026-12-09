import pytest

import repo_checks
import top_table_docs
from files import write_tree

GOOD_README = (
    "# t\n\n## What it does\n"
    "| What it does | Command |\n|---|---|\n"
    "| Runs an agent and records whether the rule text reached it | `tool probe` |\n"
    "| Prints one decision for each task | `tool decide <plan.json>` |\n\n"
    "## What works today\n"
    "| Command | What it does | Status |\n|---|---|---|\n"
    "| `tool probe` | Runs an agent and records whether the rule text reached it. With `--plan`, it records one arm. | works |\n"
    "| `tool decide <plan.json>` | Prints one decision for each task and rule of a finished plan. | works |\n\n"
    "## Next\nx\n"
)


def readme_errors_of(tmp_path, readme):
    write_tree(tmp_path, {"README.md": readme})
    return top_table_docs.what_it_does_errors(tmp_path)


def test_a_top_table_that_reuses_the_command_table_passes(tmp_path):
    assert readme_errors_of(tmp_path, GOOD_README) == [], "rows tied to the command table must pass"
    assert "readme-what-it-does" in repo_checks.CHECKS, "the top table check must be registered"


def test_a_row_with_a_command_that_has_no_command_row_is_reported(tmp_path):
    errors = readme_errors_of(tmp_path, GOOD_README.replace("| `tool decide <plan.json>` |\n\n", "| `tool gone` |\n\n", 1))
    assert len(errors) == 1 and "names `tool gone`, which has no row" in errors[0], f"got {errors}"


def test_a_row_with_words_the_command_table_does_not_say_is_reported(tmp_path):
    errors = readme_errors_of(tmp_path, GOOD_README.replace("Prints one decision for each task |", "Prints a new claim |", 1))
    assert len(errors) == 1 and "'Prints a new claim'" in errors[0], f"got {errors}"


def test_a_row_with_empty_words_is_reported(tmp_path):
    errors = readme_errors_of(tmp_path, GOOD_README.replace("| Prints one decision for each task |", "| |", 1))
    assert len(errors) == 1 and "does not say" in errors[0], f"got {errors}"


def test_a_row_with_a_missing_cell_is_reported(tmp_path):
    errors = readme_errors_of(tmp_path, GOOD_README.replace("| Prints one decision for each task | `tool decide <plan.json>` |", "| Prints one decision for each task |", 1))
    assert len(errors) == 1 and "does not have 2 cells" in errors[0], f"got {errors}"


def test_a_table_with_more_than_four_rows_is_reported(tmp_path):
    extra = "| Runs an agent and records whether the rule text reached it | `tool probe` |\n" * 3
    errors = readme_errors_of(tmp_path, GOOD_README.replace("\n\n## What works today", f"\n{extra}\n## What works today", 1))
    assert len(errors) == 1 and "has 5 rows, not 1 to 4" in errors[0], f"got {errors}"


def test_a_table_with_no_rows_is_reported(tmp_path):
    readme = GOOD_README.replace("| Runs an agent and records whether the rule text reached it | `tool probe` |\n| Prints one decision for each task | `tool decide <plan.json>` |\n", "")
    errors = readme_errors_of(tmp_path, readme)
    assert len(errors) == 1 and "has 0 rows" in errors[0], f"got {errors}"


def test_a_table_with_another_head_is_reported(tmp_path):
    errors = readme_errors_of(tmp_path, GOOD_README.replace("| What it does | Command |", "| Says | Command |", 1))
    assert len(errors) == 1 and "has the head" in errors[0], f"got {errors}"


@pytest.mark.parametrize("heading", ["## What it does", "## What works today"])
def test_a_missing_section_is_reported(tmp_path, heading):
    errors = readme_errors_of(tmp_path, GOOD_README.replace(heading, "## Other", 1))
    assert len(errors) == 1 and "lacks the section" in errors[0], f"got {errors}"
