TESTS = (
    'tests/golden/test_golden_tables.py',
    'tests/unit/test_decision_unit.py',
    'tests/unit/test_effect_unit.py',
    'tests/unit/test_verdict_unit.py',
)

SOURCE = 'src/willitharness/vocabulary.py'

MUTANTS = (
    ('vocabulary-verdict-name-changed', SOURCE, 'FIRST_HIGHER = "FirstHigher"', 'FIRST_HIGHER = "FirstHigh"'),
    ('vocabulary-noise-status-name-changed', SOURCE, 'NOISE_OK = "NoiseOk"', 'NOISE_OK = "NoiseOK"'),
    ('vocabulary-decision-name-changed', SOURCE, 'REPLACE_WITH_GUARD = "ReplaceWithGuard"', 'REPLACE_WITH_GUARD = "ReplaceWithScript"'),
    ('vocabulary-guard-result-name-changed', SOURCE, 'GUARD_WORSE = "GuardWorse"', 'GUARD_WORSE = "GuardWorst"'),
    ('vocabulary-effect-member-removed', SOURCE, '    NOT_ENOUGH_RUNS = "NotEnoughRuns"\n', ''),
)
