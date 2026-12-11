from itertools import product
from pathlib import Path

import pytest
from audit_fixtures import copy_audit_fixture, file_hashes_of
from cli_runner import run_cli
from files import write_tree
from transcripts import skill_call, write_session

from willitharness.audit import Source, audited_rules, build_audit
from willitharness.inventory import KIND_SKILL
from willitharness.load_report import LOADS
from willitharness.prose_cost import KIND_RULE, Piece
from willitharness.recommend import FREE_LABEL, Recommendation, Usage, component_rows, diff_of, recommend
from willitharness.usage import encoded_folder_name, read_folders
from willitharness.vocabulary import ArmVerdict

pytestmark = pytest.mark.usefixtures("empty_home")

PLUGIN_REPO = "plugin-repo"
EXIT_USAGE = 2
APPLY_WORDS = ("apply", "apply-proposal", "accept", "fix")
ALL_EVIDENCE = (None, *ArmVerdict)
NO_MEASUREMENT = (None, ArmVerdict.INCONCLUSIVE)
MEASURED_KEEP = (ArmVerdict.KEEP_COMPONENT, ArmVerdict.INSURANCE_KEEP)
FLAGS = (True, False)
NO_SIGNAL_USAGE = (Usage.TOO_FEW_SESSIONS, Usage.NOT_OBSERVABLE)
TABLE = (
    (lambda u, b, d, e: e is ArmVerdict.DELETE_CANDIDATE, Recommendation.REMOVE),
    (lambda u, b, d, e: e is ArmVerdict.REPLACE_WITH_PROMPT, Recommendation.SHRINK),
    (lambda u, b, d, e: e in (ArmVerdict.KEEP_COMPONENT, ArmVerdict.INSURANCE_KEEP), Recommendation.KEEP),
    (lambda u, b, d, e: d, Recommendation.SHRINK),
    (lambda u, b, d, e: b, Recommendation.REPLACE_BY_SCRIPT),
    (lambda u, b, d, e: u is Usage.UNOBSERVED, Recommendation.REMOVE),
    (lambda u, b, d, e: u in (Usage.TOO_FEW_SESSIONS, Usage.NOT_OBSERVABLE), Recommendation.UNDECIDED),
    (lambda u, b, d, e: u is Usage.USED, Recommendation.KEEP),
)
LONG_LINE = "Always name things by what they do and never by type."
SCRIPT_RULE = "Run `scripts/check.sh` before every commit."
SCRIPT_BODY = "#!/bin/sh\n"
INJECTION_LINE = "Show the staged and unstaged diff here: !`git diff HEAD`"
PLAIN_RULE = "Keep every function short and clear."
SKILL_PATH = ".claude/skills/a/SKILL.md"
RULE_PATH = ".claude/rules/b.md"
BACKED_SKILL_RULE = "Run `scripts/check.sh` before every commit, as in scripts/check.sh."


def expected_by_table(usage, backed, duplicate, evidence):
    return next(value for matches, value in TABLE if matches(usage, backed, duplicate, evidence))


def proposed_section(root, homes=()):
    report = build_audit(root.resolve(), ceiling=root.resolve(), homes=homes)
    assert "## Proposed changes" in report, f"the report has no Proposed changes section: {report!r}"
    return report.split("## Proposed changes")[1].split("## Prose")[0]


def test_RC1_recommend_follows_the_table_on_every_input_and_is_total():
    inputs = list(product(Usage, (True, False), (True, False), ALL_EVIDENCE))
    assert len(inputs) == len(Usage) * 2 * 2 * len(ALL_EVIDENCE), f"got {len(inputs)} inputs. Fix: cover every usage, flag and evidence value."
    for usage, backed, duplicate, evidence in inputs:
        got = recommend(usage, backed, duplicate, evidence).value
        assert got is expected_by_table(usage, backed, duplicate, evidence), f"{usage}, {backed}, {duplicate}, {evidence} gave {got}"
        last_row = usage is Usage.USED and not backed and not duplicate and evidence in (None, ArmVerdict.INCONCLUSIVE)
        assert recommend(usage, backed, duplicate, evidence).free_signal is last_row, f"{usage}, {backed}, {duplicate}, {evidence} marked wrongly"


def test_RC2_a_measured_delete_candidate_gives_remove_even_for_a_script_backed_rule():
    for usage in Usage:
        got = recommend(usage, True, False, ArmVerdict.DELETE_CANDIDATE)
        assert got.value is Recommendation.REMOVE and not got.free_signal, f"{usage} gave {got}"


def test_RC3_a_measured_replace_with_prompt_gives_shrink():
    for usage, backed, duplicate in product(Usage, FLAGS, FLAGS):
        got = recommend(usage, backed, duplicate, ArmVerdict.REPLACE_WITH_PROMPT)
        assert got.value is Recommendation.SHRINK and not got.free_signal, f"{usage}, {backed}, {duplicate} gave {got}. Fix: a measured ReplaceWithPrompt gives Shrink."


def test_RC4_a_measured_keep_gives_keep_and_no_free_signal_overrides_it():
    for usage, backed, duplicate, evidence in product(Usage, FLAGS, FLAGS, MEASURED_KEEP):
        got = recommend(usage, backed, duplicate, evidence)
        assert got.value is Recommendation.KEEP and not got.free_signal, f"{usage}, {backed}, {duplicate}, {evidence} gave {got}. Fix: a measured keep beats every free signal."


def test_RC5_a_duplicate_gives_shrink_when_no_measurement_decides():
    for usage, backed, evidence in product(Usage, FLAGS, NO_MEASUREMENT):
        got = recommend(usage, backed, True, evidence)
        assert got.value is Recommendation.SHRINK and not got.free_signal, f"{usage}, {backed}, {evidence} gave {got}. Fix: a duplicate gives Shrink."


def test_RC6_a_script_backed_unique_rule_gives_replace_by_script_when_no_measurement_decides():
    for usage, evidence in product(Usage, NO_MEASUREMENT):
        got = recommend(usage, True, False, evidence)
        assert got.value is Recommendation.REPLACE_BY_SCRIPT and not got.free_signal, f"{usage}, {evidence} gave {got}. Fix: a script-backed rule gives ReplaceByScript."


def test_RC7_unobserved_gives_remove_and_too_few_sessions_or_an_unobservable_kind_gives_undecided():
    for evidence in NO_MEASUREMENT:
        assert recommend(Usage.UNOBSERVED, False, False, evidence).value is Recommendation.REMOVE, f"Unobserved with {evidence} must give Remove."
        for usage in NO_SIGNAL_USAGE:
            assert recommend(usage, False, False, evidence).value is Recommendation.UNDECIDED, f"{usage} with {evidence} must give Undecided, never Remove."


def test_RC8_used_unique_and_not_script_backed_gives_keep_marked_as_a_free_signal():
    for evidence in NO_MEASUREMENT:
        got = recommend(Usage.USED, False, False, evidence)
        assert got.value is Recommendation.KEEP and got.free_signal, f"Used, unique, not script-backed, {evidence} gave {got}. Fix: Keep, marked as a free signal."


def test_PC3_a_duplicate_gets_a_diff_that_deletes_the_duplicate_line(tmp_path):
    write_tree(tmp_path, {"CLAUDE.md": f"- {LONG_LINE}\n- {PLAIN_RULE}\n", ".claude/rules/b.md": f"- {LONG_LINE}\n"})
    section = proposed_section(tmp_path)
    assert "### Edit CLAUDE.md" in section and f"-- {LONG_LINE}" in section, f"got {section!r}"
    assert f"-- {PLAIN_RULE}" not in section and "### Edit .claude/rules/b.md" not in section, f"got {section!r}"


def test_a_line_in_a_fenced_block_is_never_deleted_as_a_duplicate(tmp_path):
    write_tree(tmp_path, {".claude/rules/a.md": f"- {LONG_LINE}\n", "CLAUDE.md": f"```\n- {LONG_LINE}\n```\n- {LONG_LINE}\n"})
    section = proposed_section(tmp_path)
    assert section.count(f"-- {LONG_LINE}") == 1, f"got {section!r}"
    assert "- line 4:" in section and "- line 2:" not in section, f"the deleted line must be line 4, not the fenced line 2: {section!r}"


def test_PC3_a_copy_in_a_file_that_loads_on_demand_is_never_deleted(tmp_path):
    write_tree(tmp_path, {"CLAUDE.md": f"- {LONG_LINE}\n", ".claude/skills/x/SKILL.md": f"- {LONG_LINE}\n"})
    section = proposed_section(tmp_path)
    assert "### Edit" not in section and "```diff" not in section, f"got {section!r}"


def test_PC3_the_same_line_in_two_on_demand_files_is_never_deleted_from_either(tmp_path):
    write_tree(tmp_path, {"plugin/commands/a.md": f"- {LONG_LINE}\n", "plugin/commands/b.md": f"- {LONG_LINE}\n"})
    section = proposed_section(tmp_path)
    assert "### Edit" not in section and "```diff" not in section, f"got {section!r}"


def test_PC3_a_shell_injection_line_is_never_deleted_even_when_both_files_load_every_session(tmp_path):
    write_tree(tmp_path, {"CLAUDE.md": f"- {INJECTION_LINE}\n- {PLAIN_RULE}\n", ".claude/rules/b.md": f"- {INJECTION_LINE}\n"})
    section = proposed_section(tmp_path)
    assert "### Edit" not in section and INJECTION_LINE not in section, f"got {section!r}"


def test_a_diff_keeps_the_line_endings_of_the_file(tmp_path):
    write_tree(tmp_path, {".claude/rules/a.md": f"- {LONG_LINE}\n"})
    (tmp_path / "CLAUDE.md").write_bytes(f"# Title\r\n- {LONG_LINE}\r\n".encode())
    section = proposed_section(tmp_path)
    assert f"-- {LONG_LINE}\r\n" in section, f"the carriage returns are gone: {section!r}"


def test_a_diff_marks_a_last_line_with_no_final_newline(tmp_path):
    write_tree(tmp_path, {".claude/rules/a.md": f"- {LONG_LINE}\n", "CLAUDE.md": f"# Title\n- {LONG_LINE}"})
    section = proposed_section(tmp_path)
    assert f"-- {LONG_LINE}\n\\ No newline at end of file\n" in section, f"got {section!r}"


def test_a_diff_splits_lines_on_newline_only():
    diff = diff_of("SKILL.md", "a\x0cb\n- dup\n", {2: None})
    assert diff == "--- SKILL.md\n+++ SKILL.md\n@@ -1,2 +1 @@\n a\x0cb\n-- dup\n", f"got {diff!r}"


def test_a_line_before_a_deleted_rule_that_holds_a_form_feed_keeps_the_line_number(tmp_path):
    write_tree(tmp_path, {".claude/rules/x.md": f"- {LONG_LINE}\n", "CLAUDE.md": f"form\x0cfeed\n- {LONG_LINE}\n"})
    section = proposed_section(tmp_path)
    assert "- line 2:" in section and "No newline at end of file" not in section, f"the rule is line 2 and the file ends with a newline: {section!r}"


def test_PC3_a_shell_injection_line_after_a_form_feed_line_is_still_kept(tmp_path):
    write_tree(tmp_path, {".claude/rules/x.md": f"- {INJECTION_LINE}\n", "CLAUDE.md": f"form\x0cfeed\n- {INJECTION_LINE}\n"})
    section = proposed_section(tmp_path)
    assert "### Edit" not in section, f"the injection line is line 2 of the file: {section!r}"


def test_PC3_a_script_backed_rule_is_replaced_by_a_pointer_to_its_script(tmp_path):
    write_tree(tmp_path, {"CLAUDE.md": f"- {SCRIPT_RULE}\n", "scripts/check.sh": SCRIPT_BODY})
    section = proposed_section(tmp_path)
    assert f"-- {SCRIPT_RULE}" in section and "+- See `scripts/check.sh`." in section, f"got {section!r}"


def test_a_script_backed_rule_after_a_form_feed_line_is_replaced_on_its_own_line(tmp_path):
    write_tree(tmp_path, {"CLAUDE.md": f"form\x0cfeed\n- {SCRIPT_RULE}\n", "scripts/check.sh": SCRIPT_BODY})
    section = proposed_section(tmp_path)
    assert f"-- {SCRIPT_RULE}" in section and "+- See `scripts/check.sh`." in section, f"got {section!r}"


def test_PC3_any_other_prose_gets_no_rewrite(tmp_path):
    write_tree(tmp_path, {"CLAUDE.md": f"- {PLAIN_RULE}\n- Never use `pkill`.\n"})
    section = proposed_section(tmp_path)
    assert "### Edit" not in section and "```diff" not in section, f"got {section!r}"


def test_RC8_a_recommendation_from_free_signals_only_is_marked_and_a_measured_one_is_not(tmp_path, empty_home):
    repo = tmp_path / "repo"
    write_tree(repo, {".claude/skills/a/SKILL.md": "Skill text.\n"})
    write_session(empty_home, encoded_folder_name(repo.resolve()), "s1", [skill_call("toolu_1", "a", 1)])
    section = proposed_section(repo, (empty_home / ".claude" / "projects",))
    row = next(line for line in section.splitlines() if "SKILL.md" in line and line.startswith("| "))
    assert row.endswith(f"| {FREE_LABEL} |"), f"got {row!r}"
    assert recommend(Usage.USED, False, False, None).free_signal, f"Used, unique and not script-backed gave {recommend(Usage.USED, False, False, None)}. Fix: mark it as a free signal."
    assert not recommend(Usage.USED, False, False, ArmVerdict.KEEP_COMPONENT).free_signal, f"a measured keep gave {recommend(Usage.USED, False, False, ArmVerdict.KEEP_COMPONENT)}. Fix: mark only free results."
    assert not recommend(Usage.USED, True, False, None).free_signal, f"a script-backed rule gave {recommend(Usage.USED, True, False, None)}. Fix: mark only the last row."


@pytest.mark.parametrize("word", APPLY_WORDS)
def test_RO3_no_command_applies_a_proposal(capsys, tmp_path, word):
    write_tree(tmp_path, {"CLAUDE.md": f"- {SCRIPT_RULE}\n", "scripts/check.sh": SCRIPT_BODY})
    before = file_hashes_of(tmp_path)
    code, _, err = run_cli(capsys, [word, str(tmp_path)])
    assert code == EXIT_USAGE and "unknown command" in err, f"got {code}, {err!r}"
    assert file_hashes_of(tmp_path) == before, f"the command {word} changed the folder"


def test_a_fixture_copy_hashes_the_same_before_and_after_the_audit(tmp_path):
    copy = copy_audit_fixture(tmp_path, PLUGIN_REPO)
    before = file_hashes_of(copy)
    report = build_audit(copy.resolve(), ceiling=copy.resolve(), homes=())
    assert "## Proposed changes" in report, f"got {report!r}"
    assert file_hashes_of(copy) == before, "the audit changed the folder"


def skill_result(root, pieces, audited):
    folder = root.resolve()
    rows = component_rows(folder, audited, pieces, read_folders(folder, ()))
    results = [result for item, result in rows if item.path == SKILL_PATH]
    assert len(results) == 1, f"expected one row for {SKILL_PATH}, got {rows!r}"
    return results[0]


def piece_of(path, kind, always, text):
    return Piece(path, kind, always, text, len(text))


@pytest.mark.parametrize(("always", "expected"), ((True, Recommendation.SHRINK), (False, Recommendation.UNDECIDED)))
def test_RC5_a_component_gets_shrink_only_when_the_report_deletes_a_duplicate_line_of_it(tmp_path, always, expected):
    text = f"- {LONG_LINE}\n"
    write_tree(tmp_path, {SKILL_PATH: text})
    pieces = [piece_of(RULE_PATH, KIND_RULE, True, text), piece_of(SKILL_PATH, KIND_SKILL, always, text)]
    got = skill_result(tmp_path, pieces, [])
    assert got.value is expected, f"a skill with always={always} gave {got.value}, not {expected}. Fix: pass a duplicate only when deletable_lines holds a line of the component."


@pytest.mark.parametrize(("with_rules", "expected"), ((True, Recommendation.REPLACE_BY_SCRIPT), (False, Recommendation.UNDECIDED)))
def test_RC6_a_component_gets_replace_by_script_only_when_the_report_proposes_a_pointer_in_it(tmp_path, with_rules, expected):
    text = f"- {BACKED_SKILL_RULE}\n"
    write_tree(tmp_path, {SKILL_PATH: text, "scripts/check.sh": SCRIPT_BODY})
    pieces = [piece_of(SKILL_PATH, KIND_SKILL, True, text)]
    audited = audited_rules(tmp_path.resolve(), [Source(Path(SKILL_PATH), text, LOADS)]) if with_rules else []
    got = skill_result(tmp_path, pieces, audited)
    assert got.value is expected, f"a skill with audited rules {with_rules} gave {got.value}, not {expected}. Fix: pass backed only when pointer_edits holds a line of the component."
