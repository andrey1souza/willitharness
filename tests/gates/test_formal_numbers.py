import json
from pathlib import Path

import pytest

import docs_freshness
import formal_checks
import repo_checks
from files import write_tree

REPOSITORY = Path(__file__).resolve().parents[2]
THEOREM_SOURCE = "theorem a : True := trivial\ntheorem b : True := trivial\n"
WRONG_SOURCE = "theorem wrong_a : False := trivial\n"
TABLE_ROWS = [{"x": 1}, {"x": 2}, {"x": 3}]
PROBES_SOURCE = "NeverOne == FALSE\nNeverTwo == FALSE\n"
SPEC_SOURCE = "A == 1 (* MUT:M1 *)\nB == 2 (* MUT:M2 *)\n"
IGNORE_SOURCE = "formal/tla/generated/\n"
NEGATIVE_OUTPUT = "row one [MISMATCH]\nrow two [MISMATCH]\n"
TLA_README = """# model (contract v0.7)

## Files
| File | What it is |
|---|---|
| `WillItHarness.tla` | The model. |
| `Probes.tla` | 2 probes. |
| `generated/` | The 2 mutant specs. Generated. Ignored by git. |

All 2 probes were violated. The suite ran 6 of 6 runs, and all 6 runs matched.
Each of these 2 bugs fails.

| Mutant | One-line change |
|---|---|
| M1 | one |
| M2 | two |
"""
LEAN_README = """# proofs (contract v0.7)

## Layout
| File | Content |
|---|---|
| `Willitharness/Core.lean` | the proofs |
| `x_table.json` (3 rows) | golden table |
| `WrongVariants.lean` | 1 wrong theorem. |

## Proven (2 theorems, all compile)
Audit: 2 of 2 reported. Wrong variants (1 theorems) all fail.
- `x_table.json`: a x b = 3 rows. Row shape: x.

Control A (`formal/negative-control-output.txt`): exit 1, 2 rows MISMATCH.
"""
GOOD_TREE = {
    "docs/contract.md": "# willitharness: domain contract (v0.7)\n",
    ".gitignore": IGNORE_SOURCE,
    "formal/lean/Willitharness/Core.lean": THEOREM_SOURCE,
    "formal/lean/WrongVariants.lean": WRONG_SOURCE,
    "formal/lean/x_table.json": json.dumps(TABLE_ROWS),
    "formal/lean/README.md": LEAN_README,
    "formal/tla/WillItHarness.tla": SPEC_SOURCE,
    "formal/tla/Probes.tla": PROBES_SOURCE,
    "formal/tla/nominal.cfg": "CONSTANTS\n",
    "formal/tla/README.md": TLA_README,
    "formal/negative-control-output.txt": NEGATIVE_OUTPUT,
}
LAST_RUN_ROW = "| `last_run.txt` | Output of the last run. |\n| `Probes.tla` |"
GENERATED_ROW = "| `last_run.txt` | Generated. Ignored by git. |\n| `Probes.tla` |"


def tree_with(tmp_path, name, old, new):
    text = GOOD_TREE[name]
    assert old in text, f"{old!r} is not in {name}. Fix: correct the seed."
    return write_tree(tmp_path, {**GOOD_TREE, name: text.replace(old, new)})


def test_a_tree_with_true_numbers_and_files_passes(tmp_path):
    write_tree(tmp_path, GOOD_TREE)
    errors = formal_checks.number_errors(tmp_path)
    assert errors == [], f"true claims must pass, got {errors}"


@pytest.mark.parametrize("name,old,new", [
    ("formal/lean/README.md", "(2 theorems, all", "(3 theorems, all"),
    ("formal/lean/README.md", "2 of 2 reported", "2 of 3 reported"),
    ("formal/lean/README.md", "(1 theorems)", "(2 theorems)"),
    ("formal/lean/README.md", "`x_table.json` (3 rows)", "`x_table.json` (4 rows)"),
    ("formal/lean/README.md", "= 3 rows", "= 4 rows"),
    ("formal/lean/README.md", "2 rows MISMATCH", "3 rows MISMATCH"),
    ("formal/tla/README.md", "| 2 probes. |", "| 3 probes. |"),
    ("formal/tla/README.md", "All 2 probes", "All 3 probes"),
    ("formal/tla/README.md", "The 2 mutant specs", "The 3 mutant specs"),
    ("formal/tla/README.md", "these 2 bugs", "these 3 bugs"),
    ("formal/tla/README.md", "6 of 6 runs", "7 of 7 runs"),
    ("formal/tla/README.md", "all 6 runs", "all 7 runs"),
    ("formal/tla/README.md", "| M2 | two |", "| M3 | two |"),
])
def test_a_wrong_number_is_reported_at_its_file(tmp_path, name, old, new):
    tree_with(tmp_path, name, old, new)
    errors = formal_checks.number_errors(tmp_path)
    assert errors and all(error.startswith(f"{name}:") for error in errors), f"{old!r} -> {new!r} must be reported, got {errors}"


def test_a_row_for_a_missing_file_is_reported(tmp_path):
    tree_with(tmp_path, "formal/tla/README.md", "| `Probes.tla` |", LAST_RUN_ROW)
    errors = formal_checks.number_errors(tmp_path)
    assert len(errors) == 1 and "last_run.txt" in errors[0], f"the missing file must be named once, got {errors}"


def test_a_missing_path_named_with_a_formal_prefix_is_reported(tmp_path):
    tree_with(tmp_path, "formal/lean/README.md", "`formal/negative-control-output.txt`", "`formal/lean-negative-control`")
    errors = formal_checks.number_errors(tmp_path)
    assert len(errors) == 1 and "formal/lean-negative-control" in errors[0], f"the missing path must be named once, got {errors}"


def test_a_generated_file_that_git_ignores_may_be_missing(tmp_path):
    tree_with(tmp_path, "formal/tla/README.md", "| `Probes.tla` |", GENERATED_ROW)
    write_tree(tmp_path, {".gitignore": IGNORE_SOURCE + "formal/tla/last_run.txt\n"})
    errors = formal_checks.number_errors(tmp_path)
    assert errors == [], f"a generated and ignored row must pass, got {errors}"


def test_a_generated_row_that_git_does_not_ignore_is_reported(tmp_path):
    tree_with(tmp_path, "formal/tla/README.md", "| `Probes.tla` |", GENERATED_ROW)
    errors = formal_checks.number_errors(tmp_path)
    assert len(errors) == 1 and "last_run.txt" in errors[0], f"an unignored generated row must fail, got {errors}"


def test_checked_documents_include_the_formal_markdown(tmp_path):
    write_tree(tmp_path, {**GOOD_TREE, "README.md": "# r\n"})
    named = {path.as_posix() for path in docs_freshness.checked_documents(tmp_path)}
    assert {"formal/tla/README.md", "formal/lean/README.md"} <= named, f"formal Markdown must be checked, got {sorted(named)}"


def test_the_number_check_is_part_of_the_repository_checks():
    registered = repo_checks.CHECKS.get("formal-numbers")
    assert registered is formal_checks.number_errors, f"the check must be registered under its name, got {registered}"


def test_the_repository_formal_readmes_state_true_numbers_and_files():
    errors = formal_checks.number_errors(REPOSITORY)
    assert errors == [], f"the formal READMEs must state true numbers and files, got {errors}"
