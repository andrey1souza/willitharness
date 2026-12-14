TESTS = (
    'tests/unit/test_paths_unit.py',
)

SOURCE = 'src/willitharness/paths.py'

MUTANTS = (
    ('paths-traversal-not-refused', SOURCE, 'if not resolved.is_relative_to(resolved_root):', 'if False:'),
    ('paths-links-and-dots-not-resolved', SOURCE, '(resolved_root / candidate).resolve()', '(resolved_root / candidate).absolute()'),
    ('paths-sibling-with-the-same-prefix-accepted', SOURCE, 'if not resolved.is_relative_to(resolved_root):', 'if not str(resolved).startswith(str(resolved_root)):'),
    ('paths-linked-root-not-resolved', SOURCE, 'resolved_root = root.resolve()', 'resolved_root = root'),
)
