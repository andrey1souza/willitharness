SOURCE = 'scripts/gates/plugin_checks.py'

TESTS = (
    'tests/gates/test_plugin_checks.py',
)

MUTANTS = (
    ('plugin-manifest-version-not-required', SOURCE, 'MANIFEST_FIELDS = ("name", "version", "description")', 'MANIFEST_FIELDS = ("name", "description")'),
    ('plugin-blank-manifest-field-accepted', SOURCE, ' or not str(manifest.get(field, "")).strip()]', ']'),
    ('plugin-sentence-of-twenty-one-words-accepted', SOURCE, 'if len(WORD.findall(sentence)) > MAX_SENTENCE_WORDS', 'if len(WORD.findall(sentence)) > MAX_SENTENCE_WORDS + 1'),
    ('plugin-sentence-of-twenty-words-rejected', SOURCE, 'if len(WORD.findall(sentence)) > MAX_SENTENCE_WORDS', 'if len(WORD.findall(sentence)) >= MAX_SENTENCE_WORDS'),
    ('plugin-report-phrase-not-required', SOURCE, '"Paid tests", REPORT_PHRASE, CAP_PHRASE)', '"Paid tests", CAP_PHRASE)'),
    ('plugin-cap-phrase-not-required', SOURCE, '"Paid tests", REPORT_PHRASE, CAP_PHRASE)', '"Paid tests", REPORT_PHRASE)'),
    ('plugin-paid-command-copied-not-read', SOURCE, 'for name in (COMMAND_NAME, paid_command):', 'for name in (COMMAND_NAME, "paid-step"):'),
    ('plugin-unknown-command-accepted', SOURCE, 'for command in sorted(set(named_commands(body)) - {COMMAND_NAME, paid_command})', 'for command in sorted(set())'),
    ('plugin-any-code-span-is-a-command', SOURCE, 'if len(parts) > 1 and parts[0] == PROGRAM]', 'if len(parts) > 1]'),
    ('plugin-cap-option-not-in-skill', SOURCE, 'if CAP_OPTION not in body:', 'if False:'),
    ('plugin-cap-option-not-in-usage', SOURCE, 'if CAP_OPTION not in usage:', 'if False:'),
    ('plugin-worst-case-not-required', SOURCE, 'if formula not in body:', 'if False:'),
    ('plugin-worst-case-formula-from-the-wrong-side', SOURCE, '.partition(FORMULA_MARK)[2]', '.partition(FORMULA_MARK)[0]'),
    ('plugin-quoted-rules-not-required', SOURCE, 'for sentence in quoted if sentence not in body]', 'for sentence in quoted if False]'),
    ('plugin-step-order-not-checked', SOURCE, 'if positions != sorted(positions):', 'if False:'),
    ('plugin-worst-case-outside-the-order', SOURCE, 'CAP_PHRASE, formula, f"{PROGRAM} {paid_command}")', 'CAP_PHRASE, f"{PROGRAM} {paid_command}")'),
    ('plugin-report-outside-the-order', SOURCE, '(COMMAND_TEXT, REPORT_PHRASE, CAP_PHRASE, formula,', '(COMMAND_TEXT, CAP_PHRASE, formula,'),
    ('plugin-cap-outside-the-order', SOURCE, '(COMMAND_TEXT, REPORT_PHRASE, CAP_PHRASE, formula,', '(COMMAND_TEXT, REPORT_PHRASE, formula,'),
    ('plugin-tool-list-not-required', SOURCE, 'if not allowed:', 'if False:'),
    ('plugin-paid-command-allowed-without-asking', SOURCE, 'elif paid_command in allowed:', 'elif False:'),
    ('plugin-notebook-edit-not-removed', SOURCE, 'WRITE_TOOLS = ("Edit", "Write", "NotebookEdit")', 'WRITE_TOOLS = ("Edit", "Write")'),
    ('plugin-removed-tools-not-required', SOURCE, 'if missing:\n        errors.append(f"{SKILL_FILE} does not list', 'if False:\n        errors.append(f"{SKILL_FILE} does not list'),
    ('plugin-comma-list-not-split', SOURCE, 'TOOL_SEPARATOR = re.compile(r"[\\s,]+")', 'TOOL_SEPARATOR = re.compile(r"\\s+")'),
    ('plugin-paid-step-checks-dropped', SOURCE, '*paid_step_errors(root, body), ', ''),
    ('plugin-tool-checks-dropped', SOURCE, '*tool_errors(fields, paid_command), ', ''),
)
