import json
import re
from dataclasses import dataclass
from pathlib import Path

from willitharness.load_report import SETTINGS_FOLDER, LoadRefused, configured_hooks, read_file
from willitharness.paths import PathOutsideRoot, inside

GUARD_EVENT = "PreToolUse"
HOOK_FILE_NAME = "hooks.json"
SKIPPED_FOLDERS = frozenset({".git", "node_modules", ".venv"})
SKIPPED_PATHS = (Path(".claude") / "worktrees",)
SCRIPT_TOKEN = re.compile(r"[^\s\"']+\.(?:sh|bash|py|js|mjs|cjs|ts|rb)\b")
VARIABLE_PREFIX = re.compile(r"^\$\{?\w+\}?/")
RELATIVE_IMPORT = re.compile(r"""(?:from|import|require\()\s*['"](\.{1,2}/[^'"]+)['"]""")
HOOKS_KEY = "hooks"
COMMAND_KEY = "command"
MODULES_KEY = "modules"
MODULE_SUFFIXES = (".ts", ".tsx", ".js", ".mjs", ".cjs")
MODULE_INDEX_FILES = tuple(f"index{suffix}" for suffix in MODULE_SUFFIXES)
MODULE_NOT_FOUND = "module not found"
MODULE_OUTSIDE = "module outside the folder"
MODULE_UNREADABLE = "module not readable"


def skipped(relative):
    assert isinstance(relative, Path) and not relative.is_absolute(), f"skipped needs a relative Path, got {relative!r}. Fix: pass the path inside the project."
    result = bool(SKIPPED_FOLDERS.intersection(relative.parts)) or any(relative.is_relative_to(path) for path in SKIPPED_PATHS)
    assert isinstance(result, bool), f"skipped returned {result!r}"
    return result


def hook_files(root):
    assert isinstance(root, Path) and root.is_dir(), f"hook_files needs the project folder, got {root!r}. Fix: pass the folder."
    found = sorted(path for path in root.rglob(HOOK_FILE_NAME) if not skipped(path.relative_to(root)))
    assert all(path.is_file() for path in found), f"hook_files returned a non-file: {found!r}"
    return found


def commands_of_file(root, path):
    assert isinstance(root, Path) and root.is_dir(), f"commands_of_file needs the project folder, got {root!r}. Fix: pass the folder."
    assert isinstance(path, Path), f"commands_of_file needs a Path, got {path!r}. Fix: pass the hooks file."
    try:
        events = json.loads(read_file(root, path.relative_to(root))).get(HOOKS_KEY, {})
        groups = events.get(GUARD_EVENT, [])
        commands = [hook[COMMAND_KEY] for group in groups for hook in group[HOOKS_KEY] if COMMAND_KEY in hook]
    except (LoadRefused, json.JSONDecodeError, AttributeError, KeyError, TypeError):
        commands = []
    assert all(isinstance(command, str) for command in commands), f"commands_of_file found a non-text command in {path}: {commands!r}"
    return commands


def settings_commands(root):
    assert root.is_dir(), f"{root} is not a directory. Fix: pass the project folder."
    found = [hook.command for hook in configured_hooks(root) if hook.event == GUARD_EVENT]
    assert all(isinstance(command, str) for command in found), f"settings_commands found a non-text command: {found!r}"
    return found


def script_candidates(command):
    assert isinstance(command, str), f"script_candidates needs the command text, got {command!r}. Fix: pass the hook command."
    names = [VARIABLE_PREFIX.sub("", token) for token in SCRIPT_TOKEN.findall(command)]
    assert all(name for name in names), f"script_candidates found an empty name in {command!r}"
    return names


def readable_file(root, path):
    assert isinstance(root, Path) and root.is_dir(), f"readable_file needs the project folder, got {root!r}. Fix: pass the folder."
    try:
        resolved = inside(root, path)
        text = resolved.read_text(encoding="utf-8") if resolved.is_file() else None
    except (PathOutsideRoot, OSError, UnicodeDecodeError):
        return None
    assert text is None or isinstance(text, str), f"readable_file returned {text!r}. Rule: text or None."
    return None if text is None else (resolved, text)


def script_code(root, base_folders, name):
    assert isinstance(root, Path) and root.is_dir(), f"script_code needs the project folder, got {root!r}. Fix: pass the folder."
    for folder in base_folders:
        first = readable_file(root, folder / name)
        if first is None:
            continue
        resolved, text = first
        texts = [text]
        for specifier in RELATIVE_IMPORT.findall(text):
            imported = readable_file(root, resolved.parent / specifier)
            texts += [imported[1]] if imported else []
        assert texts and texts[0] == text, f"script_code lost the script text of {name}: {texts!r}"
        return texts
    return []


def guard_texts(root):
    assert isinstance(root, Path) and root.is_dir(), f"guard_texts needs the project folder, got {root!r}. Fix: pass the folder."
    sources = [(root / SETTINGS_FOLDER, command) for command in settings_commands(root)]
    sources += [(path.parent, command) for path in hook_files(root) for command in commands_of_file(root, path)]
    texts = []
    for folder, command in sources:
        texts.append(command)
        bases = [root, folder, folder.parent]
        for name in script_candidates(command):
            texts += script_code(root, bases, name)
    assert all(isinstance(text, str) for text in texts), f"guard_texts found non-text: {texts!r}"
    return texts


@dataclass(frozen=True)
class ModuleClosure:
    problem: str
    texts: dict
    owner: str


def module_candidates(exact):
    assert isinstance(exact, Path), f"module_candidates needs a Path, got {exact!r}. Fix: pass the path as written in the specifier."
    found = [exact, *(Path(f"{exact}{suffix}") for suffix in MODULE_SUFFIXES), *(exact / name for name in MODULE_INDEX_FILES)]
    assert found[0] == exact, f"module_candidates lost the exact name of {exact!r}: {found!r}"
    return found


def module_file(root, base, specifier):
    assert isinstance(root, Path) and root.is_dir(), f"module_file needs the project folder, got {root!r}. Fix: pass the folder."
    assert isinstance(specifier, str), f"module_file needs a specifier, got {specifier!r}. Fix: pass the text of the path."
    found = None
    for candidate in module_candidates(base / specifier) if specifier else []:
        try:
            resolved = inside(root, candidate)
            is_module = resolved.is_file()
        except (OSError, ValueError):
            continue
        if is_module:
            found = resolved
            break
    assert found is None or found.is_file(), f"module_file returned a non-file: {found!r}"
    return found


def relative_module_imports(root, folder, text):
    assert isinstance(text, str), f"relative_module_imports needs the module text, got {text!r}. Fix: pass text."
    found = []
    for specifier in RELATIVE_IMPORT.findall(text):
        try:
            path = module_file(root, folder, specifier)
        except PathOutsideRoot:
            continue
        if path is not None:
            found.append(path)
    assert all(path.is_file() for path in found), f"relative_module_imports returned a non-file: {found!r}"
    return found


def module_file_text(root, path):
    assert isinstance(root, Path) and root.is_dir(), f"module_file_text needs the project folder, got {root!r}. Fix: pass the folder."
    try:
        text = inside(root, path).read_text(encoding="utf-8")
    except (PathOutsideRoot, OSError, UnicodeDecodeError):
        text = None
    assert text is None or isinstance(text, str), f"module_file_text returned {text!r}. Rule: text or None."
    return text


def module_closure(root, base, specifier, owners):
    assert isinstance(root, Path) and root.is_dir(), f"module_closure needs the project folder, got {root!r}. Fix: pass the folder."
    assert isinstance(owners, dict), f"module_closure needs the dict of owned files, got {owners!r}. Fix: pass a dict from file to owner."
    try:
        entry = module_file(root, base, specifier)
    except PathOutsideRoot:
        return ModuleClosure(MODULE_OUTSIDE, {}, "")
    if entry is None:
        return ModuleClosure(MODULE_NOT_FOUND, {}, "")
    if entry in owners:
        return ModuleClosure("", {}, owners[entry])
    entry_text = module_file_text(root, entry)
    if entry_text is None:
        return ModuleClosure(MODULE_UNREADABLE, {}, "")
    texts = {entry: entry_text}
    pending = list(reversed(relative_module_imports(root, entry.parent, entry_text)))
    while pending:
        path = pending.pop()
        text = None if path in owners or path in texts else module_file_text(root, path)
        if text is not None:
            texts[path] = text
            pending += reversed(relative_module_imports(root, path.parent, text))
    assert entry in texts, f"module_closure lost the text of {specifier}: {texts!r}"
    return ModuleClosure("", texts, "")
