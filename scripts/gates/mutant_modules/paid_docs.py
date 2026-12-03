TESTS = (
    'tests/gates/test_paid_docs.py',
)

DOCS = 'scripts/gates/paid_docs.py'

MUTANTS = (
    ('paid-docs-accepts-any-row', DOCS, '    if rows[0] != expected:', '    if False:'),
    ('paid-docs-accepts-a-missing-row', DOCS, '    if len(rows) != 1:', '    if len(rows) > 1:'),
    ('paid-docs-skips-the-usage-check', DOCS, '    if command not in usage_commands(usage_text((root / CLI_SOURCE).read_text())):', '    if False:'),
    ('paid-docs-leaves-out-the-last-sentence', DOCS, ', "REPORT_SENTENCE", "STATE_SENTENCE")', ', "REPORT_SENTENCE")'),
    ('paid-docs-reads-the-wrong-command-name', DOCS, 'COMMAND_NAME = "PAID_COMMAND"', 'COMMAND_NAME = "PAID_SUMMARY_SENTENCE"'),
)
