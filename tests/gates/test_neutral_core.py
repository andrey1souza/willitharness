import neutral_core
import pytest
import repo_checks
from files import write_tree

PACKAGE_FOLDER = "src/willitharness/"
CLEAN = "VALUE = 1\n"
FORMS_OF_IMPORT = [
    "from willitharness import claude_agent\n",
    "from willitharness.claude_agent import VALUE\n",
    "import willitharness.claude_agent\n",
]
RELATIVE_FORMS_OF_IMPORT = [
    "from . import claude_agent\n",
    "from .claude_agent import VALUE\n",
]
LISTS = {"neutral": ("a", "b"), "adapter": ("claude_agent",), "wiring": ("wired",), "debt": ("owing",)}
BASE_FILES = {"claude_agent": CLEAN, "a": CLEAN, "b": CLEAN, "wired": CLEAN, "owing": "import willitharness.claude_agent\n"}


def plant_package(root, changes=None):
    files = {**BASE_FILES, **(changes or {})}
    write_tree(root, {f"{PACKAGE_FOLDER}{name}.py": text for name, text in files.items()})
    return root


def test_a_clean_tree_has_no_errors(tmp_path):
    errors = neutral_core.neutral_core_errors(plant_package(tmp_path), LISTS)
    assert errors == [], f"a tree that follows the lists must pass, got {errors}"


@pytest.mark.parametrize("form", FORMS_OF_IMPORT)
def test_a_neutral_module_that_imports_a_claude_module_is_reported_with_the_chain(tmp_path, form):
    errors = neutral_core.neutral_core_errors(plant_package(tmp_path, {"a": form}), LISTS)
    assert errors == ["a is listed as neutral and reaches claude_agent through a -> claude_agent. Rule: neutral modules never import Claude-only code. Fix: pass the Claude part in as an argument, or move the module to wiring or debt with a reason."], f"got {errors}"


def test_a_neutral_module_that_reaches_a_claude_module_through_another_neutral_module_names_the_chain(tmp_path):
    errors = neutral_core.neutral_core_errors(plant_package(tmp_path, {"a": "from willitharness import b\n", "b": FORMS_OF_IMPORT[0]}), LISTS)
    assert [error.split(". Rule:")[0] for error in errors] == ["a is listed as neutral and reaches claude_agent through a -> b -> claude_agent", "b is listed as neutral and reaches claude_agent through b -> claude_agent"], f"got {errors}"


def test_an_import_inside_a_function_is_reported(tmp_path):
    inside = "def late():\n    from willitharness.claude_agent import VALUE\n    return VALUE\n"
    errors = neutral_core.neutral_core_errors(plant_package(tmp_path, {"a": inside}), LISTS)
    assert [error.split(". Rule:")[0] for error in errors] == ["a is listed as neutral and reaches claude_agent through a -> claude_agent"], f"got {errors}"


def test_a_module_in_no_list_is_reported_with_the_lists_to_choose_from(tmp_path):
    errors = neutral_core.neutral_core_errors(plant_package(tmp_path, {"extra": CLEAN}), LISTS)
    assert len(errors) == 1 and errors[0].startswith("extra is in no module list. Rule: every module under src/willitharness is in exactly one list. Fix: add it to one list in MODULE_LISTS in scripts/gates/neutral_core.py: neutral for "), f"got {errors}"


def test_a_module_in_two_lists_is_reported(tmp_path):
    lists = {**LISTS, "wiring": ("wired", "a")}
    errors = neutral_core.neutral_core_errors(plant_package(tmp_path), lists)
    assert errors == ["a is in the lists ['neutral', 'wiring']. Rule: every module is in exactly one list. Fix: keep one."], f"got {errors}"


def test_a_listed_module_with_no_file_is_reported(tmp_path):
    lists = {**LISTS, "wiring": ("wired", "gone")}
    errors = neutral_core.neutral_core_errors(plant_package(tmp_path), lists)
    assert errors == ["gone is in the wiring list but has no file. Rule: a list names only modules that exist. Fix: remove it from MODULE_LISTS in scripts/gates/neutral_core.py."], f"got {errors}"


def test_a_debt_module_that_becomes_clean_is_reported(tmp_path):
    errors = neutral_core.neutral_core_errors(plant_package(tmp_path, {"owing": CLEAN}), LISTS)
    assert errors == ["owing is listed as debt and reaches no Claude-only module. Rule: the debt list holds only modules that still reach Claude-only code. Fix: move owing to the neutral list."], f"got {errors}"


def test_a_wiring_module_may_import_a_claude_module(tmp_path):
    errors = neutral_core.neutral_core_errors(plant_package(tmp_path, {"wired": FORMS_OF_IMPORT[0]}), LISTS)
    assert errors == [], f"a wiring module joins neutral and adapter code on purpose, got {errors}"


def test_the_chain_is_the_shortest_one(tmp_path):
    files = {"a": "from willitharness import b\nfrom willitharness import claude_agent\n", "b": FORMS_OF_IMPORT[0]}
    errors = neutral_core.neutral_core_errors(plant_package(tmp_path, files), LISTS)
    assert errors[0].startswith("a is listed as neutral and reaches claude_agent through a -> claude_agent."), f"got {errors}"


def test_the_nearest_of_two_claude_modules_is_reported(tmp_path):
    lists = {**LISTS, "adapter": ("claude_agent", "claude_sandbox")}
    files = {"a": "from willitharness import b\nfrom willitharness import claude_sandbox\n", "b": FORMS_OF_IMPORT[0], "claude_sandbox": CLEAN}
    errors = neutral_core.neutral_core_errors(plant_package(tmp_path, files), lists)
    assert errors[0].startswith("a is listed as neutral and reaches claude_sandbox through a -> claude_sandbox."), f"got {errors}"


def test_an_imported_name_that_is_not_a_module_is_not_an_edge(tmp_path):
    errors = neutral_core.neutral_core_errors(plant_package(tmp_path, {"a": "from willitharness import VERSION\n"}), LISTS)
    assert errors == [], f"a name that is not a module of the package has no file to follow, got {errors}"


def test_the_closure_of_a_module_holds_the_module_and_all_it_reaches(tmp_path):
    plant_package(tmp_path, {"a": "from willitharness import b\n", "b": FORMS_OF_IMPORT[1]})
    closure = neutral_core.closure_of_imports(tmp_path / "src" / "willitharness", "a")
    assert closure == {"a", "b", "claude_agent"}, f"got {closure}"


@pytest.mark.parametrize("form", RELATIVE_FORMS_OF_IMPORT)
def test_a_relative_import_of_a_claude_module_is_reported_with_the_chain(tmp_path, form):
    errors = neutral_core.neutral_core_errors(plant_package(tmp_path, {"a": form}), LISTS)
    assert [error.split(". Rule:")[0] for error in errors] == ["a is listed as neutral and reaches claude_agent through a -> claude_agent"], f"got {errors}"


def test_a_relative_import_through_another_neutral_module_names_the_chain(tmp_path):
    errors = neutral_core.neutral_core_errors(plant_package(tmp_path, {"a": "from . import b\n", "b": RELATIVE_FORMS_OF_IMPORT[1]}), LISTS)
    assert [error.split(". Rule:")[0] for error in errors] == ["a is listed as neutral and reaches claude_agent through a -> b -> claude_agent", "b is listed as neutral and reaches claude_agent through b -> claude_agent"], f"got {errors}"


def test_a_relative_import_that_climbs_above_the_package_is_reported_with_the_module(tmp_path):
    errors = neutral_core.neutral_core_errors(plant_package(tmp_path, {"a": "VALUE = 1\nfrom .. import claude_agent\n"}), LISTS)
    assert errors == ["src/willitharness/a.py has a relative import at line 2 that climbs above the package willitharness. Rule: a module imports only from inside willitharness. Fix: import a module of willitharness."], f"got {errors}"


def test_a_module_with_a_syntax_error_is_reported_with_its_file(tmp_path):
    errors = neutral_core.neutral_core_errors(plant_package(tmp_path, {"a": "def broken(:\n"}), LISTS)
    assert len(errors) == 1 and errors[0].startswith("src/willitharness/a.py cannot be parsed: ") and errors[0].endswith("Fix: correct the syntax."), f"got {errors}"


def test_the_real_tree_follows_the_lists():
    errors = repo_checks.CHECKS["neutral-core-has-no-claude-imports"](repo_checks.REPO_ROOT)
    assert errors == [], f"the repository breaks the lists: {errors}"
