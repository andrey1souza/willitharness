import os
from dataclasses import dataclass
from pathlib import Path

from willitharness.inventory import refusal_note, table_cell
from willitharness.load_report import LoadRefused, read_file

OTHER_AGENT_FILES = (
    ("Codex", Path("integrations/codex-hooks.json")),
    ("Codex", Path(".codex-plugin/plugin.json")),
    ("OpenCode", Path("integrations/opencode.js")),
    ("Pi", Path("integrations/pi.js")),
)
SECTION_HEADING = "## Files of other agents (not audited)"
SECTION_NOTE = "Willitharness audits Claude Code only. It lists these files and does not audit them. They are not components and not in the counts."
TABLE_HEADER = ("| Agent | Path | Characters | Note |", "|---|---|---|---|")


@dataclass(frozen=True)
class OtherAgentFile:
    agent: str
    path: str
    characters: int | None
    note: str


def other_agent_file(root, agent, relative):
    assert isinstance(root, Path) and root.is_dir(), f"other_agent_file needs the project folder, got {root!r}."
    assert isinstance(relative, Path) and agent, f"other_agent_file needs a Path and an agent name, got {relative!r} and {agent!r}."
    try:
        text = read_file(root, relative)
    except LoadRefused as error:
        return OtherAgentFile(agent, relative.as_posix(), None, refusal_note(error))
    found = OtherAgentFile(agent, relative.as_posix(), len(text), "")
    assert found.characters == len(text), f"other_agent_file changed the size of {relative}: {found!r}"
    return found


def find_other_agent_files(root):
    assert isinstance(root, Path) and root.is_dir(), f"find_other_agent_files needs the project folder, got {root!r}."
    found = [other_agent_file(root, agent, relative) for agent, relative in OTHER_AGENT_FILES if os.path.isfile(root / relative)]
    assert len(found) <= len(OTHER_AGENT_FILES), f"find_other_agent_files found more files than the table lists: {found!r}"
    return found


def other_agent_sections(root):
    assert isinstance(root, Path) and root.is_dir(), f"other_agent_sections needs the project folder, got {root!r}."
    found = find_other_agent_files(root)
    rows = [f"| {table_cell(item.agent)} | {table_cell(item.path)} | {'' if item.characters is None else item.characters} | {table_cell(item.note)} |" for item in found]
    sections = [[SECTION_HEADING, "", SECTION_NOTE, "", *TABLE_HEADER, *rows]] if found else []
    assert len(sections) == bool(found), f"other_agent_sections gave {sections!r} for {found!r}. Rule: one section when a file is found, none otherwise."
    return sections
