TESTS = (
    'tests/gates/test_entry_point_exit_code.py',
)

SOURCE = 'src/willitharness/__main__.py'

MUTANTS = (
    ('module-entry-drops-the-exit-code', SOURCE, 'sys.exit(entry_point())', 'entry_point()'),
    ('module-entry-always-exits-zero', SOURCE, 'sys.exit(entry_point())', 'entry_point()\nsys.exit(0)'),
)
