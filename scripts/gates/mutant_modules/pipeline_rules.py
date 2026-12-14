TESTS = (
    'tests/unit/test_pipeline_unit.py',
)

SOURCE = 'src/willitharness/pipeline_rules.py'

MUTANTS = (
    ('pipeline-refusal-drops-the-rule-prefix', SOURCE, 'super().__init__(f"{rule}: {message}")', 'super().__init__(message)'),
    ('pipeline-refusal-loses-its-rule', SOURCE, '        self.rule = rule', '        self.rule = RO1'),
    ('pipeline-refusal-without-a-fix-accepted', SOURCE, '"Rule:" in message and "Fix:" in message', '"Rule:" in message'),
    ('pipeline-refusal-without-a-rule-accepted', SOURCE, '"Rule:" in message and "Fix:" in message', '"Fix:" in message'),
    ('pipeline-refusal-of-an-unknown-rule-accepted', SOURCE, 'assert rule in RULE_TEXT, f', 'assert rule is not None, f'),
)
