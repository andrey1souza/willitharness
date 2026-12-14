import json

SECRET = "planted private text"
VERSION_NEW = "2.1.322"


def line_of(record):
    assert isinstance(record, dict), f"line_of needs an object, got {record!r}."
    return json.dumps(record, separators=(",", ":"))


def stamp(second):
    assert 0 < second < 10, f"stamp needs a day from 1 to 9, got {second!r}."
    return f"2026-11-0{second}T10:00:00.000Z"


def skill_call(call_id, skill, second):
    block = {"type": "tool_use", "id": call_id, "name": "Skill", "input": {"skill": skill, "args": SECRET}}
    return line_of({"type": "assistant", "version": VERSION_NEW, "timestamp": stamp(second), "message": {"content": [block, {"type": "text", "text": SECRET}]}})


def agent_call(call_id, agent, second):
    block = {"type": "tool_use", "id": call_id, "name": "Agent", "input": {"subagent_type": agent, "prompt": SECRET}}
    return line_of({"type": "assistant", "version": VERSION_NEW, "timestamp": stamp(second), "message": {"content": [block]}})


def slash_line(name, second):
    text = f"<command-message>x</command-message><command-name>/{name}</command-name><command-args>{SECRET}</command-args>"
    return line_of({"type": "user", "version": VERSION_NEW, "timestamp": stamp(second), "message": {"content": text}})


def hook_run_line(tool_id, hook_name, second):
    attachment = {"type": "hook_success", "hookName": hook_name, "hookEvent": hook_name.split(":")[0], "toolUseID": tool_id, "command": "python3 guard.py", "stdout": SECRET}
    return line_of({"type": "attachment", "version": VERSION_NEW, "timestamp": stamp(second), "attachment": attachment})


def plugin_note_line(row_id, plugin, second, fields=None):
    attachment = {"type": "plugin_note", "plugin": plugin, "rowUuid": row_id, "content": [SECRET], **(fields or {})}
    return line_of({"type": "attachment", "version": VERSION_NEW, "timestamp": stamp(second), "attachment": attachment})


def listing_line(second):
    shape = {"tools": [{"name": "Skill", "input_schema": {"skill": SECRET}}]}
    offered = {"name": "Skill", "input": {"skill": "local"}}
    return line_of({"type": "api-request-shape", "version": VERSION_NEW, "timestamp": stamp(second), "shape": shape, "message": {"content": [offered]}})


def write_session(home, folder, session, lines):
    path = home / ".claude" / "projects" / folder / f"{session}.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n")
    assert path.is_file(), f"write_session did not create {path}"
    return path
