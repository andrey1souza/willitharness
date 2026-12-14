TESTS = (
    'tests/unit/test_agent_registry_unit.py',
)

SOURCE = 'src/willitharness/agents.py'

MUTANTS = (
    ('registry-adds-a-second-entry', SOURCE, 'AGENTS = {CLAUDE.name: CLAUDE}', 'AGENTS = {CLAUDE.name: CLAUDE, "extra": CLAUDE}'),
)
