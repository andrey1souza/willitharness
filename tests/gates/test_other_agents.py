import re

import pytest
from audit_fixtures import copy_audit_fixture
from files import write_tree

from willitharness.audit import build_audit
from willitharness.other_agents import find_other_agent_files

pytestmark = pytest.mark.usefixtures("empty_home")

OTHER_AGENTS_REPO = "other-agents-repo"
SECTION_HEADING = "## Files of other agents (not audited)"
SECTION_NOTE_PARTS = ("audits Claude Code only", "does not audit them", "not components", "not in the counts")
KNOWN_FILES = (
    ("Codex", "integrations/codex-hooks.json"),
    ("Codex", ".codex-plugin/plugin.json"),
    ("OpenCode", "integrations/opencode.js"),
    ("Pi", "integrations/pi.js"),
)
NOT_UTF8 = b"\xff\xfe"
UNESCAPED_BAR = re.compile(r"(?<!\\)\|")
LIMIT_LINE = "Claude Code only is audited. Files of other agents are listed, not audited."
NO_COMPONENTS_LINE = "No components found."
TOTAL_LINE_PART = " components, "
NO_CHANGE_LINE = "None. No change follows from the text of this folder alone."
OUTSIDE_TEXT = "text of a file outside the folder"
NON_ASCII_FILE = "integrations/pi.js"
CLAUDE_SKILL = ".claude/skills/alpha/SKILL.md"
CLAUDE_SKILL_TEXT = "Skill text.\n"
UNLISTED_PATHS = (".codex/hooks.json", "opencode.js", "pi.js", ".agents/plugins/marketplace.json", "integrations/other.js")


def audit_report_of(folder):
    return build_audit(folder.resolve(), ceiling=folder.resolve())


def other_agent_rows(report):
    assert SECTION_HEADING in report, f"the report has no {SECTION_HEADING!r} section: {report!r}"
    section = report.split(SECTION_HEADING, 1)[1].split("\n## ", 1)[0]
    return [[cell.strip() for cell in UNESCAPED_BAR.split(line.strip("|"))] for line in section.splitlines() if line.startswith("| ") and "|---" not in line and " Agent " not in line]


def heading_section_of(report, heading):
    return report.split(heading, 1)[1].split("\n## ", 1)[0]


def test_IN10_each_known_path_is_listed_with_its_agent_and_its_size_in_characters(tmp_path):
    copy = copy_audit_fixture(tmp_path, OTHER_AGENTS_REPO)
    rows = other_agent_rows(audit_report_of(copy))
    expected = [[agent, name, str(len((copy / name).read_text(encoding="utf-8"))), ""] for agent, name in KNOWN_FILES]
    assert rows == expected, f"got {rows}"


def test_IN10_the_size_is_in_characters_and_not_in_bytes(tmp_path):
    copy = copy_audit_fixture(tmp_path, OTHER_AGENTS_REPO)
    row = next(row for row in other_agent_rows(audit_report_of(copy)) if row[1] == NON_ASCII_FILE)
    characters = len((copy / NON_ASCII_FILE).read_text(encoding="utf-8"))
    byte_size = len((copy / NON_ASCII_FILE).read_bytes())
    assert row[2] == str(characters) and byte_size != characters, f"got {row}, characters {characters}, bytes {byte_size}"


@pytest.mark.parametrize(("agent", "name"), KNOWN_FILES, ids=[name for _, name in KNOWN_FILES])
def test_IN10_a_file_at_one_known_path_gives_one_row_for_its_agent(tmp_path, agent, name):
    write_tree(tmp_path, {name: "x"})
    found = find_other_agent_files(tmp_path)
    assert [(item.agent, item.path, item.characters, item.note) for item in found] == [(agent, name, 1, "")], f"got {found}"


@pytest.mark.parametrize("name", UNLISTED_PATHS)
def test_IN10_a_file_at_a_path_that_is_not_in_the_table_is_not_listed(tmp_path, name):
    write_tree(tmp_path, {name: "x"})
    report = audit_report_of(tmp_path)
    assert SECTION_HEADING not in report, f"{name} is not a known path, so the report must have no section: {report!r}"


def test_IN10_the_section_is_absent_when_the_folder_has_no_file_of_another_agent(tmp_path):
    write_tree(tmp_path, {CLAUDE_SKILL: CLAUDE_SKILL_TEXT})
    report = audit_report_of(tmp_path)
    assert SECTION_HEADING not in report, f"the folder has no file of another agent, so the report must have no section: {report!r}"


def test_IN10_a_folder_at_a_known_path_is_not_listed(tmp_path):
    (tmp_path / KNOWN_FILES[0][1]).mkdir(parents=True)
    assert find_other_agent_files(tmp_path) == [], "a folder is not a file of another agent"


def test_IN10_a_file_that_is_not_text_says_not_readable_with_the_reason_and_the_audit_goes_on(tmp_path):
    agent, name = KNOWN_FILES[0]
    (tmp_path / name).parent.mkdir(parents=True)
    (tmp_path / name).write_bytes(NOT_UTF8)
    rows = other_agent_rows(audit_report_of(tmp_path))
    assert rows == [[agent, name, "", "not readable (UnicodeDecodeError)"]], f"got {rows}"


def test_IN10_a_link_to_a_file_outside_the_folder_is_not_read(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    write_tree(tmp_path, {"outside.txt": OUTSIDE_TEXT})
    agent, name = KNOWN_FILES[2]
    (repo / name).parent.mkdir(parents=True)
    (repo / name).symlink_to(tmp_path / "outside.txt")
    report = audit_report_of(repo)
    assert other_agent_rows(report) == [[agent, name, "", "not readable (PathOutsideRoot)"]], f"got {report!r}"
    assert OUTSIDE_TEXT not in report, f"the report holds the text behind the link: {report!r}"


def test_IN11_the_section_lists_no_component_and_adds_nothing_to_the_counts(tmp_path):
    copy = copy_audit_fixture(tmp_path, OTHER_AGENTS_REPO)
    report = audit_report_of(copy)
    components = heading_section_of(report, "## Components")
    assert NO_COMPONENTS_LINE in components and TOTAL_LINE_PART not in components, f"a file of another agent became a component: {components!r}"
    assert "| Kind |" not in components, f"the components table has a header, so it has rows: {components!r}"


def test_IN11_a_claude_component_is_the_only_one_counted_beside_the_files_of_other_agents(tmp_path):
    copy = copy_audit_fixture(tmp_path, OTHER_AGENTS_REPO)
    write_tree(copy, {CLAUDE_SKILL: CLAUDE_SKILL_TEXT})
    report = audit_report_of(copy)
    components = heading_section_of(report, "## Components")
    assert f"1{TOTAL_LINE_PART}{len(CLAUDE_SKILL_TEXT)} characters in the folder" in components, f"got {components!r}"
    assert len(other_agent_rows(report)) == len(KNOWN_FILES), f"got {report!r}"


def test_IN11_the_files_get_no_usage_row_no_proposal_and_no_prose_cost(tmp_path):
    copy = copy_audit_fixture(tmp_path, OTHER_AGENTS_REPO)
    report = audit_report_of(copy)
    for _, name in KNOWN_FILES:
        outside = [heading for heading in ("## Usage", "## Rules", "## Proposed changes", "## Prose") if name in heading_section_of(report, heading)]
        assert outside == [], f"{name} appears in {outside}: {report!r}"
    assert NO_CHANGE_LINE in heading_section_of(report, "## Proposed changes"), f"a proposal follows from files of other agents: {report!r}"


def test_IN11_the_section_says_that_the_files_are_not_audited_and_not_counted(tmp_path):
    copy = copy_audit_fixture(tmp_path, OTHER_AGENTS_REPO)
    section = heading_section_of(audit_report_of(copy), SECTION_HEADING)
    missing = [part for part in SECTION_NOTE_PARTS if part not in section]
    assert missing == [], f"the section lacks {missing}: {section!r}"


def test_IN11_the_limits_say_that_files_of_other_agents_are_listed_and_not_audited(tmp_path):
    copy = copy_audit_fixture(tmp_path, OTHER_AGENTS_REPO)
    limits = audit_report_of(copy).split("## Limits")[1]
    assert LIMIT_LINE in limits, f"the limits lack {LIMIT_LINE!r}: {limits!r}"
