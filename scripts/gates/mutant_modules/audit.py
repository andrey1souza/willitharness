TESTS = (
    'tests/unit/test_rule_class_unit.py',
    'tests/gates/test_audit.py',
)

RULE_CLASS = 'src/willitharness/rule_class.py'
AUDIT = 'src/willitharness/audit.py'
CLI = 'src/willitharness/cli.py'
HOOK_CODE = 'src/willitharness/hook_code.py'

MUTANTS = (
    ('audit-any-file-counts-as-a-script', RULE_CLASS, 'SCRIPT_SUFFIXES = (".sh", ".bash", ".zsh", ".py", ".js", ".mjs", ".ts", ".rb")', 'SCRIPT_SUFFIXES = (".sh", ".bash", ".zsh", ".py", ".js", ".mjs", ".ts", ".rb", ".md")'),
    ('audit-a-missing-script-counts', RULE_CLASS, "        found = inside(root, relative).is_file()", "        found = True"),
    ('audit-a-script-outside-the-repo-counts', RULE_CLASS, "inside(root, relative).is_file()", "(root / relative).is_file()"),
    ('audit-a-bare-script-name-is-not-searched', RULE_CLASS, "    return lone_file_named(root, candidate) if FOLDER_SEPARATOR not in candidate else None", "    return None"),
    ('audit-a-script-with-a-folder-is-searched-by-name', RULE_CLASS, "lone_file_named(root, candidate) if FOLDER_SEPARATOR not in candidate else None", "lone_file_named(root, candidate)"),
    ('audit-a-script-at-the-root-gives-way-to-a-folder-copy', RULE_CLASS, "    if file_inside(root, candidate):\n        return candidate", "    if False:\n        return candidate"),
    ('audit-two-files-of-one-name-give-a-claim', RULE_CLASS, "return found[0] if len(found) == 1 else None", "return found[0] if found else None"),
    ('audit-a-dot-folder-is-searched', RULE_CLASS, "if not kept.startswith(SKIPPED_FOLDER_PREFIX) and kept not in SKIPPED_FOLDERS]", "if kept not in SKIPPED_FOLDERS]"),
    ('audit-node-modules-is-searched', RULE_CLASS, 'SKIPPED_FOLDERS = ("node_modules", "__pycache__")', 'SKIPPED_FOLDERS = ("__pycache__",)'),
    ('audit-pycache-is-searched', RULE_CLASS, 'SKIPPED_FOLDERS = ("node_modules", "__pycache__")', 'SKIPPED_FOLDERS = ("node_modules",)'),
    ('audit-the-walk-follows-links', RULE_CLASS, "os.walk(root)", "os.walk(root, followlinks=True)"),
    ('audit-a-link-out-of-the-folder-counts-by-name', RULE_CLASS, "            if file_inside(root, relative):", "            if True:"),
    ('audit-a-found-path-is-only-its-name', RULE_CLASS, "relative = (Path(folder) / name).relative_to(root).as_posix()", "relative = name"),
    ('audit-a-name-with-no-file-reads-as-shared', RULE_CLASS, "len(files_named(root, candidate)) > 1", "len(files_named(root, candidate)) > 0"),
    ('audit-two-files-do-not-read-as-shared', RULE_CLASS, "len(files_named(root, candidate)) > 1", "len(files_named(root, candidate)) > 2"),
    ('audit-a-name-with-a-folder-part-reads-as-shared', RULE_CLASS, "FOLDER_SEPARATOR not in candidate and len(files_named", "len(files_named"),
    ('audit-the-shared-reason-is-ignored', RULE_CLASS, "    reason = REASON_SHARED_NAME.format(path=shared[0]) if shared else reason", "    reason = reason"),
    ('audit-a-bare-word-is-a-command', RULE_CLASS, "    bare = len(span.split()) == 1", "    bare = False"),
    ('audit-a-span-needs-no-cue', RULE_CLASS, "        direction = REQUIRES if REQUIRE_CUE.search(window) else None", "        direction = REQUIRES"),
    ('audit-a-ban-reads-as-a-requirement', RULE_CLASS, "    elif FORBID_CUE.search(window):\n        direction = FORBIDS", "    elif FORBID_CUE.search(window):\n        direction = REQUIRES"),
    ('audit-bullets-inside-fences-count', RULE_CLASS, "        elif fenced:\n            continue", "        elif False:\n            continue"),
    ('audit-continuation-lines-are-dropped', RULE_CLASS, "        elif open_rule and CONTINUATION.match(line):", "        elif False:"),
    ('audit-the-prediction-label-changes', AUDIT, 'PREDICTION_LABEL = "predicted, not verified; a paid probe confirms it"', 'PREDICTION_LABEL = "predicted"'),
    ('audit-writes-the-import-to-the-repo', AUDIT, '    assert diff.startswith("--- "), f"import_diff built', '    path.write_text(new)\n    assert diff.startswith("--- "), f"import_diff built'),
    ('audit-proposes-an-entry-when-a-guard-exists', AUDIT, '        elif not guarded(texts, entry["name"]):', "        else:"),
    ('audit-proposes-an-entry-for-a-required-command', AUDIT, "        if verdict.direction != FORBIDS:", "        if False:"),
    ('audit-proposes-an-entry-for-a-file-that-does-not-load', AUDIT, "        if verdict.label != COMMAND or item.loads == MASKED_LOADS:", "        if verdict.label != COMMAND:"),
    ('audit-never-shortens-a-rule', AUDIT, "SHORT_LIMIT = 60", "SHORT_LIMIT = 600"),
    ('audit-drops-the-flag-pattern', AUDIT, '    blocked = {"program": program, **({"flag_pattern": patterns[0]} if patterns else {})}', '    blocked = {"program": program}'),
    ('audit-any-hook-event-is-a-guard', HOOK_CODE, 'GUARD_EVENT, []', 'GUARD_EVENT, []) or events.get("PostToolUse", []'),
    ('audit-any-settings-hook-event-is-a-guard', HOOK_CODE, 'if hook.event == GUARD_EVENT]', 'if True]'),
    ('audit-hook-code-is-ignored', AUDIT, '    found = any(pattern.search(text) for text in texts)', '    found = any(pattern.search(text) for text in texts[:0])'),
    ('audit-follows-imports-without-limit', HOOK_CODE, '            texts += [imported[1]] if imported else []', '            texts += [imported[1]] if imported else []\n            texts += script_code(root, [resolved.parent], specifier)'),
    ('audit-reads-code-outside-the-repo', HOOK_CODE, '        resolved = inside(root, path)', '        resolved = (root / path).resolve()'),
    ('audit-refusal-exits-zero', CLI, "        print(refusal, file=sys.stderr)\n        return EXIT_DOMAIN_FAILURE", "        print(refusal, file=sys.stderr)\n        return EXIT_OK"),
)
