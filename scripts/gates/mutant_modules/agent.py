TESTS = (
    'tests/unit/test_agent_registry_unit.py',
)

SOURCE = 'src/willitharness/agent.py'

MUTANTS = (
    ('agent-mutable', SOURCE, '@dataclass(frozen=True)', '@dataclass'),
    ('agent-fields-swapped', SOURCE, '    cost: Callable\n    model_of: Callable\n', '    model_of: Callable\n    cost: Callable\n'),
    ('agent-unavailable-not-an-exception', SOURCE, 'class AgentUnavailable(Exception):', 'class AgentUnavailable(object):'),
)
