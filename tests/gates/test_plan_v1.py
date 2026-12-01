from pathlib import Path

import pytest

import plan_checks
import repo_checks
from files import write_tree

REPOSITORY = Path(__file__).resolve().parents[2]
BACKLOG = "docs/plan/v1/07-backlog.md"
CONTRACT_PLAN = "docs/plan/v1/02-contract-v0.8.md"
NOTES = "docs/plan/v1/05-notes.md"
OUTPUT_FILE = "tests/gates/test_output.py"
GOOD_TREE = {
    "docs/contract.md": "# contract (v0.7)\n- P1 Refuse a probe with few runs.\n  It gives Unknown.\n",
    BACKLOG: f"# 07. Backlog\n\n### T90. Build it (S)\n- IDs: none. Gate: test file {OUTPUT_FILE} (new). Deps: T84.\n- Creates: {OUTPUT_FILE} (new).\n",
    CONTRACT_PLAN: "# 02. Contract\n\n| ID | Statement |\n|---|---|\n| P1 | Refuse a probe with few runs. It gives Unknown. |\n",
    NOTES: "# 05. Notes\n\nA plain line.\n",
}
EVERY_CHECK = tuple(plan_checks.CHECKS.items())
THREE_ARM_PLAN = "fixtures/three-arm-pkill/plan/plan.json"
WORST_CASE_TREE = {
    "scripts/gates/three_arm_live.sh": 'PROBE_RUNS=3\nPROBE_RUN_CAP_USD="0.01"\nDEFAULT_PLAN_REPS = 20\n',
    THREE_ARM_PLAN: '{"arms": [1, 2, 3, 4], "tasks": [1], "run_cap_usd": 0.01}',
}
WORST_CASE_LINE = "Runs: 4 arms x 20 reps x $0.01 = $0.80. Probes: 4 x 3 x $0.01 = $0.12. Total $0.92. [check:pkill-worst-case]"
UNTAGGED ="The run stops after 8 hours."
ADDED_LINE = 4
PROPOSED_ROW = 5
TASK_LINE = 3


def plan_tree_with(tmp_path, name, old, new):
    text = GOOD_TREE[name]
    assert old in text, f"{old!r} is not in {name}. Fix: correct the seed."
    return write_tree(tmp_path, {**GOOD_TREE, name: text.replace(old, new)})


def notes_with(tmp_path, line):
    return write_tree(tmp_path, {**GOOD_TREE, NOTES: GOOD_TREE[NOTES] + line + "\n"})


def test_a_good_plan_folder_passes_every_check(tmp_path):
    write_tree(tmp_path, GOOD_TREE)
    errors = [f"{name}: {error}" for name, check in EVERY_CHECK for error in check(tmp_path)]
    assert errors == [], f"a good folder must pass, got {errors}"


def test_a_new_path_that_exists_while_its_task_stands_is_reported(tmp_path):
    write_tree(tmp_path, {**GOOD_TREE, OUTPUT_FILE: "def test_x(): pass\n"})
    errors = plan_checks.new_path_errors(tmp_path)
    assert errors and all(error.startswith(f"{BACKLOG}:") and OUTPUT_FILE in error for error in errors), f"the existing path must be named in the backlog, got {errors}"


def test_an_id_with_different_text_in_the_contract_is_reported(tmp_path):
    plan_tree_with(tmp_path, "docs/contract.md", "few runs", "many runs")
    errors = plan_checks.id_text_errors(tmp_path)
    assert len(errors) == 1 and errors[0].startswith(f"{CONTRACT_PLAN}:{PROPOSED_ROW}") and "P1" in errors[0], f"P1 must be named once, got {errors}"


def test_an_id_row_in_a_table_with_any_header_is_compared(tmp_path):
    changed = {
        "docs/contract.md": GOOD_TREE["docs/contract.md"].replace("few runs", "many runs"),
        CONTRACT_PLAN: GOOD_TREE[CONTRACT_PLAN].replace("| ID | Statement |", "| ID | Goal |"),
    }
    write_tree(tmp_path, {**GOOD_TREE, **changed})
    errors = plan_checks.id_text_errors(tmp_path)
    assert len(errors) == 1 and "P1" in errors[0], f"P1 must be named once, got {errors}"


def test_an_id_that_only_the_plan_defines_passes(tmp_path):
    plan_tree_with(tmp_path, CONTRACT_PLAN, "| P1 |", "| P9 |")
    errors = plan_checks.id_text_errors(tmp_path)
    assert errors == [], f"a proposed ID outside the contract must pass, got {errors}"


def test_a_task_entry_with_no_gate_line_is_reported(tmp_path):
    plan_tree_with(tmp_path, BACKLOG, "Gate: test file", "Check: test file")
    errors = plan_checks.gate_line_errors(tmp_path)
    assert len(errors) == 1 and errors[0].startswith(f"{BACKLOG}:{TASK_LINE}") and "T90" in errors[0], f"T90 must be named once, got {errors}"


def test_an_untagged_number_is_reported_with_its_line(tmp_path):
    notes_with(tmp_path, UNTAGGED)
    errors = plan_checks.untagged_number_errors(tmp_path)
    assert len(errors) == 1 and errors[0].startswith(f"{NOTES}:{ADDED_LINE}") and "8" in errors[0], f"the line must be named once, got {errors}"


@pytest.mark.parametrize("line", [
    "Task T85 and IN1 and DI-1 and CI-13.",
    "Contract v0.8 and version 0.7.",
    "Verified on 2026-11-25.",
    "1. A list item.",
    "- Run `tests/gates/test_a_2.py` and `02-contract-v0.8.md`.",
    "It exits 2 and returns 0 or 1.",
    "The run stops after 8 hours. [param]",
    "## 3. A numbered heading",
    "| 2 | A numbered table row |",
    "Run `python3 check.py` and read STOP-7 and G4.4.",
])
def test_an_exempt_or_tagged_number_passes(tmp_path, line):
    notes_with(tmp_path, line)
    errors = plan_checks.untagged_number_errors(tmp_path)
    assert errors == [], f"{line!r} must pass, got {errors}"


def test_an_unregistered_check_tag_is_reported(tmp_path):
    notes_with(tmp_path, "There are 4 files. [check:file-count]")
    errors = plan_checks.check_tag_errors(tmp_path)
    assert len(errors) == 1 and "file-count" in errors[0] and errors[0].startswith(f"{NOTES}:"), f"the tag must be named once, got {errors}"


def test_a_registered_check_tag_passes_only_with_the_computed_number(tmp_path, monkeypatch):
    monkeypatch.setitem(plan_checks.NUMBER_CHECKS, "file-count", lambda root: {4})
    notes_with(tmp_path, "There are 4 files. [check:file-count]")
    assert plan_checks.check_tag_errors(tmp_path) == [], "a registered tag must pass"
    assert plan_checks.untagged_number_errors(tmp_path) == [], "the computed number must pass"
    notes_with(tmp_path, "There are 5 files. [check:file-count]")
    errors = plan_checks.untagged_number_errors(tmp_path)
    assert len(errors) == 1 and "5" in errors[0], f"a number the check does not compute must fail, got {errors}"


def test_the_worst_case_tag_passes_for_computed_numbers_and_fails_when_the_plan_changes(tmp_path):
    write_tree(tmp_path, {**GOOD_TREE, **WORST_CASE_TREE})
    notes_with(tmp_path, WORST_CASE_LINE)
    assert plan_checks.untagged_number_errors(tmp_path) == [], "the computed worst case must pass"
    changed = WORST_CASE_TREE[THREE_ARM_PLAN].replace('"run_cap_usd": 0.01', '"run_cap_usd": 0.02')
    write_tree(tmp_path, {THREE_ARM_PLAN: changed})
    errors = plan_checks.untagged_number_errors(tmp_path)
    assert len(errors) == 1 and "0.92" in errors[0], f"a stale worst case must be named once, got {errors}"


def test_a_check_tag_inside_code_is_a_mention_and_not_a_tag(tmp_path):
    notes_with(tmp_path, "Write `[check:file-count]` after a number.")
    errors = plan_checks.check_tag_errors(tmp_path)
    assert errors == [], f"a tag in a code span must pass, got {errors}"


def test_the_plan_checks_are_part_of_the_repository_checks():
    missing = {name for name, check in plan_checks.CHECKS.items() if repo_checks.CHECKS.get(name) is not check}
    assert not missing, f"each plan check must be registered under its name, missing {sorted(missing)}"


def test_the_repository_plan_folder_passes_every_check():
    errors = [f"{name}: {error}" for name, check in EVERY_CHECK for error in check(REPOSITORY)]
    assert errors == [], f"the v1 plan folder must pass, got {errors}"
