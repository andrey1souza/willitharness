import json
from pathlib import Path

import pytest
from audit_fixtures import copy_audit_fixture
from test_usage import CALLS, DISABLED_NOTE, NO_COUNTS, NOTE, NUMBERS, OTHER_PROJECT, homes_of, row_of, usage_of, write_settings
from transcripts import SECRET, plugin_note_line, skill_call, stamp, write_session

from willitharness.audit import build_audit
from willitharness.plugin_state import mod_manifest
from willitharness.usage import encoded_folder_name

MOD_FIXTURE = "mod-usage-repo"
MOD_PLUGIN = "modplug"
SHIPPED_PLUGIN = "shipplug"
OTHER_PLUGIN = "otherplug"
ALL_FOLDERS = "all folders"
THIS_REPO = "this repo"
SCOPE = -2
NO_NOTE_SEEN = "no note seen; a mod can stay silent"
FIRST_OTHER_PROJECT = "-aaa-other"
ROOT_MOD = "./register.ts"
CLAUDE_MOD = "./local.ts"
SHIPPED_MOD = "./shipped.ts"
HELD_COPY = {"content": [], "heldContent": [SECRET], "sentAs": SECRET}
HELD_ONLY = {"content": [], "heldContent": [SECRET]}
ROOT_MANIFEST = ".claude-plugin/plugin.json"
PLUGIN_ROOT_MANIFEST = "plugin/.claude-plugin/plugin.json"
MANIFESTS_OF_HOOKS_FILES = {
    "hooks.json": ROOT_MANIFEST,
    "hooks/hooks.json": ROOT_MANIFEST,
    "plugin/hooks.json": PLUGIN_ROOT_MANIFEST,
    "plugin/hooks/hooks.json": PLUGIN_ROOT_MANIFEST,
    ".claude/hooks.json": None,
    ".claude/hooks/hooks.json": None,
}


def enabled_in_settings(plugins):
    return json.dumps({"enabledPlugins": {f"{plugin}@market": True for plugin in plugins}})


def disabled_in_settings(plugin):
    return json.dumps({"enabledPlugins": {f"{plugin}@market": False}})


def mod_repo(tmp_path):
    return copy_audit_fixture(tmp_path, MOD_FIXTURE).resolve()


def note_sessions(repo):
    own = encoded_folder_name(repo)
    return [
        (own, "s1", [
            plugin_note_line("u1", MOD_PLUGIN, 3),
            plugin_note_line("u1", MOD_PLUGIN, 3),
            plugin_note_line("u2", MOD_PLUGIN, 2, HELD_COPY),
            plugin_note_line("u2", MOD_PLUGIN, 4),
            plugin_note_line("u3", MOD_PLUGIN, 5, {"content": []}),
            plugin_note_line("u4", MOD_PLUGIN, 5, HELD_ONLY),
            plugin_note_line("u5", OTHER_PLUGIN, 6),
        ]),
        (OTHER_PROJECT, "s2", [plugin_note_line("u6", MOD_PLUGIN, 7)]),
    ]


def mod_usage(tmp_path, repo, settings, sessions):
    write_settings(tmp_path / "home", ".claude", settings)
    return usage_of(tmp_path, repo, sessions)


def test_US7_a_note_counts_once_for_each_row_id_and_only_with_content_in_every_folder(tmp_path):
    repo = mod_repo(tmp_path)
    report = mod_usage(tmp_path, repo, enabled_in_settings([MOD_PLUGIN]), note_sessions(repo))
    row = row_of(report, ROOT_MOD)
    assert row[NUMBERS] == ["3", "", stamp(3), stamp(7), "2"], f"the mod row is {row}. Expected 3 unique delivered notes of {MOD_PLUGIN} from day 3 to day 7 in 2 sessions: u1 once, u2 delivered, u6 in the other folder. A held copy, an empty row and a held-only row must not count."
    assert row[SCOPE] == ALL_FOLDERS, f"the mod row has the scope {row[SCOPE]!r}, expected {ALL_FOLDERS!r}"


def test_US8_a_plugin_that_the_user_settings_do_not_enable_counts_only_the_folder_of_the_repo(tmp_path):
    repo = mod_repo(tmp_path)
    report = mod_usage(tmp_path, repo, None, note_sessions(repo))
    row = row_of(report, ROOT_MOD)
    assert row[NUMBERS] == ["2", "", stamp(3), stamp(4), "1"], f"the mod row is {row}. Expected the 2 notes of the folder of the repo."
    assert row[SCOPE] == THIS_REPO, f"the mod row has the scope {row[SCOPE]!r}, expected {THIS_REPO!r}"


def test_US8_a_plugin_that_another_name_enables_does_not_count_for_the_mod(tmp_path):
    repo = mod_repo(tmp_path)
    report = mod_usage(tmp_path, repo, enabled_in_settings([OTHER_PLUGIN]), note_sessions(repo))
    row = row_of(report, ROOT_MOD)
    assert row[SCOPE] == THIS_REPO and row[CALLS] == ["2"], f"enabling {OTHER_PLUGIN} changed the row of {MOD_PLUGIN}: {row}"


def test_US8_each_mod_row_uses_the_manifest_of_its_own_hooks_file(tmp_path):
    repo = mod_repo(tmp_path)
    own = encoded_folder_name(repo)
    sessions = [
        (own, "s1", [plugin_note_line("a1", MOD_PLUGIN, 2), plugin_note_line("a2", SHIPPED_PLUGIN, 3)]),
        (OTHER_PROJECT, "s2", [plugin_note_line("a3", MOD_PLUGIN, 4), plugin_note_line("a4", SHIPPED_PLUGIN, 5)]),
    ]
    report = mod_usage(tmp_path, repo, enabled_in_settings([SHIPPED_PLUGIN]), sessions)
    shipped, root = row_of(report, SHIPPED_MOD), row_of(report, ROOT_MOD)
    assert shipped[NUMBERS] == ["2", "", stamp(3), stamp(5), "2"] and shipped[SCOPE] == ALL_FOLDERS, f"the mod of plugin/ must use the manifest of plugin/: {shipped}"
    assert root[NUMBERS] == ["1", "", stamp(2), stamp(2), "1"] and root[SCOPE] == THIS_REPO, f"the mod at the root must use the root manifest: {root}"


@pytest.mark.parametrize("hooks_file", sorted(MANIFESTS_OF_HOOKS_FILES))
def test_US8_the_manifest_of_a_hooks_file_is_the_nearest_one(hooks_file):
    manifest = mod_manifest(Path(hooks_file))
    assert (manifest and manifest.as_posix()) == MANIFESTS_OF_HOOKS_FILES[hooks_file], f"wrong manifest {manifest} for {hooks_file}"


@pytest.mark.parametrize("plugin, disabled_rows, counting_rows", [
    (MOD_PLUGIN, (ROOT_MOD,), (SHIPPED_MOD, "alpha")),
    (SHIPPED_PLUGIN, (SHIPPED_MOD, "alpha"), (ROOT_MOD,)),
])
def test_US6_a_disabled_plugin_shows_no_counts_on_its_mod_row_and_only_there(tmp_path, plugin, disabled_rows, counting_rows):
    repo = mod_repo(tmp_path)
    report = mod_usage(tmp_path, repo, disabled_in_settings(plugin), note_sessions(repo))
    for name in disabled_rows:
        row = row_of(report, name)
        assert row[NUMBERS] == NO_COUNTS and row[NOTE] == DISABLED_NOTE, f"the row of {name} of the disabled plugin {plugin} is {row}"
    for name in counting_rows:
        assert row_of(report, name)[NOTE] != DISABLED_NOTE, f"the disabling of {plugin} changed the row of {name}: {row_of(report, name)}"


@pytest.mark.parametrize("settings", [None, enabled_in_settings([MOD_PLUGIN])])
def test_US9_a_mod_with_no_note_says_that_a_mod_can_stay_silent_and_never_says_unobserved(tmp_path, settings):
    repo = mod_repo(tmp_path)
    own = encoded_folder_name(repo)
    sessions = [(own, "s1", [skill_call("toolu_1", "alpha", 2), plugin_note_line("u1", OTHER_PLUGIN, 3), plugin_note_line("u2", MOD_PLUGIN, 4, HELD_ONLY)])]
    report = mod_usage(tmp_path, repo, settings, sessions)
    row = row_of(report, ROOT_MOD)
    assert row[NUMBERS] == ["0", "", "", "", "0"] and row[NOTE] == NO_NOTE_SEEN, f"the mod row with no note is {row}"
    assert "unobserved in" not in " ".join(row), f"the mod row says unobserved: {row}"


def test_US8_a_mod_in_the_claude_folder_and_a_git_hook_keep_the_scope_of_this_repo(tmp_path):
    repo = mod_repo(tmp_path)
    report = mod_usage(tmp_path, repo, enabled_in_settings([MOD_PLUGIN]), note_sessions(repo))
    for name in (CLAUDE_MOD, "pre-commit"):
        row = row_of(report, name)
        assert row[SCOPE:] == [THIS_REPO, "not observable"] and row[NUMBERS] == NO_COUNTS, f"the row of {name} is {row}. Fix: show the scope this repo, the note not observable and no counts."


def test_US8_a_plugin_skill_keeps_the_scope_of_all_folders_beside_a_mod_row_of_a_root_manifest(tmp_path):
    repo = mod_repo(tmp_path)
    report = mod_usage(tmp_path, repo, None, [(OTHER_PROJECT, "s1", [skill_call("toolu_1", "shipplug:alpha", 2)])])
    assert row_of(report, "alpha")[SCOPE] == ALL_FOLDERS and row_of(report, "alpha")[CALLS] == ["1"], f"the plugin skill row changed: {row_of(report, 'alpha')}"


def test_US9_a_mod_row_gets_no_recommendation_and_no_edit(tmp_path):
    repo = mod_repo(tmp_path)
    home = tmp_path / "home"
    write_settings(home, ".claude", enabled_in_settings([MOD_PLUGIN]))
    for folder, session, lines in note_sessions(repo):
        write_session(home, folder, session, lines)
    audit = build_audit(repo, ceiling=repo, homes=homes_of(home))
    proposed = audit.split("## Proposed changes")[1].split("## Prose")[0]
    assert "mod module" not in proposed and "register.ts" not in proposed, f"a mod row got a recommendation or an edit: {proposed}"


def test_US3_a_note_text_never_reaches_the_report(tmp_path):
    repo = mod_repo(tmp_path)
    home = tmp_path / "home"
    write_settings(home, ".claude", enabled_in_settings([MOD_PLUGIN]))
    planted = {"content": [SECRET], "heldContent": [SECRET], "sentAs": SECRET}
    write_session(home, encoded_folder_name(repo), "s1", [plugin_note_line("u1", MOD_PLUGIN, 2, planted), plugin_note_line("u2", MOD_PLUGIN, 3, {**planted, "content": []})])
    audit = build_audit(repo, ceiling=repo, homes=homes_of(home))
    assert row_of(audit.split("## Usage")[1], ROOT_MOD)[CALLS] == ["1"], f"the planted note was not read: {audit}"
    assert SECRET not in audit, f"the audit holds the text of a plugin note: {audit}"


def test_US8_a_manifest_in_the_claude_folder_gives_no_plugin_to_its_mod(tmp_path):
    repo = mod_repo(tmp_path)
    (repo / ".claude" / ".claude-plugin").mkdir()
    (repo / ".claude" / ".claude-plugin" / "plugin.json").write_text(json.dumps({"name": MOD_PLUGIN}))
    report = mod_usage(tmp_path, repo, enabled_in_settings([MOD_PLUGIN]), note_sessions(repo))
    row = row_of(report, CLAUDE_MOD)
    assert row[SCOPE:] == [THIS_REPO, "not observable"] and row[NUMBERS] == NO_COUNTS, f"a manifest in .claude gave a plugin to the mod of .claude: {row}. Fix: give no plugin to a hooks file in .claude."


def test_US4_a_row_id_that_is_a_list_or_an_object_is_counted_and_never_stops_the_audit(tmp_path):
    repo = mod_repo(tmp_path)
    own = encoded_folder_name(repo)
    sessions = [(own, "s1", [plugin_note_line("u1", MOD_PLUGIN, 2), plugin_note_line("x", MOD_PLUGIN, 3, {"rowUuid": ["a"]}), plugin_note_line("x", MOD_PLUGIN, 4, {"rowUuid": {"a": 1}})])]
    report = mod_usage(tmp_path, repo, None, sessions)
    assert row_of(report, ROOT_MOD)[CALLS] == ["3"], f"a note with a row id that is not text must count once for each line: {row_of(report, ROOT_MOD)}"


def test_US7_two_plugins_with_the_same_row_id_both_count(tmp_path):
    repo = mod_repo(tmp_path)
    sessions = [(encoded_folder_name(repo), "s1", [plugin_note_line("r1", MOD_PLUGIN, 2), plugin_note_line("r1", SHIPPED_PLUGIN, 3)])]
    report = mod_usage(tmp_path, repo, None, sessions)
    assert row_of(report, ROOT_MOD)[CALLS] == ["1"] and row_of(report, SHIPPED_MOD)[CALLS] == ["1"], f"a note hid the note of another plugin with the same row id: {row_of(report, ROOT_MOD)} and {row_of(report, SHIPPED_MOD)}"


def test_US7_a_row_id_in_another_folder_does_not_hide_the_same_row_id_of_this_repo(tmp_path):
    repo = mod_repo(tmp_path)
    sessions = [(FIRST_OTHER_PROJECT, "s0", [plugin_note_line("r1", MOD_PLUGIN, 2)]), (encoded_folder_name(repo), "s1", [plugin_note_line("r1", MOD_PLUGIN, 3)])]
    report = mod_usage(tmp_path, repo, None, sessions)
    assert row_of(report, ROOT_MOD)[NUMBERS] == ["1", "", stamp(3), stamp(3), "1"], f"a note of another folder hid the note of this repo: {row_of(report, ROOT_MOD)}"
