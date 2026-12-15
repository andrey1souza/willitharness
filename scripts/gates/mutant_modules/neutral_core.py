TESTS = (
    'tests/gates/test_neutral_core.py',
)

SOURCE = 'scripts/gates/neutral_core.py'

MUTANTS = (
    ('neutral-core-relative-import-not-followed', SOURCE, 'named = relative_names(node) if isinstance(node, ast.ImportFrom) and node.level else', 'named = relative_names(node) if False else'),
    ('neutral-core-relative-import-above-the-package-followed', SOURCE, 'if node.level > PACKAGE_LEVEL:', 'if False:'),
    ('neutral-core-relative-import-of-the-package-names-no-modules', SOURCE, '    if node.module is None:\n', '    if False:\n'),
    ('neutral-core-relative-import-follows-the-wrong-part', SOURCE, 'named = {node.module.split(".")[0]}', 'named = {node.module.split(".")[1]}'),
    ('neutral-core-syntax-error-not-caught', SOURCE, '    except SyntaxError as error:\n', '    except KeyError as error:\n'),
    ('neutral-core-unreadable-modules-are-dropped', SOURCE, '    if unreadable:\n        return unreadable\n', ''),
    ('neutral-core-unreadable-module-errors-are-lost', SOURCE, '        except UnreadableModule as error:\n            errors.append(str(error))\n', '        except UnreadableModule:\n            pass\n'),
    ('neutral-core-package-import-not-followed', SOURCE, '        if node.module == PACKAGE:\n', '        if False:\n'),
    ('neutral-core-from-module-import-not-followed', SOURCE, '        elif node.module and node.module.startswith(PACKAGE_PREFIX):', '        elif False:'),
    ('neutral-core-plain-import-not-followed', SOURCE, 'elif isinstance(node, ast.Import):', 'elif False:'),
    ('neutral-core-import-inside-a-function-not-followed', SOURCE, '        for node in ast.walk(tree):', '        for node in tree.body:'),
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
