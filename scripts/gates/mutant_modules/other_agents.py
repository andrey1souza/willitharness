TESTS = (
    'tests/gates/test_other_agents.py',
)

OTHER_AGENTS = 'src/willitharness/other_agents.py'
AUDIT = 'src/willitharness/audit.py'
OPENCODE_ROW = '    ("OpenCode", Path("integrations/opencode.js")),\n'
PI_ROW = '    ("Pi", Path("integrations/pi.js")),\n'
SECTION_LINE = "    sections = [[SECTION_HEADING, \"\", SECTION_NOTE, \"\", *TABLE_HEADER, *rows]] if found else []"
REFUSED_LINE = "        return OtherAgentFile(agent, relative.as_posix(), None, refusal_note(error))"

MUTANTS = (
    ('other-agents-the-pi-path-is-dropped', OTHER_AGENTS, PI_ROW, ""),
    ('other-agents-the-opencode-path-is-dropped', OTHER_AGENTS, OPENCODE_ROW, ""),
    ('other-agents-the-codex-plugin-path-is-wrong', OTHER_AGENTS, 'Path(".codex-plugin/plugin.json")', 'Path(".codex/plugin.json")'),
    ('other-agents-the-codex-hooks-path-is-wrong', OTHER_AGENTS, 'Path("integrations/codex-hooks.json")', 'Path("codex-hooks.json")'),
    ('other-agents-an-agent-name-is-wrong', OTHER_AGENTS, '("Pi", Path("integrations/pi.js"))', '("Codex", Path("integrations/pi.js"))'),
    ('other-agents-a-folder-counts-as-a-file', OTHER_AGENTS, "os.path.isfile(root / relative)", "os.path.exists(root / relative)"),
    ('other-agents-a-missing-file-is-listed', OTHER_AGENTS, "os.path.isfile(root / relative)", "True"),
    ('other-agents-the-size-counts-bytes', OTHER_AGENTS, 'found = OtherAgentFile(agent, relative.as_posix(), len(text), "")', 'found = OtherAgentFile(agent, relative.as_posix(), len(text.encode()), "")'),
    ('other-agents-an-unreadable-file-stops-the-audit', OTHER_AGENTS, "    except LoadRefused as error:", "    except ZeroDivisionError as error:"),
    ('other-agents-an-unreadable-file-gets-a-size', OTHER_AGENTS, REFUSED_LINE, REFUSED_LINE.replace("None", "0")),
    ('other-agents-an-unreadable-file-gets-no-reason', OTHER_AGENTS, REFUSED_LINE, REFUSED_LINE.replace("refusal_note(error)", '""')),
    ('other-agents-the-section-shows-when-nothing-is-found', OTHER_AGENTS, SECTION_LINE, SECTION_LINE.replace("if found", "if True")),
    ('other-agents-the-section-heading-loses-its-warning', OTHER_AGENTS, 'SECTION_HEADING = "## Files of other agents (not audited)"', 'SECTION_HEADING = "## Files of other agents"'),
    ('other-agents-the-note-claims-an-audit', OTHER_AGENTS, "It lists these files and does not audit them.", "It lists and audits these files."),
    ('other-agents-the-note-says-they-are-counted', OTHER_AGENTS, " They are not components and not in the counts.", ""),
    ('other-agents-the-size-column-is-dropped', OTHER_AGENTS, "| {'' if item.characters is None else item.characters} |", "|"),
    ('other-agents-the-section-is-not-in-the-report', AUDIT, "        *other_agent_sections(root),\n", ""),
    ('other-agents-the-limit-says-the-files-are-not-listed', AUDIT, "Files of other agents are listed, not audited.", "Files of other agents are not listed."),
    ('other-agents-the-limit-drops-the-claude-code-scope', AUDIT, "Claude Code only is audited. ", ""),
)
