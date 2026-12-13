import json
import re
from pathlib import Path

import pytest
from audit_fixtures import AUDIT_FIXTURES, copy_audit_fixture, file_hashes_of
from cli_runner import run_cli
from files import write_tree
from spawn_trap import TrapFired, open_one_connection, spawn_one_process, traps_installed

from willitharness.audit import audit_and_save
from willitharness.cli import EXIT_DOMAIN_FAILURE
from willitharness.pipeline import Pipeline
from willitharness.pipeline_rules import OUTPUT, RO1, RO4, RULE_TEXT, PipelineRefused

pytestmark = pytest.mark.usefixtures("empty_home")

FIXTURE_NAMES = sorted(path.name for path in AUDIT_FIXTURES.iterdir() if path.is_dir())
PLUGIN_REPO = "plugin-repo"
PLUGIN_KINDS = {"hook", "skill", "agent", "command"}
EXIT_OK = 0
STORY_SECTIONS = ("## Components", "## Usage", "## Rules", "## Proposed changes", "## Prose")
HELPER_FILE = "stray.txt"
OUTPUT_FOLDER = "out"
STATE_FILE = "state.json"
REPORT_FILE = "report.md"
OUTPUT_OPTION = "--output"
OTHER_CASE = "PLUGIN-REPO"
PLAIN_FILE = "plain.txt"
COMPONENT_ROW = re.compile(r"^\| (hook|git hook|mod module|skill|agent|command) \|", re.MULTILINE)
COMPONENT_SUMMARY = re.compile(r"^(\d+) components, ", re.MULTILINE)
SETTINGS_FILE = ".claude/settings.json"
SESSION_START_HOOK = {"hooks": {"SessionStart": [{"hooks": [{"type": "command", "command": "printf context"}]}]}}
NO_CHANGE = {"added": [], "removed": [], "edited": []}


def audit_by_cli(capsys, folder):
    code, out, err = run_cli(capsys, ["audit", str(folder)])
    assert code == EXIT_OK and err == "", f"the audit of {folder} exited {code} with {err!r}. Fix: the free audit must succeed on a fixture."
    assert out.endswith("\n"), f"the report of {folder} must end with a newline, got {out[-20:]!r}"
    return out


def changes_between(before, after):
    assert len(before) == 2 and len(after) == 2, f"changes_between needs two (files, hashes) pairs, got {before!r} and {after!r}. Fix: pass file_hashes_of results."
    added = sorted(set(after[0]) - set(before[0]))
    removed = sorted(set(before[0]) - set(after[0]))
    edited = sorted(name for name in set(before[0]) & set(after[0]) if before[1][name] != after[1][name])
    assert not (set(added) & set(removed)), f"a file is both added and removed: {added!r} {removed!r}"
    return {"added": added, "removed": removed, "edited": edited}


@pytest.mark.parametrize("name", FIXTURE_NAMES)
def test_RO1_the_free_audit_keeps_the_files_and_the_hashes_of_a_fixture_repo(tmp_path, capsys, name):
    copy = copy_audit_fixture(tmp_path, name)
    before = file_hashes_of(copy)
    audit_by_cli(capsys, copy)
    changes = changes_between(before, file_hashes_of(copy))
    assert changes == NO_CHANGE, f"the free audit changed {name}: {changes}. Rule: {RULE_TEXT[RO1]}."
    assert before[0], f"the fixture {name} holds no file, so the check proves nothing. Fix: add files to fixtures/audit/{name}."


def test_the_unchanged_check_fails_when_a_helper_writes_one_file(tmp_path):
    copy = copy_audit_fixture(tmp_path, PLUGIN_REPO)
    before = file_hashes_of(copy)
    (copy / HELPER_FILE).write_text("written by a helper\n")
    changes = changes_between(before, file_hashes_of(copy))
    assert changes == {**NO_CHANGE, "added": [HELPER_FILE]}, f"the check missed the helper file, got {changes}"


def test_RO2_the_free_audit_starts_no_process_and_opens_no_connection(tmp_path, capsys):
    with traps_installed() as fired:
        for name in FIXTURE_NAMES:
            audit_by_cli(capsys, copy_audit_fixture(tmp_path, name))
    assert fired == [], f"the free audit started a process or opened a connection: {fired}. Rule: RO2."


@pytest.mark.parametrize("trapped_call", [spawn_one_process, open_one_connection])
def test_the_trap_fires_on_a_spawned_process_and_on_an_opened_connection(trapped_call):
    with traps_installed() as fired, pytest.raises(TrapFired):
        trapped_call()
    assert len(fired) == 1, f"the trap must fire once for {trapped_call.__name__}, got {fired}"


def test_the_trap_fires_when_a_command_of_the_tool_runs_a_hook(tmp_path, capsys):
    write_tree(tmp_path, {SETTINGS_FILE: json.dumps(SESSION_START_HOOK)})
    with traps_installed() as fired, pytest.raises(TrapFired):
        run_cli(capsys, ["load-report", str(tmp_path), "--run-hooks"])
    assert len(fired) == 1, f"running a hook must fire the spawn trap once, got {fired}"


def test_an_output_folder_inside_the_audited_folder_is_refused_with_the_rule_named(tmp_path):
    copy = copy_audit_fixture(tmp_path, PLUGIN_REPO)
    pipeline = Pipeline(copy)
    with pytest.raises(PipelineRefused) as refused:
        pipeline.guard_write(copy / OUTPUT_FOLDER / STATE_FILE)
    assert refused.value.rule == RO1, f"the refusal names {refused.value.rule}, not {RO1}"
    assert RULE_TEXT[RO1] in str(refused.value) and "Fix:" in str(refused.value), f"the refusal must hold the rule text and a fix, got {refused.value}"
    outside = tmp_path / OUTPUT_FOLDER / STATE_FILE
    assert pipeline.guard_write(outside) == outside.resolve(), f"a path outside {copy} must be allowed"


def audit_to_file(capsys, folder, output):
    code, out, err = run_cli(capsys, ["audit", str(folder), OUTPUT_OPTION, str(output)])
    assert code in (EXIT_OK, EXIT_DOMAIN_FAILURE), f"the audit of {folder} with an output file exited {code} with {err!r}. Rule: the exit code is 0 or 1."
    return code, out, err


def refused_output_audit(capsys, folder, output):
    before = file_hashes_of(folder)
    code, out, err = audit_to_file(capsys, folder, output)
    assert code == EXIT_DOMAIN_FAILURE and out == "", f"an output file inside {folder} must be refused with no report, got {code} {out!r}"
    assert err.startswith(f"{RO4}: ") and RULE_TEXT[RO4] in err and "Fix:" in err, f"the refusal must name {RO4} with its rule and a fix, got {err!r}"
    assert changes_between(before, file_hashes_of(folder)) == NO_CHANGE, f"the refused audit changed {folder}"
    assert not Path(output).exists(), f"the refused audit created {output}"
    return err


def test_RO4_an_output_file_inside_the_audited_folder_is_refused_at_the_cli_with_ro4(tmp_path, capsys):
    copy = copy_audit_fixture(tmp_path, PLUGIN_REPO)
    direct = refused_output_audit(capsys, copy, copy / OUTPUT_FOLDER / REPORT_FILE)
    dotted = refused_output_audit(capsys, copy, copy / "plugin" / ".." / REPORT_FILE)
    assert str(copy.resolve()) in direct and str(copy.resolve()) in dotted, f"each refusal must name the audited folder {copy.resolve()}, got {direct!r} and {dotted!r}"


def test_an_output_file_reached_through_a_symlink_into_the_audited_folder_is_refused(tmp_path, capsys):
    copy = copy_audit_fixture(tmp_path, PLUGIN_REPO)
    (tmp_path / OUTPUT_FOLDER).symlink_to(copy, target_is_directory=True)
    refusal = refused_output_audit(capsys, copy, tmp_path / OUTPUT_FOLDER / REPORT_FILE)
    assert str(copy.resolve()) in refusal, f"the refusal must name the audited folder {copy.resolve()} behind the symlink, got {refusal!r}"


def test_an_output_file_under_another_letter_case_follows_the_file_system(tmp_path, capsys):
    copy = copy_audit_fixture(tmp_path, PLUGIN_REPO)
    variant = tmp_path / OTHER_CASE
    if variant.exists():
        refused_output_audit(capsys, copy, variant / REPORT_FILE)
    else:
        code, _, err = audit_to_file(capsys, copy, variant / REPORT_FILE)
        assert code == EXIT_OK and (variant / REPORT_FILE).is_file(), f"{variant} is another folder on a case-sensitive disk and must be allowed, got {code} {err!r}"


def test_an_output_file_outside_the_audited_folder_gets_the_same_report_and_the_folder_stays_equal(tmp_path, capsys):
    copy = copy_audit_fixture(tmp_path, PLUGIN_REPO)
    before = file_hashes_of(copy)
    output = tmp_path / OUTPUT_FOLDER / REPORT_FILE
    code, out, err = audit_to_file(capsys, copy, output)
    assert code == EXIT_OK and err == "", f"the audit with an output file outside {copy} exited {code} with {err!r}"
    assert out and output.read_text() == out, f"the output file must hold the printed report, got {output.read_text()!r}"
    assert changes_between(before, file_hashes_of(copy)) == NO_CHANGE, f"the audit with {OUTPUT_OPTION} changed {copy}"


class ScanReached(Exception):
    pass


def reach_scan(_folder):
    raise ScanReached


def unwritable_output_audit(capsys, folder, output):
    before = file_hashes_of(folder)
    code, out, err = audit_to_file(capsys, folder, output)
    assert code == EXIT_DOMAIN_FAILURE and out == "", f"an output path that cannot be written must be refused with no report, got {code} {out!r}"
    assert err.startswith(f"{OUTPUT}: ") and RULE_TEXT[OUTPUT] in err and "Fix:" in err and "Traceback" not in err, f"the refusal must name {OUTPUT} with its rule and a fix, got {err!r}"
    assert changes_between(before, file_hashes_of(folder)) == NO_CHANGE, f"the refused audit changed {folder}"
    return err


def test_an_output_path_that_is_a_directory_is_refused_with_a_rule_and_a_fix(tmp_path, capsys):
    copy = copy_audit_fixture(tmp_path, PLUGIN_REPO)
    (tmp_path / OUTPUT_FOLDER).mkdir()
    refusal = unwritable_output_audit(capsys, copy, tmp_path / OUTPUT_FOLDER)
    assert str(tmp_path / OUTPUT_FOLDER) in refusal, f"the refusal must name the path, got {refusal!r}"


def test_an_output_path_under_a_regular_file_is_refused_with_a_rule_and_a_fix(tmp_path, capsys):
    copy = copy_audit_fixture(tmp_path, PLUGIN_REPO)
    (tmp_path / PLAIN_FILE).write_text("not a folder\n")
    refusal = unwritable_output_audit(capsys, copy, tmp_path / PLAIN_FILE / REPORT_FILE)
    assert (tmp_path / PLAIN_FILE).read_text() == "not a folder\n", f"the refused audit changed the plain file, got {refusal!r}"


def test_the_inside_check_runs_before_the_scan(tmp_path):
    copy = copy_audit_fixture(tmp_path, PLUGIN_REPO)
    with pytest.raises(PipelineRefused) as refused:
        audit_and_save(tmp_path, copy.name, str(copy / OUTPUT_FOLDER / REPORT_FILE), build=reach_scan)
    assert refused.value.rule == RO4, f"the refusal must come before the scan and name {RO4}, got {refused.value.rule}"
    with pytest.raises(ScanReached):
        audit_and_save(tmp_path, copy.name, str(tmp_path / OUTPUT_FOLDER / REPORT_FILE), build=reach_scan)
    assert not (tmp_path / OUTPUT_FOLDER).exists(), f"the scan failed, so no output may exist under {tmp_path}"


@pytest.mark.parametrize("name", FIXTURE_NAMES)
def test_the_report_holds_the_sections_of_the_audit_story_in_order(tmp_path, capsys, name):
    report = audit_by_cli(capsys, copy_audit_fixture(tmp_path, name))
    positions = [report.find(section) for section in STORY_SECTIONS]
    assert -1 not in positions, f"the report of {name} lacks one of {STORY_SECTIONS}: positions {positions}"
    assert positions == sorted(positions), f"the sections of {name} are out of order: {positions}"


def test_a_plugin_repo_report_lists_its_components_and_not_zero(tmp_path, capsys):
    report = audit_by_cli(capsys, copy_audit_fixture(tmp_path, PLUGIN_REPO))
    components = report.split("## Components")[1].split("## Usage")[0]
    rows = COMPONENT_ROW.findall(components)
    summary = COMPONENT_SUMMARY.search(components)
    assert summary and int(summary.group(1)) == len(rows) > 0, f"the plugin repo must list its components, got {components!r}"
    assert PLUGIN_KINDS <= {kind.split()[-1] for kind in rows}, f"the plugin repo report lacks kinds of {PLUGIN_KINDS}, got {sorted(rows)}"
