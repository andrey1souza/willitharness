TESTS = (
    'tests/gates/test_neutral_core.py',
)

SOURCE = 'scripts/gates/neutral_core.py'

MUTANTS = (
    ('neutral-core-package-import-not-followed', SOURCE, 'if isinstance(node, ast.ImportFrom) and node.module == PACKAGE:', 'if False:'),
    ('neutral-core-from-module-import-not-followed', SOURCE, 'elif isinstance(node, ast.ImportFrom) and node.module and node.module.startswith(PACKAGE_PREFIX):', 'elif False:'),
    ('neutral-core-plain-import-not-followed', SOURCE, 'elif isinstance(node, ast.Import):', 'elif False:'),
    ('neutral-core-import-inside-a-function-not-followed', SOURCE, 'for node in ast.walk(ast.parse((source_folder / f"{name}.py").read_text())):', 'for node in ast.parse((source_folder / f"{name}.py").read_text()).body:'),
    ('neutral-core-name-that-is-not-a-module-is-an-edge', SOURCE, 'imported = {module for module in found if (source_folder / f"{module}.py").is_file()}', 'imported = found'),
    ('neutral-core-chain-loses-its-first-steps', SOURCE, 'paths[imported] = [*paths[module], imported]', 'paths[imported] = [module, imported]'),
    ('neutral-core-longest-chain-is-reported', SOURCE, 'key=lambda module: (len(paths[module]), module)', 'key=lambda module: (-len(paths[module]), module)'),
    ('neutral-core-no-adapter-is-listed', SOURCE, 'adapters = set(lists["adapter"])', 'adapters = set()'),
    ('neutral-core-unlisted-module-accepted', SOURCE, '        if not homes:\n', '        if False:\n'),
    ('neutral-core-module-in-two-lists-accepted', SOURCE, '        elif len(homes) > 1:\n', '        elif False:\n'),
    ('neutral-core-listed-module-with-no-file-accepted', SOURCE, 'for name in lists[list_name] if name not in files)', 'for name in lists[list_name] if False)'),
    ('neutral-core-coverage-errors-are-dropped', SOURCE, '    if coverage:\n        return coverage\n', ''),
    ('neutral-core-neutral-reach-accepted', SOURCE, '        if chain:\n', '        if False:\n'),
    ('neutral-core-clean-debt-accepted', SOURCE, '        if not claude_reach(source_folder, name, adapters):\n', '        if False:\n'),
    ('neutral-core-wiring-held-to-the-neutral-rule', SOURCE, 'for name in lists["neutral"]:\n        chain', 'for name in (*lists["neutral"], *lists["wiring"]):\n        chain'),
    ('neutral-core-debt-list-not-in-the-names', SOURCE, 'LIST_NAMES = ("neutral", "adapter", "wiring", "debt")', 'LIST_NAMES = ("neutral", "adapter", "wiring")'),
    ('neutral-core-chain-separator-changed', SOURCE, 'CHAIN_SEPARATOR = " -> "', 'CHAIN_SEPARATOR = ", "'),
    ('neutral-core-source-folder-moved', SOURCE, 'SOURCE_FOLDER = Path("src") / PACKAGE', 'SOURCE_FOLDER = Path("source") / PACKAGE'),
    ('neutral-core-adapter-dropped-from-the-lists', SOURCE, '        "claude_sandbox",\n', ''),
    ('neutral-core-wiring-dropped-from-the-lists', SOURCE, '        "agents",\n', ''),
    ('neutral-core-debt-dropped-from-the-lists', SOURCE, '        "agent_line",\n', ''),
    ('neutral-core-check-not-registered', SOURCE, 'CHECKS = {"neutral-core-has-no-claude-imports": registered_neutral_core_errors}', 'CHECKS = {}'),
)
