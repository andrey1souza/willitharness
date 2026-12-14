import json
import re
import tempfile
from pathlib import Path

import pytest
from audit_fixtures import copy_audit_fixture, file_hashes_of
from cli_runner import run_cli
from files import write_tree
from transcripts import SECRET, VERSION_NEW, agent_call, hook_run_line, listing_line, skill_call, slash_line, stamp, write_session

from willitharness.audit import build_audit
from willitharness.plugin_state import enabled_flags, plugin_name
from willitharness.usage import encoded_folder_name, is_temp_folder_name, read_folders, temp_prefixes, usage_lines

VERSION_OLD = "2.1.300"
REPO_NAME = "myrepo"
OTHER_PROJECT = "-elsewhere-other"
REAL_FOLDER = "-Users-someone-Develop-app"
TEMP_FOLDERS = ("-tmp", "-tmp-agent-run", "-private-tmp-agent-run", "-private-var-folders-ab-cd-T-willitharness-run-1", "-var-folders-ab-cd-T-run")
MACHINE_TEMP = "/srv/machine-temp"
OTHER_MACHINE_TEMP = "/srv/other-temp"
SCRATCH_TEMP = "/srv/scratch"
UNRELATED_REPO = "/work/app"
NEAR_TEMP_FOLDER = "-private-tmpfoo-x"
EXIT_OK = 0
SKILL_BODY = "Skill text.\n"
HOOKS = {"hooks": {"PreToolUse": [{"matcher": "Bash", "hooks": [{"type": "command", "command": "python3 guard.py"}]}]}}
REPO_FILES = {
    "plugin/skills/alpha/SKILL.md": SKILL_BODY,
    ".claude/skills/local/SKILL.md": SKILL_BODY,
    ".claude/skills/idle/SKILL.md": SKILL_BODY,
    ".claude/agents/reviewer.md": SKILL_BODY,
    ".claude/commands/ship.md": SKILL_BODY,
    ".githooks/pre-commit": "#!/bin/sh\n",
    ".claude/hooks.json": json.dumps(HOOKS),
}
CALLS = slice(2, 3)
NUMBERS = slice(2, 7)


def make_repo(tmp_path):
    repo = tmp_path / REPO_NAME
    repo.mkdir()
    write_tree(repo, REPO_FILES)
    return repo.resolve()


def homes_of(home):
    return (home / ".claude" / "projects", home / ".claude-thoughtworks" / "projects")


def usage_of(tmp_path, repo, sessions):
    home = tmp_path / "home"
    for folder, session, lines in sessions:
        write_session(home, folder, session, lines)
    return "\n".join(usage_lines(repo, homes_of(home)))


def row_of(report, name):
    rows = [line for line in report.splitlines() if line.startswith("| ") and f"| {name} |" in line]
    assert len(rows) == 1, f"expected one row for {name}, got {rows} in {report}"
    return [cell.strip() for cell in rows[0].strip("|").split("|")]


def test_US1_counts_by_kind_with_first_last_and_sessions(tmp_path):
    repo = make_repo(tmp_path)
    own = encoded_folder_name(repo)
    report = usage_of(tmp_path, repo, [
        (own, "s1", [skill_call("toolu_1", "local", 1), skill_call("toolu_2", "local", 3), slash_line("local", 4), agent_call("toolu_3", "reviewer", 2)]),
        (own, "s2", [skill_call("toolu_4", "local", 5), slash_line("ship", 6), hook_run_line("toolu_h1", "PreToolUse:Bash", 2), hook_run_line("toolu_h2", "PreToolUse:Bash", 7)]),
    ])
    expected = {
        "local": ["3", "1", stamp(1), stamp(5), "2"],
        "reviewer.md": ["1", "0", stamp(2), stamp(2), "1"],
        "ship.md": ["0", "1", stamp(6), stamp(6), "1"],
        "PreToolUse Bash": ["2", "0", stamp(2), stamp(7), "1"],
    }
    for name, numbers in expected.items():
        assert row_of(report, name)[NUMBERS] == numbers, f"row of {name}: {row_of(report, name)}, expected {numbers}"


def test_a_tool_listing_line_is_not_a_call(tmp_path):
    repo = make_repo(tmp_path)
    report = usage_of(tmp_path, repo, [(encoded_folder_name(repo), "s1", [listing_line(1), skill_call("toolu_1", "local", 2)])])
    assert row_of(report, "local")[CALLS] == ["1"], f"a listing counted as a call: {row_of(report, 'local')}"


def test_US4_a_line_that_is_not_json_is_one_unreadable_line_and_the_run_goes_on(tmp_path):
    repo = make_repo(tmp_path)
    report = usage_of(tmp_path, repo, [(encoded_folder_name(repo), "s1", ["not json {", skill_call("toolu_1", "local", 2), "[1, 2]"])])
    assert row_of(report, "local")[CALLS] == ["1"], f"the run stopped at the bad line: {report}"
    assert "2 unreadable lines" in report, f"the bad lines are not counted: {report}"


def test_a_call_id_that_repeats_counts_once(tmp_path):
    repo = make_repo(tmp_path)
    report = usage_of(tmp_path, repo, [(encoded_folder_name(repo), "s1", [skill_call("toolu_1", "local", 2), skill_call("toolu_1", "local", 2)])])
    assert row_of(report, "local")[CALLS] == ["1"], f"a repeated id counted twice: {row_of(report, 'local')}"


def test_US3_the_report_never_holds_message_text(tmp_path):
    repo = make_repo(tmp_path)
    own = encoded_folder_name(repo)
    report = usage_of(tmp_path, repo, [(own, "s1", [skill_call("toolu_1", "local", 2), slash_line("ship", 3), hook_run_line("toolu_h", "PreToolUse:Bash", 4), listing_line(5), "broken " + SECRET])])
    audit = build_audit(repo, ceiling=repo, homes=homes_of(tmp_path / "home"))
    assert SECRET not in report, f"the usage report holds planted message text: {report}"
    assert SECRET not in audit, f"the audit holds planted message text: {audit}"


def test_US2_a_component_with_no_calls_is_unobserved_and_never_unused(tmp_path):
    repo = make_repo(tmp_path)
    own = encoded_folder_name(repo)
    report = usage_of(tmp_path, repo, [(own, "s1", [skill_call("toolu_1", "local", 2)]), (own, "s2", [skill_call("toolu_2", "local", 4)])])
    assert f"unobserved in 2 sessions ({stamp(2)} to {stamp(4)})" in row_of(report, "idle")[-1], f"got {row_of(report, 'idle')}"
    assert "unused" not in report.lower(), f"the report says unused while MIN_USAGE_SESSIONS has no value: {report}"


def test_a_hook_matcher_that_is_not_a_regex_does_not_stop_the_audit(tmp_path):
    repo = tmp_path / REPO_NAME
    repo.mkdir()
    hooks = {"hooks": {"PreToolUse": [{"matcher": matcher, "hooks": [{"type": "command", "command": "python3 guard.py"}]} for matcher in ("*", "Bash(")]}}
    write_tree(repo, {".claude/hooks.json": json.dumps(hooks)})
    repo = repo.resolve()
    report = usage_of(tmp_path, repo, [(encoded_folder_name(repo), "s1", [hook_run_line("toolu_h1", "PreToolUse:Bash", 2)])])
    assert row_of(report, "PreToolUse *")[NUMBERS][0] == "1", f"a matcher of * must match every tool: {row_of(report, 'PreToolUse *')}"
    assert row_of(report, "PreToolUse Bash(")[NUMBERS][0] == "0", f"a matcher that is not a regex must match nothing: {row_of(report, 'PreToolUse Bash(')}"


def test_a_git_hook_is_not_observable(tmp_path):
    repo = make_repo(tmp_path)
    report = usage_of(tmp_path, repo, [(encoded_folder_name(repo), "s1", [skill_call("toolu_1", "local", 2)])])
    assert row_of(report, "pre-commit")[-1] == "not observable", f"got {row_of(report, 'pre-commit')}"


def test_US1_a_plugin_skill_counts_in_every_folder_and_a_repo_skill_only_in_its_own(tmp_path):
    repo = make_repo(tmp_path)
    report = usage_of(tmp_path, repo, [
        (encoded_folder_name(repo), "s1", [skill_call("toolu_1", "local", 2), skill_call("toolu_2", "plug:alpha", 2)]),
        (OTHER_PROJECT, "s2", [skill_call("toolu_3", "local", 3), skill_call("toolu_4", "plug:alpha", 3), skill_call("toolu_5", "alpha", 4)]),
    ])
    assert row_of(report, "local")[CALLS] == ["1"], f"a repo skill counted another project: {row_of(report, 'local')}"
    assert row_of(report, "alpha")[CALLS] == ["3"], f"a plugin skill missed another project: {row_of(report, 'alpha')}"
    assert "Inferred" in report, f"the repo scope rule must be marked Inferred: {report}"


def test_the_run_lists_folders_read_and_not_read_versions_and_window(tmp_path):
    repo = make_repo(tmp_path)
    home = tmp_path / "home"
    cursor = home / ".cursor" / "projects"
    cursor.mkdir(parents=True)
    old = skill_call("toolu_1", "local", 2).replace(VERSION_NEW, VERSION_OLD)
    write_session(home, encoded_folder_name(repo), "s1", [old, skill_call("toolu_2", "local", 6)])
    report = "\n".join(usage_lines(repo, (*homes_of(home), cursor)))
    expected = (
        f"read: {home / '.claude' / 'projects'}",
        f"not read: {home / '.claude-thoughtworks' / 'projects'} (folder not found)",
        f"not read: {cursor} (not Claude Code transcripts)",
        f"oldest {stamp(2)}, newest {stamp(6)}",
        f"versions {VERSION_OLD}, {VERSION_NEW}",
    )
    missing = [text for text in expected if text not in report]
    assert not missing, f"the report lacks {missing}: {report}"


def test_the_audit_has_a_usage_section_and_writes_nothing(tmp_path, capsys, monkeypatch):
    repo = copy_audit_fixture(tmp_path, "plugin-repo")
    home = tmp_path / "home"
    write_session(home, encoded_folder_name(repo.resolve()), "s1", [skill_call("toolu_1", "alpha", 2)])
    monkeypatch.setenv("HOME", str(home))
    before = (file_hashes_of(repo), file_hashes_of(home))
    code, out, err = run_cli(capsys, ["audit", str(repo)])
    assert code == EXIT_OK and err == "", f"got {code} {err!r}"
    assert re.search(r"## Components.*## Usage.*## Rules", out, re.DOTALL), f"the Usage section is missing or out of order: {out}"
    assert row_of(out.split("## Usage")[1], "alpha")[CALLS] == ["1"], f"the audit did not read the planted session: {out}"
    assert (file_hashes_of(repo), file_hashes_of(home)) == before, f"the audit wrote to the repo or to the transcript folder: {before}"


def left_out_line(count):
    return f"left out: {count} sessions that ran in temp folders"


def test_US5_a_session_in_a_temp_folder_is_not_counted_and_the_report_counts_it(tmp_path):
    repo = make_repo(tmp_path)
    sessions = [(encoded_folder_name(repo), "s0", [skill_call("toolu_0", "plug:alpha", 2)])]
    sessions += [(folder, f"s{number}", [skill_call(f"toolu_{number}", "plug:alpha", 3)]) for number, folder in enumerate(TEMP_FOLDERS, start=1)]
    report = usage_of(tmp_path, repo, sessions)
    assert row_of(report, "alpha")[CALLS] == ["1"], f"a temp folder session counted as use: {row_of(report, 'alpha')}"
    assert left_out_line(len(TEMP_FOLDERS)) in report, f"the report does not count the {len(TEMP_FOLDERS)} left out sessions: {report}"


def test_US5_a_folder_that_only_starts_like_a_temp_folder_is_counted(tmp_path):
    repo = make_repo(tmp_path)
    report = usage_of(tmp_path, repo, [(NEAR_TEMP_FOLDER, "s1", [skill_call("toolu_1", "plug:alpha", 2)])])
    assert row_of(report, "alpha")[CALLS] == ["1"], f"{NEAR_TEMP_FOLDER} was taken for a temp folder: {row_of(report, 'alpha')}"
    assert left_out_line(0) in report, f"the report left out a session of {NEAR_TEMP_FOLDER}: {report}"


def test_US5_the_audited_folder_is_counted_even_when_it_lives_in_a_temp_folder(tmp_path):
    repo = make_repo(tmp_path)
    own = encoded_folder_name(repo)
    assert own.startswith(encoded_folder_name(Path(tempfile.gettempdir()).resolve())), f"the test needs a repo inside the temp folder, got {own}"
    report = usage_of(tmp_path, repo, [(own, "s1", [skill_call("toolu_1", "local", 2)])])
    assert row_of(report, "local")[CALLS] == ["1"], f"the audited folder {own} was left out: {row_of(report, 'local')}"
    assert left_out_line(0) in report, f"the report left out the session of {own}: {report}"


def test_US5_a_folder_of_a_real_project_is_counted(tmp_path):
    repo = make_repo(tmp_path)
    report = usage_of(tmp_path, repo, [(REAL_FOLDER, "s1", [skill_call("toolu_1", "plug:alpha", 2)])])
    assert row_of(report, "alpha")[CALLS] == ["1"], f"{REAL_FOLDER} was left out: {row_of(report, 'alpha')}"
    assert left_out_line(0) in report, f"the report left out a session of {REAL_FOLDER}: {report}"


def test_US5_the_temp_folder_of_the_machine_is_a_temp_folder():
    machine_folder = encoded_folder_name(Path(MACHINE_TEMP)) + "-run"
    assert is_temp_folder_name(machine_folder, temp_prefixes(Path(MACHINE_TEMP))), f"{machine_folder} is not a temp folder of {MACHINE_TEMP}"
    assert not is_temp_folder_name(machine_folder, temp_prefixes(Path(OTHER_MACHINE_TEMP))), f"{machine_folder} is a temp folder of {OTHER_MACHINE_TEMP}"


def test_US5_read_folders_leaves_out_a_session_in_the_temp_folder_of_the_machine(tmp_path):
    home = tmp_path / "home"
    write_session(home, encoded_folder_name(Path(SCRATCH_TEMP)) + "-run", "s1", [skill_call("toolu_1", "plug:alpha", 2)])
    saved = tempfile.tempdir
    tempfile.tempdir = SCRATCH_TEMP
    try:
        reading = read_folders(Path(UNRELATED_REPO), homes_of(home))
    finally:
        tempfile.tempdir = saved
    assert len(reading.left_out) == 1, f"the session in {SCRATCH_TEMP} was not left out: {reading.left_out}"


def test_US5_the_audit_command_leaves_out_temp_sessions(tmp_path, capsys, monkeypatch):
    repo = copy_audit_fixture(tmp_path, "plugin-repo")
    home = tmp_path / "home"
    write_session(home, encoded_folder_name(repo.resolve()), "s1", [skill_call("toolu_1", "alpha", 2)])
    write_session(home, REAL_FOLDER, "s2", [skill_call("toolu_2", "alpha", 3)])
    for number, folder in enumerate(TEMP_FOLDERS, start=3):
        write_session(home, folder, f"s{number}", [skill_call(f"toolu_{number}", "alpha", 4)])
    monkeypatch.setenv("HOME", str(home))
    code, out, err = run_cli(capsys, ["audit", str(repo)])
    assert code == EXIT_OK and err == "", f"got {code} {err!r}"
    usage = out.split("## Usage")[1]
    assert row_of(usage, "alpha")[CALLS] == ["2"], f"the audit counted a temp folder session: {row_of(usage, 'alpha')}"
    assert left_out_line(len(TEMP_FOLDERS)) in usage, f"the audit does not count the left out sessions: {usage}"


PLUGIN_NAME = "plug"
PLUGIN_MANIFEST_PATH = "plugin/.claude-plugin/plugin.json"
PLUGIN_HOOKS = {"hooks": {"PreToolUse": [{"matcher": "Edit", "hooks": [{"type": "command", "command": "python3 guard.py"}]}]}}
PLUGIN_HOOK_NAME = "PreToolUse Edit"
DISABLED_NOTE = "plugin disabled in settings: it cannot run, so zero calls does not mean unused"
NOTE = -1
DUPLICATE_LINE = "Always name things by what they do and never by type."
LOCAL_RECOMMENDATION = "| skill | .claude/skills/local/SKILL.md | Keep | free signal, not measured |"
NO_COUNTS = ["", "", "", "", ""]
ALPHA_RECOMMENDATION = "| skill | plugin/skills/alpha/SKILL.md | {value} | {basis} |"
SETTINGS_THAT_DO_NOT_DISABLE = {
    "missing": None,
    "not json": "{not json",
    "not an object": "[]",
    "no plugin key": json.dumps({"model": "x"}),
    "plugins not an object": json.dumps({"enabledPlugins": ["plug@market"]}),
    "enabled": json.dumps({"enabledPlugins": {"plug@market": True}}),
    "other plugin disabled": json.dumps({"enabledPlugins": {"plug-two@market": False, "other@market": False}}),
    "flag is text": json.dumps({"enabledPlugins": {"plug@market": "false"}}),
    "flag is number": json.dumps({"enabledPlugins": {"plug@market": 0}}),
    "one marketplace enabled": json.dumps({"enabledPlugins": {"plug@market": False, "plug@other": True}}),
}
DISABLED_SETTINGS = json.dumps({"enabledPlugins": {"plug@market": False}})
ENABLED_SETTINGS = json.dumps({"enabledPlugins": {"plug@market": True}})
UNREADABLE_MANIFESTS = (None, "{not json", "[]", json.dumps({"version": "1"}), json.dumps({"name": 3}), json.dumps({"name": ""}))


def make_plugin_repo(tmp_path, manifest=json.dumps({"name": PLUGIN_NAME})):
    repo = make_repo(tmp_path)
    write_tree(repo, {"plugin/hooks/hooks.json": json.dumps(PLUGIN_HOOKS), **({} if manifest is None else {PLUGIN_MANIFEST_PATH: manifest})})
    return repo


def write_settings(home, config_folder, text):
    if text is not None:
        (home / config_folder).mkdir(parents=True, exist_ok=True)
        (home / config_folder / "settings.json").write_text(text)


def plugin_sessions(repo):
    return [
        (OTHER_PROJECT, "s1", [skill_call("toolu_1", "plug:alpha", 2), hook_run_line("toolu_h1", "PreToolUse:Edit", 3)]),
        (encoded_folder_name(repo), "s2", [skill_call("toolu_2", "local", 4)]),
    ]


def plugin_usage(tmp_path, repo, settings_by_folder):
    for config_folder, text in settings_by_folder.items():
        write_settings(tmp_path / "home", config_folder, text)
    return usage_of(tmp_path, repo, plugin_sessions(repo))


def test_US6_a_disabled_plugin_shows_no_counts_and_the_note_on_every_plugin_row(tmp_path):
    repo = make_plugin_repo(tmp_path)
    report = plugin_usage(tmp_path, repo, {".claude": DISABLED_SETTINGS})
    for name in ("alpha", PLUGIN_HOOK_NAME):
        row = row_of(report, name)
        assert row[NUMBERS] == NO_COUNTS and row[NOTE] == DISABLED_NOTE, f"the row of {name} of a disabled plugin is {row}. Fix: show no counts and the disabled note."
    local = row_of(report, "local")
    assert local[CALLS] == ["1"] and local[NOTE] == "", f"a disabled plugin changed the row of a repo skill: {local}"


def test_US6_the_second_config_folder_can_disable_the_plugin(tmp_path):
    repo = make_plugin_repo(tmp_path)
    report = plugin_usage(tmp_path, repo, {".claude-thoughtworks": DISABLED_SETTINGS})
    assert row_of(report, "alpha")[NOTE] == DISABLED_NOTE, f"the settings of .claude-thoughtworks were not read: {row_of(report, 'alpha')}"


def parser_that_recurses(text):
    raise RecursionError(f"planted: the parser cannot read {text!r}")


def test_US6_a_manifest_that_the_parser_cannot_read_gives_no_plugin_name(tmp_path):
    repo = make_plugin_repo(tmp_path)
    assert plugin_name(repo, Path(PLUGIN_MANIFEST_PATH)) == PLUGIN_NAME, f"the planted manifest of {repo} gave no name"
    assert plugin_name(repo, Path(PLUGIN_MANIFEST_PATH), parse=parser_that_recurses) is None, f"a manifest of {repo} that raises RecursionError must give no plugin name. Fix: catch RecursionError in plugin_name."


def test_US6_a_settings_file_that_the_parser_cannot_read_gives_no_flags(tmp_path):
    write_settings(tmp_path, ".claude", DISABLED_SETTINGS)
    assert enabled_flags(tmp_path / ".claude", PLUGIN_NAME) == [False], f"the planted settings of {tmp_path} gave no flag"
    assert enabled_flags(tmp_path / ".claude", PLUGIN_NAME, parse=parser_that_recurses) == [], f"a settings file of {tmp_path} that raises RecursionError must give no flags. Fix: catch RecursionError in enabled_flags."


def test_US6_a_disabled_flag_in_the_folder_of_another_tool_is_ignored(tmp_path):
    repo = make_plugin_repo(tmp_path)
    home = tmp_path / "home"
    write_settings(home, ".cursor", DISABLED_SETTINGS)
    reading = read_folders(repo, (home / ".cursor" / "projects",))
    assert not reading.plugin_disabled, f"the settings of {home / '.cursor'} disabled the plugin. Fix: read settings only from Claude folders."


def test_US6_a_disabled_plugin_skill_that_duplicates_a_line_of_another_file_is_undecided_because_no_edit_is_proposed(tmp_path, capsys, monkeypatch):
    repo = make_plugin_repo(tmp_path)
    write_tree(repo, {"CLAUDE.md": f"- {DUPLICATE_LINE}\n", "plugin/skills/alpha/SKILL.md": f"- {DUPLICATE_LINE}\n"})
    home = tmp_path / "home"
    write_settings(home, ".claude", DISABLED_SETTINGS)
    monkeypatch.setenv("HOME", str(home))
    code, out, err = run_cli(capsys, ["audit", str(repo)])
    assert code == EXIT_OK and err == "", f"got {code} {err!r}"
    assert row_of(out.split("## Usage")[1], "alpha")[NOTE] == DISABLED_NOTE, f"the plugin was not disabled: {out}"
    assert ALPHA_RECOMMENDATION.format(value="Undecided", basis="table policy") in out, f"a disabled plugin skill that duplicates a line must be Undecided, because the report proposes no edit for it. Fix: pass only proposed deletes as duplicates: {out}"


def test_US6_a_plugin_enabled_in_one_config_folder_counts_even_when_another_disables_it(tmp_path):
    repo = make_plugin_repo(tmp_path)
    report = plugin_usage(tmp_path, repo, {".claude": DISABLED_SETTINGS, ".claude-thoughtworks": ENABLED_SETTINGS})
    assert row_of(report, "alpha")[CALLS] == ["1"] and row_of(report, "alpha")[NOTE] == "", f"an enabled plugin was shown as disabled: {row_of(report, 'alpha')}"


@pytest.mark.parametrize("case", sorted(SETTINGS_THAT_DO_NOT_DISABLE))
def test_US6_settings_that_do_not_disable_the_plugin_leave_the_rows_as_before(tmp_path, case):
    repo = make_plugin_repo(tmp_path)
    report = plugin_usage(tmp_path, repo, {".claude": SETTINGS_THAT_DO_NOT_DISABLE[case]})
    alpha, hook = row_of(report, "alpha"), row_of(report, PLUGIN_HOOK_NAME)
    assert alpha[CALLS] == ["1"] and alpha[NOTE] == "", f"the case {case!r} changed the row of alpha: {alpha}"
    assert hook[CALLS] == ["1"] and hook[NOTE] == "", f"the case {case!r} changed the row of the plugin hook: {hook}"


@pytest.mark.parametrize("manifest", UNREADABLE_MANIFESTS)
def test_US6_a_plugin_with_no_readable_name_is_never_disabled(tmp_path, manifest):
    repo = make_plugin_repo(tmp_path, manifest)
    report = plugin_usage(tmp_path, repo, {".claude": DISABLED_SETTINGS})
    assert row_of(report, "alpha")[CALLS] == ["1"] and row_of(report, "alpha")[NOTE] == "", f"the manifest {manifest!r} gave a disabled plugin: {row_of(report, 'alpha')}"


def run_plugin_audit(tmp_path, capsys, monkeypatch, settings):
    repo = make_plugin_repo(tmp_path)
    home = tmp_path / "home"
    write_settings(home, ".claude", settings)
    for folder, session, lines in plugin_sessions(repo):
        write_session(home, folder, session, lines)
    monkeypatch.setenv("HOME", str(home))
    code, out, err = run_cli(capsys, ["audit", str(repo)])
    assert code == EXIT_OK and err == "", f"got {code} {err!r}"
    return out


def test_US6_the_audit_command_shows_the_note_and_does_not_recommend_from_a_free_signal_for_a_disabled_plugin(tmp_path, capsys, monkeypatch):
    out = run_plugin_audit(tmp_path, capsys, monkeypatch, DISABLED_SETTINGS)
    usage = out.split("## Usage")[1]
    assert row_of(usage, "alpha")[NOTE] == DISABLED_NOTE, f"the audit did not show the disabled note: {row_of(usage, 'alpha')}"
    assert ALPHA_RECOMMENDATION.format(value="Undecided", basis="table policy") in out, f"a disabled plugin skill is not Undecided: {out}"
    assert LOCAL_RECOMMENDATION in out, f"a disabled plugin changed the recommendation of a repo skill: {out}"


def test_US6_the_audit_command_keeps_an_enabled_plugin_skill_with_a_free_signal(tmp_path, capsys, monkeypatch):
    out = run_plugin_audit(tmp_path, capsys, monkeypatch, ENABLED_SETTINGS)
    usage = out.split("## Usage")[1]
    assert row_of(usage, "alpha")[CALLS] == ["1"] and row_of(usage, "alpha")[NOTE] == "", f"an enabled plugin changed: {row_of(usage, 'alpha')}"
    assert ALPHA_RECOMMENDATION.format(value="Keep", basis="free signal, not measured") in out, f"an enabled plugin skill with a call is not Keep: {out}"
