TESTS = (
    'tests/gates/test_mutant_coverage.py',
)

SOURCE = 'scripts/gates/mutant_coverage.py'

MUTANTS = (
    ('mutant-coverage-exempt-file-with-logic-accepted', SOURCE, 'if relative in NO_LOGIC_FILES and not holds_only_constants(path.read_text()):', 'if False:'),
    ('mutant-coverage-every-file-is-exempt-from-the-row', SOURCE, 'if relative not in NO_LOGIC_FILES and relative not in mutated:', 'if False:'),
    ('mutant-coverage-exempt-file-needs-a-row', SOURCE, 'if relative not in NO_LOGIC_FILES and relative not in mutated:', 'if relative not in mutated:'),
    ('mutant-coverage-rows-are-read-by-name', SOURCE, 'MUTANT_SOURCE_INDEX = 1', 'MUTANT_SOURCE_INDEX = 0'),
    ('mutant-coverage-a-file-of-assignments-counts-as-constants', SOURCE, 'isinstance(node.value, ast.Constant)', 'isinstance(node.value, ast.AST)'),
    ('mutant-coverage-check-not-registered', SOURCE, 'CHECKS = {"source-files-have-mutants": registered_source_mutant_errors}', 'CHECKS = {}'),
)
