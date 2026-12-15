import json
import os
import re
from pathlib import Path

import pytest
from audit_fixtures import copy_audit_fixture
from files import write_tree

from willitharness.audit import build_audit
from willitharness.hook_code import module_closure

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


UNKNOWN_LAYOUT_REPO = "unknown-layout-repo"
SHARED_REPO = "shared-modules-repo"
LINK_REPO = "link-modules-repo"
ODD_REPO = "odd-modules-repo"
BOTH_KEYS_REPO = "both-keys-repo"
MOD_GUARD_REPO = "mod-guard-repo"
MOD_KIND = "mod module"
CODE_NOTE = "code size, not context cost"
HOOKS_FILE = "hooks/hooks.json"
CLAUDE_HOOKS_FILE = ".claude/hooks/hooks.json"
REGISTRY_FILES = ("hooks/register.ts", "hooks/first.ts", "hooks/deep.ts", "hooks/left.ts", "hooks/right.ts", "hooks/shared.ts", "hooks/lib/index.ts")
SHARED_FILES = ("hooks/one.ts", "hooks/two.ts", "hooks/common.ts")
HOOK_COMMAND = "echo checked"
OUTSIDE_CODE = "export const outside = 1;\n"
SUFFIXES = (".ts", ".tsx", ".js", ".mjs", ".cjs")
CYCLE_A = 'import { b } from "./b";\n'
CYCLE_B = 'import { a } from "./a";\n'
SENTENCE = "Always name things by what they do and never by type."
PKILL_GUARD_HOOKS = {"hooks": {"PreToolUse": [{"matcher": "Bash", "hooks": [{"type": "command", "command": "python3 guard.py pkill"}]}]}, "modules": ["./guard.ts"]}
GUARD_ENTRY_HEADING = "### Guard entry for CLAUDE.md:1"
OTHER_AGENT_LIMIT = "Claude Code only is audited. Files of other agents are listed, not audited."
MOD_GUARD_LIMIT = "A mod's code is not read by the guard check, so a rule that a mod enforces is not seen as guarded."
NOT_UTF8_MODULE = "hooks/bad.ts"


def mod_rows_of(folder):
    rows, _ = components_of(audit_of(folder))
    return [row for row in rows if row[0] == MOD_KIND]


def texts_of(closure):
    return list(closure.texts.values())


def union_size(folder, names):
    return sum(size_of(folder, name) for name in names)


def closure_of(root, files, specifier):
    write_tree(root, files)
    return module_closure(root, Path("."), specifier, {})


def test_IN3_a_hooks_file_with_neither_layout_is_listed_as_unsupported_format_with_its_size(tmp_path):
    copy = copy_audit_fixture(tmp_path, UNKNOWN_LAYOUT_REPO)
    rows, _ = components_of(audit_of(copy))
    assert rows == [["hook", HOOKS_FILE, "hooks.json", str(size_of(copy, HOOKS_FILE)), "no", "unsupported format"]], f"got {rows}"


def test_IN6_a_module_row_is_sized_by_the_union_of_its_relative_imports(tmp_path):
    copy = copy_audit_fixture(tmp_path, REGISTRY_REPO)
    rows = mod_rows_of(copy)
    expected = [[MOD_KIND, HOOKS_FILE, "./register.ts", str(union_size(copy, REGISTRY_FILES)), "yes", CODE_NOTE]]
    assert rows == expected, f"the import cycle, the diamond, the index file and the second level must count once each, and a dynamic import not at all: got {rows}"


def test_IN6_a_specifier_resolves_by_exact_name_then_suffix_then_index(tmp_path):
    exact = closure_of(tmp_path / "exact", {"m": "exact", "m.ts": "suffix"}, "./m")
    suffix = closure_of(tmp_path / "suffix", {"m.ts": "suffix", "m/index.ts": "index"}, "./m")
    assert (texts_of(exact), texts_of(suffix)) == (["exact"], ["suffix"]), f"got {exact} and {suffix}"
    for number, extension in enumerate(SUFFIXES):
        by_suffix = closure_of(tmp_path / f"suffix{number}", {f"m{extension}": extension}, "./m")
        by_index = closure_of(tmp_path / f"index{number}", {f"m/index{extension}": extension}, "./m")
        assert (texts_of(by_suffix), texts_of(by_index)) == ([extension], [extension]), f"{extension} must resolve by suffix and by index file: got {by_suffix} and {by_index}"


def test_IN6_an_import_cycle_ends_and_counts_each_file_once(tmp_path):
    closure = closure_of(tmp_path, {"a.ts": CYCLE_A, "b.ts": CYCLE_B}, "./a")
    assert sorted(texts_of(closure)) == sorted([CYCLE_A, CYCLE_B]), f"a imports b and b imports a, so each file counts once: got {closure}"


def test_IN6_a_file_reached_by_two_modules_is_counted_once_and_a_repeated_module_is_already_counted(tmp_path):
    copy = copy_audit_fixture(tmp_path, SHARED_REPO)
    rows = [row for row in mod_rows_of(copy) if row[1] == HOOKS_FILE]
    sizes = [int(row[3]) for row in rows]
    assert sizes == [union_size(copy, ("hooks/one.ts", "hooks/common.ts")), size_of(copy, "hooks/two.ts"), 0], f"the shared file must count in the first row only: got {rows}"
    assert sum(sizes) == union_size(copy, SHARED_FILES), f"the rows must add up to the union of the files: got {sizes}"
    assert [row[5] for row in rows] == [CODE_NOTE, CODE_NOTE, f"already counted in {HOOKS_FILE} ./one.ts; {CODE_NOTE}"], f"got {rows}"


def test_IN6_two_hooks_files_that_list_the_same_module_give_two_rows_told_apart_by_path_and_count_apart(tmp_path):
    copy = copy_audit_fixture(tmp_path, SHARED_REPO)
    rows = mod_rows_of(copy)
    named = [row[:4] for row in rows if row[2] == "./one.ts" and row[3] != "0"]
    assert named == [[MOD_KIND, HOOKS_FILE, "./one.ts", str(union_size(copy, ("hooks/one.ts", "hooks/common.ts")))], [MOD_KIND, CLAUDE_HOOKS_FILE, "./one.ts", str(size_of(copy, ".claude/hooks/one.ts"))]], f"got {rows}"
    shared = [row[3] for row in rows if row[1] == CLAUDE_HOOKS_FILE and row[2] != "./one.ts"]
    assert shared == [str(size_of(copy, "hooks/common.ts"))], f"a file counted in another hooks file counts again here: got {rows}"


def test_IN6_a_link_inside_the_folder_is_read_and_a_link_that_leaves_it_is_refused(tmp_path):
    copy = copy_audit_fixture(tmp_path, LINK_REPO)
    outside = tmp_path / "outside.ts"
    outside.write_text(OUTSIDE_CODE)
    (copy / "hooks" / "inner.ts").symlink_to(copy / "hooks" / "real.ts")
    (copy / "hooks" / "outer.ts").symlink_to(outside)
    rows = mod_rows_of(copy)
    expected = [[MOD_KIND, HOOKS_FILE, "./inner.ts", str(size_of(copy, "hooks/real.ts")), "yes", CODE_NOTE], [MOD_KIND, HOOKS_FILE, "./outer.ts", "", "no", "module outside the folder"]]
    assert rows == expected, f"got {rows}"


def test_IN6_a_module_that_is_not_text_says_not_readable_and_the_audit_goes_on(tmp_path):
    write_tree(tmp_path, {HOOKS_FILE: json.dumps({"modules": ["./bad.ts"]})})
    (tmp_path / NOT_UTF8_MODULE).write_bytes(NOT_UTF8)
    rows = mod_rows_of(tmp_path)
    assert rows == [[MOD_KIND, HOOKS_FILE, "./bad.ts", "", "no", "module not readable"]], f"got {rows}"


def test_IN6_a_mod_module_gets_no_recommendation_and_no_edit_while_a_skill_does(tmp_path):
    write_tree(tmp_path, {
        "CLAUDE.md": f"- {SENTENCE}\n",
        ".claude/rules/b.md": f"- {SENTENCE}\n",
        ".claude/skills/a/SKILL.md": "Skill text.\n",
        HOOKS_FILE: json.dumps({"modules": ["./m.ts"]}),
        "hooks/m.ts": f'export const text = "{SENTENCE}";\n',
    })
    section = audit_of(tmp_path).split("## Proposed changes")[1].split("## Prose")[0]
    assert "### Edit CLAUDE.md" in section and "| skill | .claude/skills/a/SKILL.md |" in section, f"the prose files must get their rows and edits: {section!r}"
    assert MOD_KIND not in section and "### Edit hooks" not in section and "m.ts" not in section, f"a mod module must get no recommendation and no edit: {section!r}"


def test_IN7_a_modules_list_that_is_missing_outside_empty_or_of_the_wrong_shape_gives_a_named_row(tmp_path):
    copy = copy_audit_fixture(tmp_path, ODD_REPO)
    (tmp_path / "outside.ts").write_text(OUTSIDE_CODE)
    rows = mod_rows_of(copy)
    expected = [
        [MOD_KIND, "hooks.json", "modules", "", "no", "unsupported format"],
        [MOD_KIND, HOOKS_FILE, "./missing.ts", "", "no", "module not found"],
        [MOD_KIND, HOOKS_FILE, "../../outside.ts", "", "no", "module outside the folder"],
        [MOD_KIND, CLAUDE_HOOKS_FILE, "modules", "", "no", "no module listed"],
    ]
    assert rows == expected, f"got {rows}"


def test_IN7_a_hooks_file_with_both_keys_gives_hook_rows_and_module_rows(tmp_path):
    copy = copy_audit_fixture(tmp_path, BOTH_KEYS_REPO)
    rows, _ = components_of(audit_of(copy))
    expected = [
        ["hook", HOOKS_FILE, "PreToolUse Bash", str(len(HOOK_COMMAND)), "no", ""],
        [MOD_KIND, HOOKS_FILE, "./mod.ts", str(size_of(copy, "hooks/mod.ts")), "yes", CODE_NOTE],
    ]
    assert rows == expected, f"got {rows}"


def test_IN8_a_modules_file_of_another_agent_is_not_listed_and_the_limits_say_so(tmp_path):
    write_tree(tmp_path, {OTHER_AGENT_HOOKS_PATH: json.dumps({"modules": ["./a.ts"]}), ".codex/a.ts": "export {};\n"})
    report = audit_of(tmp_path)
    assert mod_rows_of(tmp_path) == [], f"{OTHER_AGENT_HOOKS_PATH} belongs to another agent, so no mod module may come from it"
    assert OTHER_AGENT_LIMIT in report.split("## Limits")[1], f"the limits must say that files of other agents are listed, not audited: {report!r}"


def test_IN9_a_command_that_only_a_mod_names_is_not_seen_as_guarded_and_a_hook_command_is(tmp_path):
    copy = copy_audit_fixture(tmp_path, MOD_GUARD_REPO)
    report = audit_of(copy)
    assert GUARD_ENTRY_HEADING in report and MOD_GUARD_LIMIT in report.split("## Limits")[1], f"mod code that names pkill must not guard the rule: {report!r}"
    (copy / HOOKS_FILE).write_text(json.dumps(PKILL_GUARD_HOOKS))
    guarded = audit_of(copy)
    assert GUARD_ENTRY_HEADING not in guarded, f"a hook command that names pkill guards the rule, so no entry follows: {guarded!r}"


EMPTY_HOOKS_FILES = ({"hooks": {}}, {"hooks": {"PreToolUse": []}})
LONG_NAME_LENGTH = 5000
LONG_IMPORT_LENGTH = 300
NOT_FOUND_NOTE = "module not found"
NON_ASCII_TEXT = "é€"
NON_ASCII_CHARACTERS = 2
LINE_BREAK_MODULES = ["./a\nb.ts", "./c\rd.ts"]
SHARED_FILE_LIMIT = "Two hooks files count a shared file once each."


def module_rows_for(folder, modules, files=None):
    write_tree(folder, {HOOKS_FILE: json.dumps({"modules": modules}), **(files or {})})
    return mod_rows_of(folder)


def test_IN7_a_hooks_file_with_an_empty_hooks_object_gives_no_row_and_does_not_crash(tmp_path):
    for number, document in enumerate(EMPTY_HOOKS_FILES):
        folder = tmp_path / str(number)
        write_tree(folder, {HOOKS_FILE: json.dumps(document)})
        rows, _ = components_of(audit_of(folder))
        assert rows == [], f"{document} holds no hook, so it gives no row: got {rows}"


def test_IN7_a_modules_entry_that_cannot_be_looked_up_gives_module_not_found(tmp_path):
    entries = {"empty": "", "long": "x" * LONG_NAME_LENGTH, "nul": "a\x00b"}
    for name, entry in entries.items():
        rows = module_rows_for(tmp_path / name, [entry], {"hooks/index.ts": NON_ASCII_TEXT})
        assert [row[3:] for row in rows] == [["", "no", NOT_FOUND_NOTE]], f"the {name} entry must give module not found, got {rows}"


def test_IN6_an_import_that_cannot_be_looked_up_is_skipped(tmp_path):
    imports = {"long": f'import "./{"y" * LONG_IMPORT_LENGTH}";\n', "nul": 'import "./a\x00b";\n'}
    for name, text in imports.items():
        rows = module_rows_for(tmp_path / name, ["./m.ts"], {"hooks/m.ts": text})
        assert [row[3:] for row in rows] == [[str(len(text)), "yes", CODE_NOTE]], f"the {name} import must be skipped, got {rows}"


def test_IN6_the_size_counts_characters_and_not_bytes(tmp_path):
    folder = tmp_path / "repo"
    write_tree(folder, {HOOKS_FILE: json.dumps({"modules": ["./m.ts"]})})
    (folder / "hooks" / "m.ts").write_bytes(NON_ASCII_TEXT.encode("utf-8"))
    rows = mod_rows_of(folder)
    assert [row[3] for row in rows] == [str(NON_ASCII_CHARACTERS)], f"{NON_ASCII_TEXT!r} is {NON_ASCII_CHARACTERS} characters and {len(NON_ASCII_TEXT.encode('utf-8'))} bytes: got {rows}"


def test_IN7_a_line_break_in_a_module_name_never_splits_a_table_row(tmp_path):
    write_tree(tmp_path, {HOOKS_FILE: json.dumps({"modules": LINE_BREAK_MODULES})})
    report = audit_of(tmp_path)
    kinds = [line for line in report.splitlines() if line.startswith(f"| {MOD_KIND} |")]
    assert len(kinds) == len(LINE_BREAK_MODULES) * 2, f"each module needs one row in the components table and one in the usage table: got {kinds}"
    assert all(line.endswith(" |") for line in kinds), f"a row was cut by a line break: {kinds}"
    assert [row[2] for row in mod_rows_of(tmp_path)] == ["./a\\nb.ts", "./c\\rd.ts"], f"the line breaks must show as \\n and \\r"


def test_IN6_the_limits_say_two_hooks_files_count_a_shared_file_once_each(tmp_path):
    copy = copy_audit_fixture(tmp_path, SHARED_REPO)
    report = audit_of(copy)
    assert SHARED_FILE_LIMIT in report.split("## Limits")[1], f"the limits must say it: {report!r}"
    common = [row[3] for row in mod_rows_of(copy) if row[2] == "../../hooks/common.ts"]
    assert common == [str(size_of(copy, "hooks/common.ts"))], f"hooks/common.ts counts again in the second hooks file: got {common}"
