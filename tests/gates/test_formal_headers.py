from pathlib import Path

import pytest

import formal_checks
import repo_checks
from files import write_tree

REPOSITORY = Path(__file__).resolve().parents[2]
CONTRACT_TEXT = "# willitharness: domain contract (v0.7)\n\nbody\n"
TLA_README = "# willitharness: TLA+ model (contract v0.7)\n\n`docs/contract.md` (v0.7).\n"
LEAN_README = "# willitharness: Lean 4 proofs (contract v0.7)\n\nrow contract v0.7 ok\n"
LEAN_SCRIPT = 'CONTRACT_VERSION = "v0.7"\n'
GOOD_TREE = {
    "docs/contract.md": CONTRACT_TEXT,
    "formal/tla/README.md": TLA_README,
    "formal/lean/README.md": LEAN_README,
    "formal/lean/check_lean.py": LEAN_SCRIPT,
}
STALE_TITLE = "# willitharness: domain contract (v0.8)\n\nbody\n"


def test_formal_docs_that_name_the_contract_version_pass(tmp_path):
    write_tree(tmp_path, GOOD_TREE)
    errors = formal_checks.header_errors(tmp_path)
    assert errors == [], f"matching headers must pass, got {errors}"


def test_a_different_contract_title_names_each_file_that_differs(tmp_path):
    write_tree(tmp_path, {**GOOD_TREE, "docs/contract.md": STALE_TITLE})
    errors = formal_checks.header_errors(tmp_path)
    named = {error.split(":")[0] for error in errors}
    assert named == {path.as_posix() for path in formal_checks.VERSIONED_FILES}, f"each stale file must be named, got {errors}"


@pytest.mark.parametrize("name,text", [
    ("formal/tla/README.md", "# model (contract v0.4)\n"),
    ("formal/tla/README.md", "Source `docs/contract.md` (v0.4).\n"),
    ("formal/lean/README.md", "table matches an independent reading of contract v0.3\n"),
    ("formal/lean/check_lean.py", 'CONTRACT_VERSION = "v0.3"\n'),
])
def test_one_old_version_in_one_file_is_reported_at_its_line(tmp_path, name, text):
    write_tree(tmp_path, {**GOOD_TREE, name: "first line\n" + text})
    errors = formal_checks.header_errors(tmp_path)
    assert len(errors) == 1 and errors[0].startswith(f"{name}:2 "), f"the stale line must be reported once, got {errors}"


def test_the_header_check_is_part_of_the_repository_checks():
    registered = repo_checks.CHECKS.get("formal-headers")
    assert registered is formal_checks.header_errors, f"the check must be registered under its name, got {registered}"


def test_the_repository_formal_docs_name_the_current_contract_version():
    errors = formal_checks.header_errors(REPOSITORY)
    assert errors == [], f"the formal docs must name the current contract, got {errors}"
