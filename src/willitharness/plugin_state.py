import json
from dataclasses import dataclass
from pathlib import Path

from willitharness.inventory import HOOKS_FILE_PATHS
from willitharness.load_report import LoadRefused, read_file
from willitharness.stream import UNREADABLE_LINE_ERRORS

OTHER_TOOL_FOLDERS = (Path(".cursor") / "projects",)
OTHER_TOOL_PARENTS = frozenset(folder.parent.name for folder in OTHER_TOOL_FOLDERS)
PLUGIN_FOLDER_NAME = "plugin"
MANIFEST_IN_PLUGIN = Path(".claude-plugin") / "plugin.json"
PLUGIN_MANIFEST = Path(PLUGIN_FOLDER_NAME) / MANIFEST_IN_PLUGIN
HOOKS_FOLDER_NAME = "hooks"
CLAUDE_FOLDER = Path(".claude")
PLUGIN_NAME_KEY = "name"
SETTINGS_FILE_NAME = "settings.json"
ENABLED_PLUGINS_KEY = "enabledPlugins"
ENABLED_PLUGIN_SEPARATOR = "@"


@dataclass(frozen=True)
class PluginState:
    name: str | None = None
    disabled: bool = False
    enabled: bool = False


def plugin_name(root, manifest_path, parse=json.loads):
    assert isinstance(root, Path) and callable(parse), f"plugin_name needs a Path and a parser, got {root!r} and {parse!r}."
    if not root.is_dir():
        return None
    try:
        manifest = parse(read_file(root, manifest_path))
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


def plugin_state(root, folders, manifest_path):
    assert isinstance(root, Path) and isinstance(folders, tuple), f"plugin_state needs a Path and a tuple, got {root!r} and {folders!r}."
    name = plugin_name(root, manifest_path)
    flags = [flag for folder in claude_folders(folders) for flag in enabled_flags(folder.parent, name)] if name else []
    disabled = bool(flags) and not any(flags)
    state = PluginState(name, disabled, any(flags))
    assert disabled in (True, False), f"plugin_state computed {disabled!r} for {root!r}"
    assert not disabled or name, f"plugin_state named no plugin for {root!r}"
    assert not (state.disabled and state.enabled), f"plugin_state made {state!r} both disabled and enabled"
    return state


def mod_manifest(relative):
    assert isinstance(relative, Path) and not relative.is_absolute(), f"mod_manifest needs a path relative to the project, got {relative!r}."
    folder = relative.parent.parent if relative.parent.name == HOOKS_FOLDER_NAME else relative.parent
    manifest = None if folder == CLAUDE_FOLDER else folder / MANIFEST_IN_PLUGIN
    assert manifest is None or manifest.name == MANIFEST_IN_PLUGIN.name, f"mod_manifest gave {manifest!r} for {relative!r}"
    return manifest


def hooks_file_state(root, folders, relative):
    assert isinstance(root, Path) and isinstance(folders, tuple) and isinstance(relative, Path), f"hooks_file_state needs a Path, a tuple and a Path, got {root!r}, {folders!r} and {relative!r}."
    manifest = mod_manifest(relative)
    state = PluginState() if manifest is None else plugin_state(root, folders, manifest)
    assert manifest is not None or state.name is None, f"hooks_file_state gave {state!r} to {relative!r}, which has no plugin"
    return state


def mod_plugin_states(root, folders):
    assert isinstance(root, Path) and isinstance(folders, tuple), f"mod_plugin_states needs a Path and a tuple, got {root!r} and {folders!r}."
    states = {relative.as_posix(): hooks_file_state(root, folders, relative) for relative in HOOKS_FILE_PATHS}
    assert len(states) == len(HOOKS_FILE_PATHS), f"mod_plugin_states lost a hooks file of {HOOKS_FILE_PATHS!r}"
    return states
