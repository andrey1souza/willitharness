TESTS = (
    'tests/unit/test_effect_unit.py',
    'tests/golden/test_golden_tables.py',
)

SOURCE = 'src/willitharness/effect.py'

MUTANTS = (
    ('effect-first-higher-reads-as-raises', SOURCE, 'Verdict.FIRST_HIGHER: EffectResult.RULE_LOWERS_VIOLATIONS,', 'Verdict.FIRST_HIGHER: EffectResult.RULE_RAISES_VIOLATIONS,'),
    ('effect-first-lower-reads-as-lowers', SOURCE, 'Verdict.FIRST_LOWER: EffectResult.RULE_RAISES_VIOLATIONS,', 'Verdict.FIRST_LOWER: EffectResult.RULE_LOWERS_VIOLATIONS,'),
    ('effect-small-sample-reads-as-no-effect', SOURCE, 'Verdict.INCONCLUSIVE_SMALL_N: EffectResult.NOT_ENOUGH_RUNS,', 'Verdict.INCONCLUSIVE_SMALL_N: EffectResult.NO_MEASURABLE_EFFECT,'),
    ('effect-high-noise-floor-keeps-the-effect', SOURCE, 'if noise is NoiseStatus.NOISE_OK else', 'if noise is not NoiseStatus.NOISE_UNMEASURED else'),
    ('effect-unmeasured-noise-keeps-the-effect', SOURCE, 'if noise is NoiseStatus.NOISE_OK else', 'if noise is not NoiseStatus.NOISE_FLOOR_TOO_HIGH else'),
)
