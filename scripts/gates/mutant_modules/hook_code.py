TESTS = (
    'tests/gates/test_inventory.py',
)

SOURCE = 'src/willitharness/hook_code.py'
IMPORT_LINE = "            pending += reversed(relative_module_imports(root, path.parent, text))"
CANDIDATE_LINE = '    found = [exact, *(Path(f"{exact}{suffix}") for suffix in MODULE_SUFFIXES), *(exact / name for name in MODULE_INDEX_FILES)]'
SUFFIX_LINE = 'MODULE_SUFFIXES = (".ts", ".tsx", ".js", ".mjs", ".cjs")'

MUTANTS = (
    ('hook-code-modules-follow-imports-one-level-only', SOURCE, IMPORT_LINE, "            pending += []"),
    ('hook-code-modules-count-a-file-twice', SOURCE, "            texts[path] = text\n", "            texts[path] = text * 2\n"),
    ('hook-code-modules-drop-the-seen-set-across-modules', SOURCE, "None if path in owners or path in texts else", "None if path in texts else"),
    ('hook-code-modules-skip-index-files', SOURCE, 'MODULE_INDEX_FILES = tuple(f"index{suffix}" for suffix in MODULE_SUFFIXES)', "MODULE_INDEX_FILES = ()"),
    ('hook-code-modules-skip-the-inside-check', SOURCE, "        resolved = inside(root, candidate)", "        resolved = (root.resolve() / candidate).resolve()"),
    ('hook-code-modules-try-the-index-before-the-suffix', SOURCE, CANDIDATE_LINE, '    found = [exact, *(exact / name for name in MODULE_INDEX_FILES), *(Path(f"{exact}{suffix}") for suffix in MODULE_SUFFIXES)]'),
    ('hook-code-modules-suffix-list-misses-cjs', SOURCE, SUFFIX_LINE, 'MODULE_SUFFIXES = (".ts", ".tsx", ".js", ".mjs")'),
    ('hook-code-modules-follow-a-dynamic-import', SOURCE, r"(?:from|import|require\()", r"(?:from|import\(?|require\()"),
    ('hook-code-modules-count-an-unreadable-entry', SOURCE, "    if entry_text is None:", "    if False:"),
    ('hook-code-modules-lookup-oserror-is-not-caught', SOURCE, "        except (OSError, ValueError):", "        except ValueError:"),
    ('hook-code-modules-lookup-valueerror-is-not-caught', SOURCE, "        except (OSError, ValueError):", "        except OSError:"),
    ('hook-code-modules-empty-specifier-is-looked-up', SOURCE, "for candidate in module_candidates(base / specifier) if specifier else []:", "for candidate in module_candidates(base / specifier):"),
    ('hook-code-modules-ignore-the-owner-of-the-entry', SOURCE, "    if entry in owners:", "    if False:"),
)
