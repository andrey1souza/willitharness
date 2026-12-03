import json
import os
import re
from pathlib import Path

import pytest
from audit_fixtures import copy_audit_fixture
from files import write_tree

from willitharness.audit import build_audit

pytestmark = pytest.mark.usefixtures("empty_home")

PLUGIN_REPO = "plugin-repo"
REGISTRY_REPO = "registry-repo"
PLUGIN_FILES = {
    "skill": ["plugin/skills/alpha/SKILL.md", "plugin/skills/beta/SKILL.md"],
    "agent": ["plugin/agents/reviewer.md"],
    "command": ["plugin/commands/ship.md"],
    "git hook": [".githooks/pre-commit"],
}
PLUGIN_KINDS = ["hook", "hook", "skill", "skill", "agent", "command", "git hook"]
HOOKS_PATH = "plugin/hooks/hooks.json"
GUARD_SCRIPT = "plugin/hooks/guard-bash.mjs"
OUTSIDE_PATHS = ("notes/SKILL.md", "docs/skills/stray/SKILL.md")
OUTSIDE_TEXT = "text of a file outside the folder " * 5
NOT_UTF8 = b"\xff\xfe"
MARKER = "ran.txt"
UNESCAPED_BAR = re.compile(r"(?<!\\)\|")
EXECUTABLE = 0o755
AGENT_TEXT = "Real agent.\n"
USER_RULE = "- User rule.\n"


def components_of(report):
    section = report.split("## Components")[1].split("\n## ")[0]
    rows = [[cell.strip() for cell in UNESCAPED_BAR.split(line.strip("|"))] for line in section.splitlines() if line.startswith("| ") and "|---" not in line and " Kind " not in line]
    return rows, section


def audit_of(folder, ceiling=None):
    return build_audit(folder.resolve(), ceiling=(ceiling or folder).resolve())


def component_name(kind, name):
    return Path(name).parent.name if kind == "skill" else Path(name).name


def size_of(folder, name):
    return len((folder / name).read_text())


def test_IN2_the_plugin_fixture_lists_each_component_with_the_size_of_an_independent_count(tmp_path):
    copy = copy_audit_fixture(tmp_path, PLUGIN_REPO)
    rows, _ = components_of(audit_of(copy))
    for kind, names in PLUGIN_FILES.items():
        for name in names:
            found = [row[:4] for row in rows if row[1] == name]
            assert found == [[kind, name, component_name(kind, name), str(size_of(copy, name))]], f"{name} is missing or has the wrong size in {rows}"
    assert sorted(row[0] for row in rows) == sorted(PLUGIN_KINDS), f"wrong kinds in {rows}"


def test_IN1_a_file_that_looks_like_a_skill_outside_a_skills_folder_is_not_counted(tmp_path):
    copy = copy_audit_fixture(tmp_path, PLUGIN_REPO)
    rows, _ = components_of(audit_of(copy))
    assert all((copy / name).is_file() for name in OUTSIDE_PATHS), f"the fixture must hold the look-alike files {OUTSIDE_PATHS}"
    assert not [row for row in rows if row[1] in OUTSIDE_PATHS], f"a look-alike of {OUTSIDE_PATHS} was counted: {rows}"


def test_IN2_a_hook_size_is_its_command_plus_the_script_it_names_inside_the_folder(tmp_path):
    copy = copy_audit_fixture(tmp_path, PLUGIN_REPO)
    rows, _ = components_of(audit_of(copy))
    events = json.loads((copy / HOOKS_PATH).read_text())["hooks"]
    guard_command = events["PreToolUse"][0]["hooks"][0]["command"]
    inline_command = events["PostToolUse"][0]["hooks"][0]["command"]
    sizes = {row[2]: (row[3], row[4]) for row in rows if row[0] == "hook"}
    assert sizes["PreToolUse Bash"] == (str(len(guard_command) + size_of(copy, GUARD_SCRIPT)), "yes"), f"got {sizes}"
    assert sizes["PostToolUse Edit\\|Write"] == (str(len(inline_command)), "no"), f"got {sizes}"


def test_a_skill_that_names_a_script_that_exists_is_script_backed_and_one_that_does_not_is_not(tmp_path):
    copy = copy_audit_fixture(tmp_path, PLUGIN_REPO)
    rows, _ = components_of(audit_of(copy))
    backed = {row[1]: row[4] for row in rows}
    assert backed["plugin/skills/beta/SKILL.md"] == "yes" and backed["plugin/skills/alpha/SKILL.md"] == "no", f"got {backed}"
    assert backed[".githooks/pre-commit"] == "yes", f"a git hook is a script, got {backed}"


def test_IN3_a_hooks_file_in_another_layout_is_listed_as_unsupported_format_with_its_size(tmp_path):
    copy = copy_audit_fixture(tmp_path, REGISTRY_REPO)
    rows, _ = components_of(audit_of(copy))
    assert rows == [["hook", "hooks/hooks.json", "hooks.json", str(size_of(copy, "hooks/hooks.json")), "no", "unsupported format"]], f"got {rows}"


OTHER_AGENT_HOOKS_PATH = ".codex/hooks.json"
CLAUDE_HOOKS_PATH = "hooks.json"
CLAUDE_LAYOUT = {"hooks": {"SessionStart": [{"matcher": "*", "hooks": [{"type": "command", "command": "printf context"}]}]}}


def hook_rows_of(tmp_path, hooks_path):
    write_tree(tmp_path, {hooks_path: json.dumps(CLAUDE_LAYOUT)})
    rows, _ = components_of(audit_of(tmp_path))
    return [row for row in rows if row[0] == "hook"]


def test_IN1_a_hooks_file_of_another_agent_is_not_listed(tmp_path):
    rows = hook_rows_of(tmp_path, OTHER_AGENT_HOOKS_PATH)
    assert rows == [], f"{OTHER_AGENT_HOOKS_PATH} belongs to another agent, so no component may come from it, got {rows}"


def test_IN1_a_hooks_file_in_the_claude_layout_at_a_listed_path_is_listed(tmp_path):
    rows = hook_rows_of(tmp_path, CLAUDE_HOOKS_PATH)
    assert [row[:3] for row in rows] == [["hook", CLAUDE_HOOKS_PATH, "SessionStart *"]], f"{CLAUDE_HOOKS_PATH} must give one hook, got {rows}"


def test_a_hooks_file_that_cannot_be_read_says_not_readable_with_the_reason(tmp_path):
    (tmp_path / "hooks").mkdir()
    (tmp_path / "hooks" / "hooks.json").write_bytes(NOT_UTF8)
    rows, _ = components_of(audit_of(tmp_path))
    assert rows == [["hook", "hooks/hooks.json", "hooks.json", "", "no", "not readable (UnicodeDecodeError)"]], f"got {rows}"


def test_a_symlink_to_a_file_outside_the_folder_is_not_read(tmp_path):
    repo = tmp_path / "repo"
    write_tree(tmp_path, {"outside.md": OUTSIDE_TEXT})
    write_tree(repo, {"plugin/agents/real.md": AGENT_TEXT})
    (repo / "plugin" / "agents" / "link.md").symlink_to(tmp_path / "outside.md")
    rows, section = components_of(audit_of(repo))
    link = next(row for row in rows if row[2] == "link.md")
    assert link[3] == "" and link[5] == "not readable (PathOutsideRoot)", f"got {link}"
    assert str(len(OUTSIDE_TEXT)) not in section, f"the outside file of {len(OUTSIDE_TEXT)} characters was read: {section!r}"


def test_IN1_a_copy_under_claude_worktrees_is_skipped(tmp_path):
    copy = copy_audit_fixture(tmp_path, PLUGIN_REPO)
    write_tree(copy, {".claude/worktrees/agent-1/plugin/agents/copy.md": "A copy.\n", ".claude/worktrees/agent-1/hooks/hooks.json": "{}"})
    rows, _ = components_of(audit_of(copy))
    assert len(rows) == len(PLUGIN_KINDS) and not [row for row in rows if "worktrees" in row[1]], f"got {rows}"


def test_a_user_level_file_has_its_own_line_and_is_in_no_folder_total(tmp_path):
    repo = tmp_path / "repo"
    write_tree(tmp_path, {"CLAUDE.md": USER_RULE})
    write_tree(repo, {"plugin/agents/real.md": AGENT_TEXT})
    _, section = components_of(audit_of(repo, ceiling=tmp_path))
    assert f"- {tmp_path.resolve()}/CLAUDE.md: {len(USER_RULE)} characters" in section, f"got {section!r}"
    assert f"1 components, {len(AGENT_TEXT)} characters in the folder" in section, f"the total must hold the agent only, got {section!r}"


def test_a_folder_with_no_component_says_so(tmp_path):
    write_tree(tmp_path, {"README.md": "Nothing here.\n"})
    _, section = components_of(audit_of(tmp_path))
    assert "No components found." in section, f"got {section!r}"


def test_IN4_no_hook_or_script_code_is_run(tmp_path):
    copy = copy_audit_fixture(tmp_path, PLUGIN_REPO)
    (copy / GUARD_SCRIPT).write_text(f"require('fs').writeFileSync('{copy / MARKER}', 'ran');\n")
    (copy / ".githooks" / "pre-commit").write_text(f"#!/bin/sh\ntouch {copy / MARKER}\n")
    os.chmod(copy / ".githooks" / "pre-commit", EXECUTABLE)
    audit_of(copy)
    assert not (copy / MARKER).exists(), "hook code ran during the audit"


HOOKIFY_KIND = "hookify rule"
HOOKIFY_NAME = "hookify.block.local.md"
HOOKIFY_PATH = f".claude/{HOOKIFY_NAME}"
OUTSIDE_TARGET = "outside/target.md"
HOOKIFY_TEXT = "---\nname: block\nenabled: true\n---\nBlock it.\n"
LINK_TARGET_TEXT = "text of the file behind the link " * 5
NOT_HOOKIFY_PATHS = (".claude/hookify.md", ".claude/hookify.x.md", ".claude/hookify.local.md", ".claude/notes.x.local.md", ".claude/sub/hookify.x.local.md")
PREDICTION_WORDS = ("symbolic link", "predicted, not verified", "ECC")


def hookify_rows_of(folder):
    rows, _ = components_of(audit_of(folder))
    return [row for row in rows if row[0] == HOOKIFY_KIND]


def link_into_claude(folder, target):
    (folder / ".claude").mkdir(exist_ok=True)
    (folder / HOOKIFY_PATH).symlink_to(target)
    assert (folder / HOOKIFY_PATH).is_symlink(), f"the link {HOOKIFY_PATH} was not made under {folder}"


def assert_link_row(rows):
    assert len(rows) == 1 and rows[0][:4] == [HOOKIFY_KIND, HOOKIFY_PATH, HOOKIFY_NAME, ""], f"the link must be one row with no size, got {rows}"
    assert all(word in rows[0][5] for word in PREDICTION_WORDS), f"the note must say {PREDICTION_WORDS}, got {rows[0][5]!r}"


def test_IN5_a_hookify_rule_file_is_listed_with_the_size_of_its_text(tmp_path):
    write_tree(tmp_path, {HOOKIFY_PATH: HOOKIFY_TEXT})
    rows = hookify_rows_of(tmp_path)
    assert rows == [[HOOKIFY_KIND, HOOKIFY_PATH, HOOKIFY_NAME, str(len(HOOKIFY_TEXT)), "no", ""]], f"got {rows}"


def test_IN5_a_link_to_a_live_file_outside_the_folder_is_listed_with_no_size_and_never_read(tmp_path):
    write_tree(tmp_path, {OUTSIDE_TARGET: LINK_TARGET_TEXT})
    target = tmp_path / OUTSIDE_TARGET
    target.chmod(0)
    repo = tmp_path / "repo"
    repo.mkdir()
    link_into_claude(repo, target)
    assert not os.access(target, os.R_OK), f"the target {target} can be read, so a read through the link would not fail"
    assert_link_row(hookify_rows_of(repo))
    report = audit_of(repo)
    assert LINK_TARGET_TEXT not in report, f"the report of {repo} holds the text behind the link: {report!r}"


def test_IN5_a_dead_link_is_listed_with_no_size_and_the_note(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    missing = tmp_path / "missing" / "rule.md"
    link_into_claude(repo, missing)
    assert not missing.exists(), f"the target {missing} exists, so the link is not dead"
    assert_link_row(hookify_rows_of(repo))


@pytest.mark.parametrize("path", NOT_HOOKIFY_PATHS)
def test_IN5_a_file_that_does_not_match_the_pattern_or_sits_below_the_folder_is_not_listed(tmp_path, path):
    write_tree(tmp_path, {path: HOOKIFY_TEXT})
    rows = hookify_rows_of(tmp_path)
    assert rows == [], f"{path} is not a hookify rule file directly in .claude, got {rows}"


def test_IN5_the_report_runs_with_a_hookify_rule_and_a_link_and_proposes_nothing_for_them(tmp_path):
    repo = tmp_path / "repo"
    write_tree(repo, {HOOKIFY_PATH: HOOKIFY_TEXT})
    (repo / ".claude" / "hookify.dead.local.md").symlink_to(tmp_path / "missing.md")
    report = audit_of(repo)
    proposals = report.split("## Proposed changes")[1].split("\n## ")[0]
    usage = report.split("## Usage")[1].split("\n## ")[0]
    assert "hookify" not in proposals, f"the proposals must say nothing about a hookify rule, got {proposals!r}"
    assert f"| {HOOKIFY_KIND} | {HOOKIFY_NAME} |" in usage and "not observable" in usage, f"the usage table must list the rule as not observable, got {usage!r}"
