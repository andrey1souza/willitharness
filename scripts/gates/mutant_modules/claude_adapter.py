TESTS = (
    'tests/unit/test_agent_registry_unit.py',
)

SOURCE = 'src/willitharness/claude_adapter.py'

MUTANTS = (
    ('adapter-default-model-is-the-binary', SOURCE, '    claude_agent.DEFAULT_MODEL,\n', '    claude_agent.CLAUDE_BINARY,\n'),
    ('adapter-cost-is-the-version', SOURCE, '    claude_agent.transcript_cost,\n', '    claude_agent.claude_version,\n'),
    ('adapter-runners-swapped', SOURCE, '    claude_runner,\n    claude_runner_for_cli,\n', '    claude_runner_for_cli,\n    claude_runner,\n'),
    ('adapter-version-key-is-the-name', SOURCE, '    VERSION_KEY,\n', '    AGENT_NAME,\n'),
)
