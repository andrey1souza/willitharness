import json
from pathlib import Path

import experiment_results
import free_experiments
import plan_checks
import pytest
from files import copy_tree, write_tree

REPOSITORY = Path(__file__).resolve().parents[2]
RESULT_FOLDER = REPOSITORY / experiment_results.RESULT_FOLDER
STORED_NAMES = sorted(experiment_results.RESULT_FILES)
NOTES = Path("docs") / "plan" / "v1" / "11-notes.md"
FOREIGN_NUMBER = "987654"
HOME_LINE = "uv run " + "/" + "Users" + "/someone/work/run.py"


def copy_results(tmp_path):
    copy_tree(RESULT_FOLDER, tmp_path / experiment_results.RESULT_FOLDER)
    return tmp_path


def edit_result(root, name, change):
    path = root / experiment_results.RESULT_FILES[name]
    result = json.loads(path.read_text())
    change(result)
    path.write_text(json.dumps(result, indent=2) + "\n")
    return result


def test_the_stored_results_pass_the_result_check():
    errors = experiment_results.result_errors(REPOSITORY)
    assert errors == [], f"the stored results must pass, got {errors}"


@pytest.mark.parametrize("name", STORED_NAMES)
def test_each_stored_result_holds_a_command_and_a_date(name):
    result = experiment_results.read_result(REPOSITORY, name)
    assert result["command"].startswith("uv run python scripts/gates/free_experiments.py"), f"{name} must name the command that made it, got {result['command']!r}"
    assert experiment_results.DATE_PATTERN.fullmatch(result["date"]), f"{name} must hold a date as YYYY-MM-DD, got {result['date']!r}"


@pytest.mark.parametrize("key", ["command", "date"])
def test_a_result_without_its_command_or_its_date_fails(tmp_path, key):
    root = copy_results(tmp_path)
    edit_result(root, "EX3", lambda result: result.pop(key))
    errors = experiment_results.result_errors(root)
    assert len(errors) == 1 and "ex3.json" in errors[0] and key in errors[0], f"the missing {key} must be named once, got {errors}"


@pytest.mark.parametrize("key,value", [("command", "  "), ("date", "3 December"), ("date", 20261203)])
def test_a_result_with_an_empty_command_or_a_bad_date_fails(tmp_path, key, value):
    root = copy_results(tmp_path)
    edit_result(root, "EX6", lambda result: result.update({key: value}))
    errors = experiment_results.result_errors(root)
    assert len(errors) == 1 and "ex6.json" in errors[0] and key in errors[0], f"the bad {key} must be named once, got {errors}"


def test_a_summary_number_that_differs_from_the_stored_data_fails(tmp_path):
    root = copy_results(tmp_path)
    edit_result(root, "EX2", lambda result: result["summary"].update({"skills": result["summary"]["skills"] + 1}))
    errors = experiment_results.result_errors(root)
    assert len(errors) == 1 and "ex2.json" in errors[0] and "summary" in errors[0], f"the summary must be named once, got {errors}"


def test_a_change_of_the_data_that_the_summary_does_not_follow_fails(tmp_path):
    root = copy_results(tmp_path)
    edit_result(root, "EX1", lambda result: result["data"]["repos"]["zanity"]["inventory"].pop())
    errors = experiment_results.result_errors(root)
    assert errors and all("ex1.json" in error for error in errors) and any("summary" in error for error in errors), f"the stale summary must be named, got {errors}"


def test_a_verdict_that_the_data_does_not_give_fails(tmp_path):
    root = copy_results(tmp_path)
    edit_result(root, "EX6", lambda result: result.update({"passed": not result["passed"]}))
    errors = experiment_results.result_errors(root)
    assert len(errors) == 1 and "passed" in errors[0], f"the wrong verdict must be named once, got {errors}"


def test_an_edited_hand_list_fails(tmp_path):
    root = copy_results(tmp_path)
    path = root / experiment_results.HAND_LIST_FILE
    hand_list = json.loads(path.read_text())
    hand_list["repos"]["zanity"]["components"].append({"kind": "git hook", "path": ".githooks/pre-push", "name": "pre-push"})
    path.write_text(json.dumps(hand_list))
    errors = experiment_results.result_errors(root)
    assert len(errors) == 1 and "hand list" in errors[0], f"the edited hand list must be named once, got {errors}"


def test_an_edited_repeat_hand_list_fails_and_names_that_file(tmp_path):
    root = copy_results(tmp_path)
    path = root / experiment_results.HAND_LISTS["EX1B"]
    hand_list = json.loads(path.read_text())
    hand_list["repos"]["overwatch"]["components"].pop()
    path.write_text(json.dumps(hand_list))
    errors = experiment_results.result_errors(root)
    assert len(errors) == 1 and "ex1b.json" in errors[0] and "ex1b-hand-list.json" in errors[0], f"the edited repeat hand list must be named once, got {errors}"


def test_the_repeat_inventory_lists_each_hookify_rule_of_the_repeat_hand_list():
    data = experiment_results.read_result(REPOSITORY, "EX1B")["data"]
    listed = {repo: [triple for triple in entry["inventory"] if triple.startswith("hookify rule|")] for repo, entry in data["repos"].items()}
    assert sorted(repo for repo, triples in listed.items() if triples) == ["overwatch", "zanity"], f"two repos must hold one hookify rule each, got {listed}"
    assert all(len(triples) == 1 for triples in listed.values() if triples), f"each of these repos must list one hookify rule, got {listed}"


def test_the_runner_reads_a_hookify_rule_row_of_the_components_table():
    report = "\n".join(["# willitharness audit", "## Components", "| Kind | Path | Name | Size | Script | Note |", "|---|---|---|---|---|---|", "| hookify rule | .claude/hookify.a.local.md | hookify.a.local.md |  | no | symbolic link |", "| hook | hooks.json | PreToolUse | 12 | no |  |", "## Usage"])
    triples = free_experiments.inventory_triples(report)
    assert triples == ["hookify rule|.claude/hookify.a.local.md|hookify.a.local.md", "hook|hooks.json|PreToolUse"], f"both rows must be read, got {triples}"


def drop_repo_key(key):
    def change(result):
        entry = next(iter(result["data"]["repos"].values()))
        entry.pop(key)

    return change


@pytest.mark.parametrize(
    "key,change",
    [
        ("hand_list_author", lambda result: result["data"].pop("hand_list_author")),
        ("hand", drop_repo_key("hand")),
        ("inventory", drop_repo_key("inventory")),
        ("v0_listed", drop_repo_key("v0_listed")),
    ],
)
def test_a_result_without_a_key_that_the_verdict_reads_fails_with_a_message_that_names_the_key(tmp_path, key, change):
    root = copy_results(tmp_path)
    edit_result(root, "EX1B", change)
    with pytest.raises(AssertionError) as raised:
        experiment_results.result_errors(root)
    message = str(raised.value)
    assert key in message and "Fix: store" in message, f"the message must name {key} and say how to fix it, got {message!r}"


def test_the_message_for_a_missing_author_says_to_store_the_author(tmp_path):
    root = copy_results(tmp_path)
    edit_result(root, "EX1B", lambda result: result["data"].pop("hand_list_author"))
    with pytest.raises(AssertionError) as raised:
        experiment_results.result_errors(root)
    assert "hand_list_author" in str(raised.value) and "Fix: store the author." in str(raised.value), f"got {str(raised.value)!r}"


def test_an_absolute_home_path_in_a_result_fails(tmp_path):
    root = copy_results(tmp_path)
    edit_result(root, "EX4", lambda result: result.update({"command": HOME_LINE}))
    errors = experiment_results.result_errors(root)
    assert len(errors) == 1 and "home path" in errors[0], f"the home path must be named once, got {errors}"


def test_a_missing_result_file_fails(tmp_path):
    root = copy_results(tmp_path)
    (root / experiment_results.RESULT_FILES["EX5"]).unlink()
    errors = experiment_results.result_errors(root)
    assert len(errors) == 1 and "ex5.json" in errors[0], f"the missing file must be named once, got {errors}"


def test_a_document_number_passes_only_when_a_stored_summary_holds_it(tmp_path):
    root = copy_results(tmp_path)
    summary = experiment_results.read_result(root, "EX1")["summary"]
    write_tree(root, {str(NOTES): f"# 11. Notes\n\nThe audit found {summary['hand_components']} components. [check:free-results]\n"})
    assert plan_checks.untagged_number_errors(root) == [], "a number of a stored summary must pass"
    write_tree(root, {str(NOTES): f"# 11. Notes\n\nThe audit found {FOREIGN_NUMBER} components. [check:free-results]\n"})
    errors = plan_checks.untagged_number_errors(root)
    assert len(errors) == 1 and FOREIGN_NUMBER in errors[0], f"a number that no summary holds must be named once, got {errors}"


def verdict_data(right_in_duplicates, right_in_scripts):
    def items(right):
        return [{"mechanical_ok": True, "owner_verdict": "right" if index < right else "wrong"} for index in range(free_experiments.SAMPLE_PER_CLASS)]

    return {"classes": {"duplicate": {"pool": 12, "sample": items(right_in_duplicates)}, "script-backed": {"pool": 13, "sample": items(right_in_scripts)}}}


@pytest.mark.parametrize("duplicates,scripts,expected", [(10, 9, True), (9, 9, True), (10, 8, False), (8, 10, False)])
def test_ex5_passes_at_nine_of_ten_right_in_each_class(duplicates, scripts, expected):
    data = verdict_data(duplicates, scripts)
    assert experiment_results.ex5_passed(data) is expected, f"{duplicates} and {scripts} right of 10 must give {expected}, got the data {data!r}"


def test_ex5_has_no_verdict_until_the_owner_has_read_each_item():
    data = verdict_data(10, 10)
    data["classes"]["duplicate"]["sample"][0]["owner_verdict"] = None
    assert experiment_results.ex5_passed(data) is None, f"an unread item must leave the verdict open, got the data {data!r}"


def test_ex4_has_no_verdict_until_each_probe_result_is_stored():
    cases = [{"predicted": "masked", "probe": "masked"}, {"predicted": "loaded", "probe": None}]
    assert experiment_results.ex4_passed({"cases": cases}) is None, f"a missing probe result must leave the verdict open, got the cases {cases!r}"
    cases[1]["probe"] = "masked"
    assert experiment_results.ex4_passed({"cases": cases}) is False, f"a prediction that differs from its probe must fail, got the cases {cases!r}"
    cases[1]["probe"] = "loaded"
    assert experiment_results.ex4_passed({"cases": cases}) is True, f"equal predictions and probes must pass, got the cases {cases!r}"


def test_the_tree_digest_sees_a_new_file_a_new_empty_folder_and_a_dangling_link(tmp_path):
    write_tree(tmp_path, {"a.txt": "one\n"})
    base = free_experiments.tree_digest(tmp_path)
    assert free_experiments.tree_digest(tmp_path) == base, "a tree that did not change must keep its digest"
    (tmp_path / "empty").mkdir()
    with_folder = free_experiments.tree_digest(tmp_path)
    (tmp_path / "link").symlink_to(tmp_path / "missing")
    with_link = free_experiments.tree_digest(tmp_path)
    write_tree(tmp_path, {"a.txt": "two\n"})
    edited = free_experiments.tree_digest(tmp_path)
    assert len({base[0], with_folder[0], with_link[0], edited[0]}) == 4, f"each change must give a new digest, got {[base, with_folder, with_link, edited]}"
    assert with_link[2] == 1 and base[1] == 1, f"the digest must count one link and one file, got {with_link} and {base}"


def ex1_data(author, extra):
    inventory = ["hook|a|b"] + (["hook|c|d"] if extra else [])
    return {"hand_list_author": author, "repos": {"zanity": {"hand": ["hook|a|b"], "inventory": inventory, "v0_listed": 0}}}


@pytest.mark.parametrize("author,extra,expected", [("agent", False, None), ("owner", False, True), ("agent", True, False), ("owner", True, False)])
def test_ex1_passes_only_when_the_owner_wrote_the_hand_list_and_the_inventory_equals_it(author, extra, expected):
    data = ex1_data(author, extra)
    assert experiment_results.ex1_passed(data) is expected, f"author {author} with extra {extra} must give {expected}, got the data {data!r}"
