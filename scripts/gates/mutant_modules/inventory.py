TESTS = (
    'tests/gates/test_inventory.py',
)

INVENTORY = 'src/willitharness/inventory.py'

MUTANTS = (
    ('inventory-lists-a-hooks-file-of-another-agent', INVENTORY, 'for name in ("hooks.json", "hooks/hooks.json"))', 'for name in ("hooks.json", "hooks/hooks.json")) + (Path(".codex") / "hooks.json",)'),
)
