SOURCE = 'src/willitharness/recommend.py'
RULE_CLASS = 'src/willitharness/rule_class.py'

TESTS = (
    'tests/gates/test_recommend.py',
    'tests/property/test_diff_properties.py',
)

MUTANTS = (
    ('diff-splits-on-any-line-break', SOURCE, 'old = KEPT_LINE.findall(text)', 'old = text.splitlines(keepends=True)'),
    ('duplicates-numbered-on-any-line-break', SOURCE, 'enumerate(text_lines(texts[path]), start=1)', 'enumerate(texts[path].splitlines(), start=1)'),
    ('pointer-lines-split-on-any-line-break', SOURCE, 'text_lines(piece.text) for piece', 'piece.text.splitlines() for piece'),
    ('rules-numbered-on-any-line-break', RULE_CLASS, 'enumerate(text_lines(text), start=1)', 'enumerate(text.splitlines(), start=1)'),
)
