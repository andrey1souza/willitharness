import json
import re
import tempfile
from pathlib import Path

from audit_fixtures import copy_audit_fixture, file_hashes_of
from cli_runner import run_cli
from files import write_tree
from transcripts import SECRET, VERSION_NEW, agent_call, hook_run_line, listing_line, skill_call, slash_line, stamp, write_session

from willitharness.audit import build_audit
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
