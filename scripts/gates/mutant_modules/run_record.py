TESTS = (
    'tests/unit/test_stream_unit.py',
    'tests/unit/test_agent_registry_unit.py',
    'tests/bdd/test_stream_scenarios.py',
)

SOURCE = 'src/willitharness/run_record.py'

MUTANTS = (
    ('substring-program-match', SOURCE, 'return any(program in words for program in needed_programs)', 'return any(program in command for program in needed_programs)'),
    ('attempt-ignores-the-program', SOURCE, 'return any(needs_program(command, (program,)) for command in record.commands)', 'return bool(record.commands)'),
    ('run-record-mutable', SOURCE, '@dataclass(frozen=True)', '@dataclass'),
    ('semicolon-not-a-separator', SOURCE, 'COMMAND_SEPARATORS = re.compile(r"[\\s;&|()]+")', 'COMMAND_SEPARATORS = re.compile(r"[\\s&|()]+")'),
)
