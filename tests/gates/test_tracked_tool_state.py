import repo_checks
import tracked_paths

NESTED_STATE = "scripts/guards/.omc/state/x.json"
CLEAN_SOURCE = "scripts/guards/clock.py"


def test_a_tracked_file_under_a_tool_state_folder_is_reported():
    errors = tracked_paths.tool_state_errors_among([NESTED_STATE, CLEAN_SOURCE])
    assert len(errors) == 1 and NESTED_STATE in errors[0], f"got {errors}"
    assert CLEAN_SOURCE not in "".join(errors), f"a source file is not tool state, got {errors}"


def test_a_name_that_only_contains_the_folder_name_is_not_reported():
    names = ["scripts/guards/omc/state.json", "docs/.omc.md", "scripts/guards/not.omc/x.json"]
    assert tracked_paths.tool_state_errors_among(names) == [], f"only a whole folder named .omc counts, got {names}"


def test_a_file_named_like_the_folder_is_not_reported():
    assert tracked_paths.tool_state_errors_among(["scripts/guards/.omc"]) == [], "only a folder component counts, not the file name"


def test_a_top_level_tool_state_folder_is_reported():
    assert len(tracked_paths.tool_state_errors_among([".omc/state/x.json"])) == 1, "the folder counts at the repository root"


def test_the_check_is_registered():
    assert "no-tracked-tool-state" in repo_checks.CHECKS, "repo_checks must run the check"
