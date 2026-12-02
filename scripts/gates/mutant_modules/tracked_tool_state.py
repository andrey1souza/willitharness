SOURCE = 'scripts/gates/tracked_paths.py'

TESTS = (
    'tests/gates/test_tracked_tool_state.py',
)

MUTANTS = (
    ('omc-folder-not-listed', SOURCE, 'TOOL_STATE_FOLDERS = (".omc",)', 'TOOL_STATE_FOLDERS = (".omc-none",)'),
    ('file-name-checked-as-folder', SOURCE, 'PurePosixPath(name).parts[:-1]', 'PurePosixPath(name).parts'),
    ('top-level-folder-skipped', SOURCE, 'PurePosixPath(name).parts[:-1]', 'PurePosixPath(name).parts[1:-1]'),
    ('name-containing-the-folder-matched', SOURCE, 'any(part in TOOL_STATE_FOLDERS for part in', 'any(folder in name for folder in TOOL_STATE_FOLDERS for part in'),
)
