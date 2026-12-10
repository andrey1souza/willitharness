TESTS = (
    'tests/gates/test_usage.py',
)

SOURCE = 'src/willitharness/usage.py'
RECOMMEND = 'src/willitharness/recommend.py'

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
    ('usage-plugin-disabled-is-never-read', SOURCE, 'Reading(plugin_disabled=plugin_is_disabled(root, folders))', 'Reading()'),
    ('usage-one-disabled-folder-beats-an-enabled-one', SOURCE, 'disabled = bool(flags) and not any(flags)', 'disabled = bool(flags) and not all(flags)'),
    ('usage-no-flag-means-disabled', SOURCE, 'disabled = bool(flags) and not any(flags)', 'disabled = not any(flags)'),
    ('usage-plugin-key-matches-any-longer-name', SOURCE, 'key.startswith(name + ENABLED_PLUGIN_SEPARATOR)', 'key.startswith(name)'),
    ('usage-plugin-key-ignores-the-name', SOURCE, 'key.startswith(name + ENABLED_PLUGIN_SEPARATOR) and isinstance(flag, bool)', 'isinstance(flag, bool)'),
    ('usage-plugin-flag-need-not-be-a-boolean', SOURCE, 'key.startswith(name + ENABLED_PLUGIN_SEPARATOR) and isinstance(flag, bool)', 'key.startswith(name + ENABLED_PLUGIN_SEPARATOR)'),
    ('usage-plugin-name-need-not-be-text', SOURCE, 'result = name if isinstance(name, str) and name else None', 'result = name'),
    ('usage-plugin-manifest-not-read', SOURCE, 'manifest = json.loads(read_file(root, PLUGIN_MANIFEST))', 'manifest = {PLUGIN_NAME_KEY: "plug"}'),
    ('usage-second-settings-file-not-read', SOURCE, 'for folder in claude_folders(folders) for flag in enabled_flags', 'for folder in claude_folders(folders)[:1] for flag in enabled_flags'),
    ('usage-repo-component-gets-the-disabled-note', SOURCE, 'if shipped and reading.plugin_disabled:', 'if reading.plugin_disabled:'),
    ('usage-disabled-row-has-no-note', SOURCE, 'SCOPE_ALL, PLUGIN_DISABLED_NOTE]', 'SCOPE_ALL, ""]'),
    ('usage-settings-of-another-tool-are-read', SOURCE, 'for folder in claude_folders(folders) for flag', 'for folder in folders for flag'),
    ('usage-manifest-too-deep-stops-the-audit', SOURCE, 'except (LoadRefused, *UNREADABLE_LINE_ERRORS):', 'except (LoadRefused, ValueError):'),
    ('usage-settings-too-deep-stop-the-audit', SOURCE, 'except (OSError, *UNREADABLE_LINE_ERRORS):', 'except (OSError, ValueError):'),
    ('usage-disabled-plugin-is-recommended-from-usage', RECOMMEND, '    if reading.plugin_disabled and is_shipped(item):\n        return Usage.NOT_OBSERVABLE\n', ''),
    ('usage-repo-component-is-undecided-in-a-disabled-plugin', RECOMMEND, 'if reading.plugin_disabled and is_shipped(item):', 'if reading.plugin_disabled:'),
)
