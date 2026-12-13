import json
from dataclasses import dataclass
from pathlib import Path

from willitharness.hook_code import COMMAND_KEY, HOOKS_KEY, MODULES_KEY, ModuleClosure, module_closure, script_candidates, script_code
from willitharness.load_report import LoadRefused, read_file, shown_path

BASE_FOLDERS = (Path("."), Path(".claude"), Path("plugin"))
HOOKS_FILE_PATHS = tuple(base / name for base in BASE_FOLDERS for name in ("hooks.json", "hooks/hooks.json"))
GIT_HOOKS_FOLDER = Path(".githooks")
HOOKIFY_FOLDER = Path(".claude")
HOOKIFY_PATTERN = "hookify.*.local.md"
SKILLS_FOLDER_NAME = "skills"
SKILL_FILE_NAME = "SKILL.md"
PROSE_FOLDERS = (("agent", "agents"), ("command", "commands"))
PROSE_SUFFIX = ".md"
KIND_HOOK = "hook"
KIND_GIT_HOOK = "git hook"
KIND_HOOKIFY = "hookify rule"
KIND_SKILL = "skill"
KIND_MOD = "mod module"
UNSUPPORTED = "unsupported format"
NO_MODULE_LISTED = "no module listed"
ALREADY_COUNTED = "already counted in {owner}"
CODE_SIZE_NOTE = "code size, not context cost"
NOTE_SEPARATOR = "; "
HOOKIFY_LINK_NOTE = "symbolic link, not read; predicted, not verified: the ECC hookify plugin does not load it"
CELL_BAR = "\\|"
CELL_LINE_BREAKS = (("\n", "\\n"), ("\r", "\\r"))
NOT_READABLE = "not readable ({reason})"
SCRIPT_YES = "yes"
SCRIPT_NO = "no"
EMPTY_REPORT = ["No components found."]
USER_LEVEL_TITLE = "User-level files, not in the total above:"
TOTAL_LINE = "{count} components, {characters} characters in the folder. Components with no size are not summed."


@dataclass(frozen=True)
class Component:
    kind: str
    path: str
    name: str
    characters: int | None
    backed: str
    note: str


def table_cell(text):
    assert isinstance(text, str), f"table_cell needs text, got {text!r}."
    cell = text.replace("|", CELL_BAR)
    for mark, shown in CELL_LINE_BREAKS:
        cell = cell.replace(mark, shown)
    assert not any(mark in cell for mark, _ in CELL_LINE_BREAKS), f"table_cell left a line break in {cell!r}. Rule: a table row is one line."
    return cell


def refusal_note(error):
    assert isinstance(error, LoadRefused), f"refusal_note needs a LoadRefused, got {error!r}."
    reason = type(error.__cause__).__name__ if error.__cause__ else type(error).__name__
    note = NOT_READABLE.format(reason=reason)
    assert reason in note, f"refusal_note lost the reason {reason!r}: {note!r}"
    return note


def unreadable(kind, relative, name, error):
    assert isinstance(relative, Path) and kind and name, f"unreadable needs a Path, a kind and a name, got {relative!r}, {kind!r}, {name!r}."
    component = Component(kind, relative.as_posix(), name, None, SCRIPT_NO, refusal_note(error))
    assert component.characters is None and component.note, f"an unreadable component has no size and has a reason: {component!r}"
    return component


def hook_entries(text):
    assert isinstance(text, str), f"hook_entries needs text, got {text!r}."
    found = []
    events = json.loads(text)[HOOKS_KEY]
    assert isinstance(events, dict), f"hook_entries needs an object of events, got {events!r}."
    for event, groups in events.items():
        for group in groups:
            for hook in group[HOOKS_KEY]:
                if COMMAND_KEY in hook:
                    found.append((event, group.get("matcher", ""), hook[COMMAND_KEY]))
    assert all(isinstance(command, str) for _, _, command in found), f"a hook command is not text: {found!r}"
    return found


def claude_hook_components(root, relative, text):
    assert isinstance(root, Path) and root.is_dir(), f"claude_hook_components needs the project folder, got {root!r}."
    try:
        entries = hook_entries(text)
    except (json.JSONDecodeError, AttributeError, KeyError, TypeError, AssertionError):
        return [Component(KIND_HOOK, relative.as_posix(), relative.name, len(text), SCRIPT_NO, UNSUPPORTED)]
    folder = root / relative.parent
    found = []
    hook_names = [f"{event} {matcher}".strip() for event, matcher, _ in entries]
    for hook_name, (_, _, command) in zip(hook_names, entries):
        scripts = [texts[0] for name in script_candidates(command) if (texts := script_code(root, [root, folder, folder.parent], name))]
        found.append(Component(KIND_HOOK, relative.as_posix(), hook_name, len(command) + sum(map(len, scripts)), SCRIPT_YES if scripts else SCRIPT_NO, ""))
    assert len(found) == len(entries), f"claude_hook_components lost a hook of {entries!r}"
    return found


def module_note(closure):
    assert isinstance(closure, ModuleClosure), f"module_note needs a ModuleClosure, got {closure!r}."
    reason = closure.problem or (ALREADY_COUNTED.format(owner=closure.owner) if closure.owner else "")
    parts = ([reason] if reason else []) + ([] if closure.problem else [CODE_SIZE_NOTE])
    note = NOTE_SEPARATOR.join(parts)
    assert (CODE_SIZE_NOTE in note) == (not closure.problem), f"module_note gave {note!r} for {closure!r}. Rule: a row with a size says it is code size."
    return note


def module_components(root, relative, listed):
    assert isinstance(root, Path) and root.is_dir(), f"module_components needs the project folder, got {root!r}."
    path = relative.as_posix()
    if not isinstance(listed, list) or not all(isinstance(item, str) for item in listed):
        return [Component(KIND_MOD, path, MODULES_KEY, None, SCRIPT_NO, UNSUPPORTED)]
    if not listed:
        return [Component(KIND_MOD, path, MODULES_KEY, None, SCRIPT_NO, NO_MODULE_LISTED)]
    owners = {}
    found = []
    for specifier in listed:
        closure = module_closure(root, relative.parent, specifier, owners)
        owners.update(dict.fromkeys(closure.texts, f"{path} {specifier}"))
        size = None if closure.problem else sum(map(len, closure.texts.values()))
        found.append(Component(KIND_MOD, path, specifier, size, SCRIPT_NO if closure.problem else SCRIPT_YES, module_note(closure)))
    assert len(found) == len(listed), f"module_components lost a module of {listed!r}"
    return found


def parsed_object(text):
    assert isinstance(text, str), f"parsed_object needs text, got {text!r}."
    try:
        document = json.loads(text)
    except json.JSONDecodeError:
        document = None
    result = document if isinstance(document, dict) else {}
    assert isinstance(result, dict), f"parsed_object returned {result!r}. Rule: an object."
    return result


def hook_components(root, relative):
    assert isinstance(root, Path) and root.is_dir(), f"hook_components needs the project folder, got {root!r}."
    try:
        text = read_file(root, relative)
    except LoadRefused as error:
        return [unreadable(KIND_HOOK, relative, relative.name, error)]
    document = parsed_object(text)
    found = []
    if HOOKS_KEY in document or MODULES_KEY not in document:
        found += claude_hook_components(root, relative, text)
    if MODULES_KEY in document:
        found += module_components(root, relative, document[MODULES_KEY])
    assert isinstance(found, list), f"hook_components returned {found!r}. Rule: a list of components."
    return found


def file_component(root, kind, relative, backed):
    assert isinstance(root, Path) and root.is_dir(), f"file_component needs the project folder, got {root!r}."
    assert isinstance(relative, Path) and callable(backed), f"file_component needs a Path and a function, got {relative!r} and {backed!r}."
    name = relative.parent.name if kind == KIND_SKILL else relative.name
    try:
        text = read_file(root, relative)
    except LoadRefused as error:
        return unreadable(kind, relative, name, error)
    component = Component(kind, relative.as_posix(), name, len(text), backed(text), "")
    assert component.characters == len(text), f"file_component changed the size of {relative}: {component!r}"
    return component


def names_script(root, relative):
    assert isinstance(root, Path) and root.is_dir(), f"names_script needs the project folder, got {root!r}."
    assert isinstance(relative, Path), f"names_script needs a Path, got {relative!r}."
    folders = [root, root / relative.parent]
    check = lambda text: SCRIPT_YES if any(script_code(root, folders, name) for name in script_candidates(text)) else SCRIPT_NO
    assert callable(check), f"names_script must return a function, got {check!r} for {relative!r}."
    return check


def prose_paths(root):
    assert isinstance(root, Path) and root.is_dir(), f"prose_paths needs the project folder, got {root!r}."
    found = []
    for base in BASE_FOLDERS:
        found += [(KIND_SKILL, path.relative_to(root)) for path in sorted((root / base / SKILLS_FOLDER_NAME).glob(f"*/{SKILL_FILE_NAME}")) if path.is_file()]
        for kind, folder in PROSE_FOLDERS:
            found += [(kind, path.relative_to(root)) for path in sorted((root / base / folder).glob(f"*{PROSE_SUFFIX}")) if path.is_file()]
    assert all((root / path).is_file() for _, path in found), f"prose_paths returned a non-file: {found!r}"
    return found


def git_hook_paths(root):
    assert isinstance(root, Path) and root.is_dir(), f"git_hook_paths needs the project folder, got {root!r}."
    found = [path.relative_to(root) for path in sorted((root / GIT_HOOKS_FOLDER).glob("*")) if path.is_file()]
    assert all((root / path).is_file() for path in found), f"git_hook_paths returned a non-file: {found!r}"
    return found


def hookify_components(root):
    assert isinstance(root, Path) and root.is_dir(), f"hookify_components needs the project folder, got {root!r}."
    found = []
    for path in sorted((root / HOOKIFY_FOLDER).glob(HOOKIFY_PATTERN)):
        relative = path.relative_to(root)
        if path.is_symlink():
            found.append(Component(KIND_HOOKIFY, relative.as_posix(), relative.name, None, SCRIPT_NO, HOOKIFY_LINK_NOTE))
        elif path.is_file():
            found.append(file_component(root, KIND_HOOKIFY, relative, lambda text: SCRIPT_NO))
    assert all(item.kind == KIND_HOOKIFY for item in found), f"hookify_components returned another kind: {found!r}."
    assert all(item.characters is not None or item.note for item in found), f"a hookify component with no size needs a note: {found!r}."
    return found


def build_inventory(root):
    assert isinstance(root, Path) and root.is_dir(), f"build_inventory needs the project folder as a Path, got {root!r}. Fix: pass the folder."
    found = []
    for relative in HOOKS_FILE_PATHS:
        if (root / relative).is_file():
            found += hook_components(root, relative)
    for relative in git_hook_paths(root):
        found.append(file_component(root, KIND_GIT_HOOK, relative, lambda text: SCRIPT_YES))
    for kind, relative in prose_paths(root):
        found.append(file_component(root, kind, relative, names_script(root, relative)))
    found += hookify_components(root)
    assert all(isinstance(item, Component) for item in found), f"build_inventory found a non-component: {found!r}"
    return found


def inventory_lines(root, above):
    assert isinstance(above, dict), f"inventory_lines needs the dict of files above the project, got {above!r}."
    components = build_inventory(root)
    lines = list(EMPTY_REPORT)
    if components:
        header = ["| Kind | Path | Name | Characters | Script-backed | Note |", "|---|---|---|---|---|---|"]
        rows = [f"| {item.kind} | {table_cell(item.path)} | {table_cell(item.name)} | {'' if item.characters is None else item.characters} | {item.backed} | {table_cell(item.note)} |" for item in components]
        total = sum(item.characters or 0 for item in components)
        lines = [*header, *rows, "", TOTAL_LINE.format(count=len(components), characters=total)]
    if above:
        lines += ["", USER_LEVEL_TITLE, *[f"- {shown_path(root, path)}: {len(text)} characters" for path, text in sorted(above.items())]]
    assert lines, "inventory_lines returned no line"
    return lines
