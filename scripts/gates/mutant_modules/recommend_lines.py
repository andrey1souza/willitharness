SOURCE = 'src/willitharness/recommend.py'
RULE_CLASS = 'src/willitharness/rule_class.py'

TESTS = (
    'tests/gates/test_recommend.py',
    'tests/property/test_diff_properties.py',
)

MUTANTS = (
    ('diff-splits-on-any-line-break', SOURCE, 'old = KEPT_LINE.findall(text)', 'old = text.splitlines(keepends=True)'),
    ('duplicates-numbered-on-any-line-break', SOURCE, 'enumerate(text_lines(texts[path]), start=1)', 'enumerate(texts[path].splitlines(), start=1)'),
    ('pointer-lines-split-on-any-line-break', SOURCE, 'text_lines(piece.text) for piece in pieces}\n    found = {}', 'piece.text.splitlines() for piece in pieces}\n    found = {}'),
    ('deletable-lines-split-on-any-line-break', SOURCE, 'text_lines(piece.text) for piece in pieces}\n    found = {\n', 'piece.text.splitlines() for piece in pieces}\n    found = {\n'),
    ('delete-in-on-demand-file', SOURCE, 'if always[path] and SHELL_INJECTION not in', 'if SHELL_INJECTION not in'),
    ('delete-shell-injection-line', SOURCE, 'if always[path] and SHELL_INJECTION not in lines[path][number - 1]', 'if always[path]'),
    ('component-duplicate-from-found-duplicates', SOURCE, 'item.path in deleted', 'item.path in {path for path, _ in duplicate_lines(pieces)}'),
    ('component-backed-from-inventory', SOURCE, 'item.path in pointed', 'item.backed == "yes"'),
    ('component-deleted-from-any-edit', SOURCE, 'if None in lines.values()}', 'if lines}'),
    ('component-edits-without-rules', SOURCE, 'changes, _ = proposed_edits(root, audited, pieces)', 'changes, _ = proposed_edits(root, [], pieces)'),
    ('rules-numbered-on-any-line-break', RULE_CLASS, 'enumerate(text_lines(text), start=1)', 'enumerate(text.splitlines(), start=1)'),
)
