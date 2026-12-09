TESTS = (
    'tests/gates/test_usage.py',
)

SOURCE = 'src/willitharness/usage.py'

MUTANTS = (
    ('usage-temp-prefix-matches-any-name', SOURCE, 'name.startswith(prefix + FOLDER_NAME_FILLER)', 'name.startswith(prefix)'),
    ('usage-temp-folder-itself-is-not-temp', SOURCE, 'name == prefix or name.startswith', 'False or name.startswith'),
    ('usage-temp-folder-list-misses-var-folders', SOURCE, 'Path("/private/tmp"), Path("/var/folders"), Path("/private/var/folders")', 'Path("/private/tmp"), Path("/private/var/folders")'),
    ('usage-temp-folder-list-misses-private-tmp', SOURCE, 'Path("/tmp"), Path("/private/tmp"), Path("/var/folders")', 'Path("/tmp"), Path("/var/folders")'),
    ('usage-machine-temp-folder-not-read', SOURCE, '(*TEMP_FOLDERS, machine_temp)', '(*TEMP_FOLDERS,)'),
    ('usage-read-folders-ignores-the-machine-temp-folder', SOURCE, 'temp_prefixes(Path(tempfile.gettempdir()).resolve())', 'temp_prefixes(Path("/nonexistent-temp"))'),
    ('usage-own-folder-is-left-out-in-temp', SOURCE, 'if owner != own and is_temp_folder_name(owner, prefixes):', 'if is_temp_folder_name(owner, prefixes):'),
    ('usage-temp-sessions-are-still-read', SOURCE, '                    reading.left_out.add((owner, path.stem))\n                else:', '                    reading.left_out.add((owner, path.stem))\n                    read_transcript(reading, path, owner == own, (owner, path.stem))\n                else:'),
    ('usage-left-out-count-is-zero', SOURCE, 'LEFT_OUT_LINE.format(count=len(reading.left_out))', 'LEFT_OUT_LINE.format(count=0)'),
    ('usage-left-out-sessions-are-not-recorded', SOURCE, '                    reading.left_out.add((owner, path.stem))', '                    pass'),
    ('usage-left-out-line-is-not-printed', SOURCE, '    lines.append(LEFT_OUT_LINE.format(count=len(reading.left_out)))\n', ''),
)
