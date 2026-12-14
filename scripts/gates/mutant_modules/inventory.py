TESTS = (
    'tests/gates/test_inventory.py',
)

INVENTORY = 'src/willitharness/inventory.py'
USAGE = 'src/willitharness/usage.py'
PROSE = 'src/willitharness/prose_cost.py'
USAGE_FIXED_LINE = "    elif item.kind in (KIND_GIT_HOOK, KIND_HOOKIFY) or"
USAGE_MOD_LINES = "    if item.kind == KIND_MOD:\n        return mod_row(item, reading)\n"
LINK_LINE = "        if path.is_symlink():"
FILE_LINE = "            found.append(file_component(root, KIND_HOOKIFY, relative, lambda text: SCRIPT_NO))"

MUTANTS = (
    ('inventory-lists-a-hooks-file-of-another-agent', INVENTORY, 'for name in ("hooks.json", "hooks/hooks.json"))', 'for name in ("hooks.json", "hooks/hooks.json")) + (Path(".codex") / "hooks.json",)'),
    ('inventory-hookify-pattern-matches-any-name', INVENTORY, 'HOOKIFY_PATTERN = "hookify.*.local.md"', 'HOOKIFY_PATTERN = "hookify*"'),
    ('inventory-hookify-searches-below-the-folder', INVENTORY, "(root / HOOKIFY_FOLDER).glob(HOOKIFY_PATTERN)", "(root / HOOKIFY_FOLDER).rglob(HOOKIFY_PATTERN)"),
    ('inventory-hookify-link-is-not-told-from-a-file', INVENTORY, LINK_LINE, "        if False:"),
    ('inventory-hookify-follows-a-live-link', INVENTORY, LINK_LINE, "        if path.is_symlink() and not path.exists():"),
    ('inventory-hookify-link-gets-a-size', INVENTORY, "relative.name, None, SCRIPT_NO, HOOKIFY_LINK_NOTE))\n        elif", "relative.name, 0, SCRIPT_NO, HOOKIFY_LINK_NOTE))\n        elif"),
    ('inventory-hookify-file-gets-no-size', INVENTORY, FILE_LINE, "            found.append(Component(KIND_HOOKIFY, relative.as_posix(), relative.name, None, SCRIPT_NO, HOOKIFY_LINK_NOTE))"),
    ('inventory-hookify-note-drops-ecc', INVENTORY, "the ECC hookify plugin", "the hookify plugin"),
    ('inventory-hookify-note-claims-a-measurement', INVENTORY, "; predicted, not verified:", ":"),
    ('inventory-hookify-usage-row-is-counted', USAGE, USAGE_FIXED_LINE, "    elif item.kind in (KIND_GIT_HOOK,) or"),
    ('inventory-mod-usage-row-is-counted', USAGE, USAGE_MOD_LINES, ""),
    ('inventory-mod-kind-is-missing-from-the-usage-allow-list', USAGE, "KIND_HOOKIFY, KIND_MOD), f\"usage_row", "KIND_HOOKIFY), f\"usage_row"),
    ('inventory-mod-modules-are-prose-components', PROSE, "PROSE_COMPONENT_KINDS = (KIND_SKILL, *", 'PROSE_COMPONENT_KINDS = (KIND_SKILL, "mod module", *'),
    ('inventory-mod-owned-files-are-never-recorded', INVENTORY, 'owners.update(dict.fromkeys(closure.texts, f"{path} {specifier}"))', 'owners.update({})'),
    ('inventory-mod-already-counted-note-is-dropped', INVENTORY, 'ALREADY_COUNTED.format(owner=closure.owner) if closure.owner else ""', '""'),
    ('inventory-mod-code-size-note-is-dropped', INVENTORY, "parts = ([reason] if reason else []) + ([] if closure.problem else [CODE_SIZE_NOTE])", "parts = [reason] if reason else []"),
    ('inventory-mod-modules-key-is-ignored-beside-hooks', INVENTORY, "    if MODULES_KEY in document:", "    if MODULES_KEY in document and HOOKS_KEY not in document:"),
    ('inventory-mod-hooks-key-is-ignored-beside-modules', INVENTORY, "    if HOOKS_KEY in document or MODULES_KEY not in document:", "    if MODULES_KEY not in document:"),
    ('inventory-mod-size-counts-bytes', INVENTORY, "sum(map(len, closure.texts.values()))", "sum(len(text.encode()) for text in closure.texts.values())"),
    ('inventory-table-cell-keeps-line-breaks', INVENTORY, "    for mark, shown in CELL_LINE_BREAKS:", "    for mark, shown in ():"),
    ('inventory-a-hooks-file-with-no-row-is-refused', INVENTORY, '    assert isinstance(found, list), f"hook_components returned', '    assert found, f"hook_components returned'),
    ('inventory-mod-empty-modules-list-is-silent', INVENTORY, "        return [Component(KIND_MOD, path, MODULES_KEY, None, SCRIPT_NO, NO_MODULE_LISTED)]", "        return []"),
    ('inventory-mod-wrong-shape-modules-gets-a-size', INVENTORY, "        return [Component(KIND_MOD, path, MODULES_KEY, None, SCRIPT_NO, UNSUPPORTED)]", "        return [Component(KIND_MOD, path, MODULES_KEY, 0, SCRIPT_NO, UNSUPPORTED)]"),
)
