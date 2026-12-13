import json
import re
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

from willitharness.inventory import CELL_BAR, KIND_GIT_HOOK, KIND_HOOK, KIND_HOOKIFY, KIND_MOD, KIND_SKILL, PROSE_SUFFIX, build_inventory
from willitharness.load_report import LoadRefused, read_file
from willitharness.stream import UNREADABLE_LINE_ERRORS

CLAUDE_TRANSCRIPT_FOLDERS = (Path(".claude") / "projects", Path(".claude-thoughtworks") / "projects")
OTHER_TOOL_FOLDERS = (Path(".cursor") / "projects",)
OTHER_TOOL_PARENTS = frozenset(folder.parent.name for folder in OTHER_TOOL_FOLDERS)
TRANSCRIPT_PATTERN = "*/*.jsonl"
TEMP_FOLDERS = (Path("/tmp"), Path("/private/tmp"), Path("/var/folders"), Path("/private/var/folders"))
FOLDER_NAME_UNSAFE = re.compile(r"[^A-Za-z0-9]")
FOLDER_NAME_FILLER = "-"
FOLDER_NAME_LEFTOVER = re.compile(r"[^A-Za-z0-9-]")
PLUGIN_FOLDER_NAME = "plugin"
PLUGIN_MANIFEST = Path(PLUGIN_FOLDER_NAME) / ".claude-plugin" / "plugin.json"
PLUGIN_NAME_KEY = "name"
SETTINGS_FILE_NAME = "settings.json"
ENABLED_PLUGINS_KEY = "enabledPlugins"
ENABLED_PLUGIN_SEPARATOR = "@"
PLUGIN_SEPARATOR = ":"
HOOK_NAME_SEPARATOR = ":"
MATCH_ALL_MATCHERS = ("", "*")
CALL_TOOL_SKILL = "Skill"
CALL_TOOLS_AGENT = frozenset({"Agent", "Task"})
SKILL_ARGUMENT = "skill"
AGENT_ARGUMENT = "subagent_type"
TOOL_USE = "tool_use"
TEXT_BLOCK = "text"
HOOK_RUN_TYPES = frozenset({"hook_success", "hook_non_blocking_error"})
COMMAND_TAG = re.compile(r"<command-name>/([^<\s]+)</command-name>")
CHANNEL_SKILL = "skill"
CHANNEL_AGENT = "agent"
CHANNEL_HOOK = "hook"
CHANNEL_SLASH = "slash"
KIND_AGENT = "agent"
KIND_COMMAND = "command"
KIND_CHANNELS = {KIND_SKILL: (CHANNEL_SKILL, CHANNEL_SLASH), KIND_COMMAND: (CHANNEL_SKILL, CHANNEL_SLASH), KIND_AGENT: (CHANNEL_AGENT,), KIND_HOOK: (CHANNEL_HOOK,)}
CALL_CHANNELS = (CHANNEL_SKILL, CHANNEL_AGENT, CHANNEL_HOOK)
NOT_OBSERVABLE = "not observable"
PLUGIN_DISABLED_NOTE = "plugin disabled in settings: it cannot run, so zero calls does not mean unused"
UNOBSERVED = "unobserved in {sessions} sessions"
UNOBSERVED_WINDOW = " ({oldest} to {newest})"
NOT_FOUND = "folder not found"
NOT_CLAUDE = "not Claude Code transcripts"
NONE_TIME = "none"
SCOPE_ALL = "all folders"
SCOPE_REPO = "this repo"
NO_COMPONENTS = "No components found."
LEFT_OUT_LINE = "- left out: {count} sessions that ran in temp folders. They are test runs, not use."
SCOPE_RULE = "A plugin component counts calls from every project folder. A component of this repository counts only the sessions of the project folder {folder}. This scope rule is Inferred. It is not tested on real data."
HOOK_RULE = "A hook counts the runs whose event and matcher fit its name. Two hooks with the same name show the same count."
PRIVACY_RULE = "The reader keeps names, counts, times and versions. It keeps no message text."
TABLE_HEADER = ("| Kind | Name | Calls | Slash | First | Last | Sessions | Scope | Note |", "|---|---|---|---|---|---|---|---|---|")


@dataclass
class Stats:
    count: int = 0
    first: str | None = None
    last: str | None = None
    sessions: set = field(default_factory=set)


@dataclass
class Window:
    oldest: str | None = None
    newest: str | None = None
    sessions: set = field(default_factory=set)


@dataclass
class Reading:
    stats: dict = field(default_factory=dict)
    windows: dict = field(default_factory=lambda: {True: Window(), False: Window()})
    versions: set = field(default_factory=set)
    unreadable_lines: int = 0
    unreadable_files: int = 0
    read: list = field(default_factory=list)
    not_read: list = field(default_factory=list)
    seen: set = field(default_factory=set)
    left_out: set = field(default_factory=set)
    plugin_disabled: bool = False


def encoded_folder_name(root):
    assert isinstance(root, Path), f"encoded_folder_name needs a Path, got {root!r}."
    name = FOLDER_NAME_UNSAFE.sub(FOLDER_NAME_FILLER, str(root))
    assert FOLDER_NAME_LEFTOVER.search(name) is None, f"encoded_folder_name left an unsafe character in {name!r}"
    return name


def temp_prefixes(machine_temp):
    assert isinstance(machine_temp, Path), f"temp_prefixes needs a Path, got {machine_temp!r}."
    prefixes = frozenset(encoded_folder_name(folder) for folder in (*TEMP_FOLDERS, machine_temp))
    assert len(prefixes) >= len(TEMP_FOLDERS), f"temp_prefixes lost a temp folder of {TEMP_FOLDERS!r}: {prefixes!r}"
    return prefixes


def is_temp_folder_name(name, prefixes):
    assert isinstance(name, str) and isinstance(prefixes, frozenset), f"is_temp_folder_name needs a name and a set of prefixes, got {name!r} and {prefixes!r}."
    inside = any(name == prefix or name.startswith(prefix + FOLDER_NAME_FILLER) for prefix in prefixes)
    assert inside in (True, False), f"is_temp_folder_name computed {inside!r} for {name!r}"
    return inside


def default_folders():
    home = Path.home()
    assert home.is_absolute(), f"default_folders needs an absolute home, got {home!r}. Fix: set HOME."
    folders = tuple(home / folder for folder in (*CLAUDE_TRANSCRIPT_FOLDERS, *OTHER_TOOL_FOLDERS))
    assert all(folder.is_absolute() for folder in folders), f"default_folders gave a relative folder: {folders!r}"
    return folders


def message_texts(record):
    assert isinstance(record, dict), f"message_texts needs an object, got {record!r}."
    message = record.get("message")
    content = message.get("content") if isinstance(message, dict) else None
    if isinstance(content, str):
        return [content]
    blocks = content if isinstance(content, list) else []
    texts = [block.get(TEXT_BLOCK, "") for block in blocks if isinstance(block, dict) and block.get("type") == TEXT_BLOCK and isinstance(block.get(TEXT_BLOCK), str)]
    assert all(isinstance(text, str) for text in texts), f"message_texts gave a non-text item: {texts!r}"
    return texts


def tool_events(record):
    assert isinstance(record, dict), f"tool_events needs an object, got {record!r}."
    message = record.get("message")
    content = message.get("content") if isinstance(message, dict) else None
    events = []
    for block in content if isinstance(content, list) else []:
        if not isinstance(block, dict) or block.get("type") != TOOL_USE or not isinstance(block.get("input"), dict):
            continue
        tool, arguments, call_id = block.get("name"), block["input"], block.get("id")
        if tool == CALL_TOOL_SKILL and isinstance(arguments.get(SKILL_ARGUMENT), str):
            events.append((CHANNEL_SKILL, arguments[SKILL_ARGUMENT], ("call", call_id)))
        if tool in CALL_TOOLS_AGENT and isinstance(arguments.get(AGENT_ARGUMENT), str):
            events.append((CHANNEL_AGENT, arguments[AGENT_ARGUMENT], ("call", call_id)))
    assert all(len(event) == 3 for event in events), f"tool_events gave a malformed event: {events!r}"
    return events


def events_of(record):
    assert isinstance(record, dict), f"events_of needs an object, got {record!r}."
    events = tool_events(record)
    if record.get("type") == "user":
        events += [(CHANNEL_SLASH, name, ("slash", record.get("uuid"))) for text in message_texts(record) for name in COMMAND_TAG.findall(text)]
    attachment = record.get("attachment")
    if isinstance(attachment, dict) and attachment.get("type") in HOOK_RUN_TYPES and isinstance(attachment.get("hookName"), str):
        events.append((CHANNEL_HOOK, attachment["hookName"], ("hook", attachment.get("toolUseID"), attachment.get("hookName"), attachment.get("command"))))
    assert all(len(event) == 3 for event in events), f"events_of gave a malformed event: {events!r}"
    return events


def take(reading, record, in_repo, session):
    assert isinstance(reading, Reading) and isinstance(record, dict), f"take needs a Reading and an object, got {reading!r} and {record!r}."
    assert isinstance(in_repo, bool) and isinstance(session, tuple), f"take needs a flag and a session key, got {in_repo!r} and {session!r}."
    timestamp = record.get("timestamp") if isinstance(record.get("timestamp"), str) else None
    if isinstance(record.get("version"), str):
        reading.versions.add(record["version"])
    for scope in {True, False} if in_repo else {False}:
        window = reading.windows[scope]
        window.sessions.add(session)
        if timestamp:
            window.oldest = min(filter(None, (window.oldest, timestamp)))
            window.newest = max(filter(None, (window.newest, timestamp)))
    for channel, name, key in events_of(record):
        if key[1] is not None and key in reading.seen:
            continue
        reading.seen.add(key)
        stats = reading.stats.setdefault((channel, name, in_repo), Stats())
        stats.count += 1
        stats.sessions.add(session)
        if timestamp:
            stats.first = min(filter(None, (stats.first, timestamp)))
            stats.last = max(filter(None, (stats.last, timestamp)))
    assert reading.windows[False].sessions >= reading.windows[True].sessions, f"the repo sessions are not a part of all sessions: {reading.windows!r}"


def read_transcript(reading, path, in_repo, session):
    assert isinstance(reading, Reading) and isinstance(path, Path), f"read_transcript needs a Reading and a Path, got {reading!r} and {path!r}."
    assert isinstance(in_repo, bool) and isinstance(session, tuple), f"read_transcript needs a flag and a session key, got {in_repo!r} and {session!r}."
    try:
        with path.open(encoding="utf-8", errors="replace") as handle:
            for line in handle:
                if not line.strip():
                    continue
                try:
                    record = json.loads(line)
                except ValueError:
                    record = None
                if isinstance(record, dict):
                    take(reading, record, in_repo, session)
                else:
                    reading.unreadable_lines += 1
    except OSError:
        reading.unreadable_files += 1
    assert reading.unreadable_lines >= 0 and reading.unreadable_files >= 0, f"a count went below zero: {reading!r}"


def plugin_name(root, parse=json.loads):
    assert isinstance(root, Path) and callable(parse), f"plugin_name needs a Path and a parser, got {root!r} and {parse!r}."
    if not root.is_dir():
        return None
    try:
        manifest = parse(read_file(root, PLUGIN_MANIFEST))
    except (LoadRefused, *UNREADABLE_LINE_ERRORS):
        return None
    name = manifest.get(PLUGIN_NAME_KEY) if isinstance(manifest, dict) else None
    result = name if isinstance(name, str) and name else None
    assert result != "", f"plugin_name returned an empty name for {root!r}"
    return result


def enabled_flags(config_folder, name, parse=json.loads):
    assert isinstance(config_folder, Path) and isinstance(name, str) and name and callable(parse), f"enabled_flags needs a Path, a plugin name and a parser, got {config_folder!r}, {name!r} and {parse!r}."
    try:
        settings = parse((config_folder / SETTINGS_FILE_NAME).read_text(encoding="utf-8"))
    except (OSError, *UNREADABLE_LINE_ERRORS):
        return []
    plugins = settings.get(ENABLED_PLUGINS_KEY) if isinstance(settings, dict) else None
    flags = [flag for key, flag in plugins.items() if key.startswith(name + ENABLED_PLUGIN_SEPARATOR) and isinstance(flag, bool)] if isinstance(plugins, dict) else []
    assert all(isinstance(flag, bool) for flag in flags), f"enabled_flags gave a non-flag: {flags!r}"
    return flags


def claude_folders(folders):
    assert isinstance(folders, tuple), f"claude_folders needs a tuple, got {folders!r}."
    kept = tuple(folder for folder in folders if folder.parent.name not in OTHER_TOOL_PARENTS)
    assert set(kept) <= set(folders), f"claude_folders made a folder that is not in {folders!r}: {kept!r}"
    return kept


def plugin_is_disabled(root, folders):
    assert isinstance(root, Path) and isinstance(folders, tuple), f"plugin_is_disabled needs a Path and a tuple, got {root!r} and {folders!r}."
    name = plugin_name(root)
    flags = [flag for folder in claude_folders(folders) for flag in enabled_flags(folder.parent, name)] if name else []
    disabled = bool(flags) and not any(flags)
    assert disabled in (True, False), f"plugin_is_disabled computed {disabled!r} for {root!r}"
    assert not disabled or name, f"plugin_is_disabled named no plugin for {root!r}"
    return disabled


def read_folders(root, folders):
    assert isinstance(root, Path) and isinstance(folders, tuple), f"read_folders needs a Path and a tuple, got {root!r} and {folders!r}."
    reading = Reading(plugin_disabled=plugin_is_disabled(root, folders))
    own = encoded_folder_name(root)
    prefixes = temp_prefixes(Path(tempfile.gettempdir()).resolve())
    parent_names = [folder.parent.name for folder in folders]
    for folder, parent_name in zip(folders, parent_names):
        if parent_name in OTHER_TOOL_PARENTS:
            reading.not_read.append((folder, NOT_CLAUDE))
        elif not folder.is_dir():
            reading.not_read.append((folder, NOT_FOUND))
        else:
            taken = 0
            paths = sorted(folder.glob(TRANSCRIPT_PATTERN))
            owners = [path.parent.name for path in paths]
            for path, owner in zip(paths, owners):
                if owner != own and is_temp_folder_name(owner, prefixes):
                    reading.left_out.add((owner, path.stem))
                else:
                    read_transcript(reading, path, owner == own, (owner, path.stem))
                    taken += 1
            reading.read.append((folder, taken))
    assert len(reading.read) + len(reading.not_read) == len(folders), f"read_folders lost a folder of {folders!r}"
    return reading


def usage_name(item):
    assert item.kind in KIND_CHANNELS, f"usage_name got the kind {item.kind!r}, which has no channel. Fix: pass a skill, agent, command or hook."
    name = item.name if item.kind == KIND_SKILL else item.name.removesuffix(PROSE_SUFFIX)
    assert name, f"usage_name made an empty name from {item!r}"
    return name


def is_shipped(item):
    assert item.path, f"is_shipped needs a component with a path, got {item!r}."
    shipped = item.path.split("/")[0] == PLUGIN_FOLDER_NAME
    assert shipped in (True, False), f"is_shipped computed {shipped!r} for {item.path!r}"
    return shipped


def hook_fits(component, seen):
    assert isinstance(component, str) and isinstance(seen, str), f"hook_fits needs two names, got {component!r} and {seen!r}."
    event, _, actual = seen.partition(HOOK_NAME_SEPARATOR)
    wanted, _, matcher = component.partition(" ")
    fits = event == wanted and matcher_fits(matcher, actual)
    assert fits in (True, False), f"hook_fits computed {fits!r} for {component!r} and {seen!r}"
    return fits


def matcher_fits(matcher, actual):
    assert isinstance(matcher, str) and isinstance(actual, str), f"matcher_fits needs two names, got {matcher!r} and {actual!r}."
    try:
        fits = matcher in MATCH_ALL_MATCHERS or re.fullmatch(matcher, actual) is not None
    except re.error:
        fits = False
    assert fits in (True, False), f"matcher_fits computed {fits!r} for {matcher!r} and {actual!r}"
    assert fits or matcher not in MATCH_ALL_MATCHERS, f"matcher_fits refused the match-all matcher {matcher!r} for {actual!r}"
    return fits


def counts_for(item, channel, seen, in_repo):
    assert channel in (CHANNEL_SKILL, CHANNEL_AGENT, CHANNEL_HOOK, CHANNEL_SLASH), f"counts_for got the unknown channel {channel!r}."
    assert isinstance(seen, str) and isinstance(in_repo, bool), f"counts_for needs a name and a flag, got {seen!r} and {in_repo!r}."
    shipped = is_shipped(item)
    if channel not in KIND_CHANNELS[item.kind] or not (shipped or in_repo):
        return False
    if item.kind == KIND_HOOK:
        return hook_fits(item.name, seen)
    name = usage_name(item)
    fits = seen == name or (shipped and seen.endswith(PLUGIN_SEPARATOR + name))
    assert fits in (True, False), f"counts_for computed {fits!r} for {item!r} and {seen!r}"
    return fits


def merged_stats(item, reading):
    assert isinstance(reading, Reading), f"merged_stats needs a Reading, got {reading!r}."
    assert item.kind in KIND_CHANNELS, f"merged_stats got the kind {item.kind!r}, which has no channel."
    merged = {channel: Stats() for channel in (CHANNEL_SKILL, CHANNEL_AGENT, CHANNEL_HOOK, CHANNEL_SLASH)}
    for (channel, seen, in_repo), stats in reading.stats.items():
        if counts_for(item, channel, seen, in_repo):
            target = merged[channel]
            target.count += stats.count
            target.sessions |= stats.sessions
            target.first = min(filter(None, (target.first, stats.first)), default=None)
            target.last = max(filter(None, (target.last, stats.last)), default=None)
    assert all(stats.count >= 0 for stats in merged.values()), f"merged_stats gave a negative count: {merged!r}"
    return merged


def fixed_note_row(item, shipped, reading):
    assert shipped in (True, False) and isinstance(reading, Reading), f"fixed_note_row needs a flag and a Reading, got {shipped!r} and {reading!r}."
    row = []
    if shipped and reading.plugin_disabled:
        row = [item.kind, item.name.replace("|", CELL_BAR), "", "", "", "", "", SCOPE_ALL, PLUGIN_DISABLED_NOTE]
    elif item.kind in (KIND_GIT_HOOK, KIND_HOOKIFY, KIND_MOD) or (item.kind == KIND_HOOK and item.note):
        row = [item.kind, item.name.replace("|", CELL_BAR), "", "", "", "", "", SCOPE_ALL if shipped else SCOPE_REPO, NOT_OBSERVABLE]
    assert len(row) in (0, len(TABLE_HEADER[1].strip("|").split("|"))), f"fixed_note_row gave {len(row)} cells for {item!r}"
    return row


def usage_row(item, reading):
    assert item.kind in (*KIND_CHANNELS, KIND_GIT_HOOK, KIND_HOOKIFY, KIND_MOD), f"usage_row got the unknown kind {item.kind!r}."
    assert isinstance(reading, Reading), f"usage_row needs a Reading, got {reading!r}."
    shipped = is_shipped(item)
    window = reading.windows[not shipped]
    fixed = fixed_note_row(item, shipped, reading)
    if fixed:
        return fixed
    merged = merged_stats(item, reading)
    calls = sum(merged[channel].count for channel in CALL_CHANNELS)
    times = [time for stats in merged.values() for time in (stats.first, stats.last) if time]
    sessions = set().union(*(stats.sessions for stats in merged.values()))
    note = ""
    if not calls and not merged[CHANNEL_SLASH].count:
        note = UNOBSERVED.format(sessions=len(window.sessions))
        if window.oldest:
            note += UNOBSERVED_WINDOW.format(oldest=window.oldest, newest=window.newest)
    cells = [item.kind, item.name.replace("|", CELL_BAR), calls, merged[CHANNEL_SLASH].count, min(times, default=""), max(times, default=""), len(sessions), SCOPE_ALL if shipped else SCOPE_REPO, note]
    row = [str(cell) for cell in cells]
    assert len(row) == len(TABLE_HEADER[1].strip("|").split("|")), f"usage_row gave {len(row)} cells for {item!r}"
    return row


def folder_lines(reading):
    assert isinstance(reading, Reading), f"folder_lines needs a Reading, got {reading!r}."
    lines = [f"- read: {folder} ({count} sessions)" for folder, count in reading.read]
    lines += [f"- not read: {folder} ({reason})" for folder, reason in reading.not_read]
    lines.append(LEFT_OUT_LINE.format(count=len(reading.left_out)))
    assert len(lines) == len(reading.read) + len(reading.not_read) + 1, f"folder_lines lost a folder of {reading!r}"
    return lines


def run_lines(reading):
    assert isinstance(reading, Reading), f"run_lines needs a Reading, got {reading!r}."
    window = reading.windows[False]
    versions = ", ".join(sorted(reading.versions)) or NONE_TIME
    lines = [
        f"{len(window.sessions)} sessions read, oldest {window.oldest or NONE_TIME}, newest {window.newest or NONE_TIME}.",
        f"Claude Code versions {versions}.",
        f"{reading.unreadable_lines} unreadable lines. {reading.unreadable_files} unreadable files.",
    ]
    assert len(lines) == 3, f"run_lines must give three lines, got {lines!r}"
    return lines


def usage_lines(root, folders, reading=None):
    assert isinstance(root, Path) and root.is_dir(), f"usage_lines needs the project folder, got {root!r}."
    assert isinstance(folders, tuple), f"usage_lines needs a tuple of transcript folders, got {folders!r}."
    reading = read_folders(root, folders) if reading is None else reading
    components = build_inventory(root)
    rows = [f"| {' | '.join(usage_row(item, reading))} |" for item in components]
    table = [*TABLE_HEADER, *rows] if rows else [NO_COMPONENTS]
    lines = [PRIVACY_RULE, "", *folder_lines(reading), "", *run_lines(reading), "", SCOPE_RULE.format(folder=encoded_folder_name(root)), HOOK_RULE, "", *table]
    assert len(rows) == len(components), f"usage_lines lost a component of {components!r}"
    return lines


