TESTS = (
    'tests/gates/test_inventory.py',
)

INVENTORY = 'src/willitharness/inventory.py'
USAGE = 'src/willitharness/usage.py'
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
    ('inventory-hookify-usage-row-is-counted', USAGE, "    elif item.kind in (KIND_GIT_HOOK, KIND_HOOKIFY) or", "    elif item.kind == KIND_GIT_HOOK or"),
)
