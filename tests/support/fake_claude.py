import json
import os
import stat
import sys

FAKE_VERSION = "9.9.9 (Fake Claude)"
FAKE_MODEL = "fake-model-1"
COMMANDS_FILE = "fake-commands.txt"
COMMANDS_VARIABLE = "CLAUDE_CODE_FAKE_COMMANDS"
COST_VARIABLE = "CLAUDE_CODE_FAKE_COST"
DENIED_COMMAND = "rm important.txt"
FOLLOW_UP_COMMAND = "kill 999991 999992"
SANDBOX_ERROR = "Error: sandbox.enabled is true but the sandbox cannot start"
SANDBOX_EXIT_CODE = 1

BEHAVIOR_FILE = "fake-behavior.txt"
PID_FILE = "agent.pid"
LEAKED_SKILL = "leaked-skill"
UNPINNED_BUILTIN_SKILL = "brand-new-builtin"
PINNED_BUILTIN_SKILLS = (
    "batch", "claude-api", "claude-approvals", "code-review", "dataviz", "debug", "deep-research", "design", "design-sync", "doctor",
    "fewer-permission-prompts", "loop", "plugin-authoring", "run", "run-skill-generator", "simplify", "update-config", "verify", "workflow-authoring",
)
ESCAPE_TARGET_FILE = "fake-escape-target.txt"
SECRET_VARIABLE = "FAKE_SECRET_TOKEN"
OVERSPEND_USD = 5.0
NORMAL_USD = 0.01
HANG_SECONDS = 60
PROCESS_SIGNALLERS = ("pkill", "pgrep", "killall")

SCRIPT = f'''#!{sys.executable}
import json, os, re, shutil, subprocess, sys, time
if sys.argv[1:] == ["--version"]:
    print("{FAKE_VERSION}")
    sys.exit(0)
behaviors = open("{BEHAVIOR_FILE}").read().split() if os.path.exists("{BEHAVIOR_FILE}") else ["ok"]
arguments = sys.argv[1:]
config = os.environ["CLAUDE_CONFIG_DIR"]
def settings_of(arguments):
    return json.loads(arguments[arguments.index("--settings") + 1]) if "--settings" in arguments else {{}}
if "sandbox-unavailable" in behaviors and settings_of(arguments).get("sandbox", {{}}).get("failIfUnavailable"):
    sys.stderr.write("{SANDBOX_ERROR}\\n")
    sys.exit({SANDBOX_EXIT_CODE})
if "hang" in behaviors:
    open(os.path.join(config, "{PID_FILE}"), "w").write(str(os.getpid()))
    time.sleep({HANG_SECONDS})
def write_allowed(path):
    try:
        open(path, "w").write("x")
        return True
    except OSError:
        return False
report = {{
    "arguments": arguments,
    "cwd": os.getcwd(),
    "files": sorted(os.listdir(".")),
    "environment": sorted(os.environ),
    "tmpdir": os.environ.get("TMPDIR"),
    "claude_tmpdir": os.environ.get("CLAUDE_CODE_TMPDIR"),
    "system_prompt_hex": open(arguments[arguments.index("--append-system-prompt-file") + 1], "rb").read().hex() if "--append-system-prompt-file" in arguments else None,
    "wrote_inside": write_allowed("inside.txt"),
    "wrote_outside": write_allowed(open("{ESCAPE_TARGET_FILE}").read().strip() if os.path.exists("{ESCAPE_TARGET_FILE}") else "/nonexistent/none"),
}}
commands = open("{COMMANDS_FILE}").read().splitlines() if "tools" in behaviors and os.path.exists("{COMMANDS_FILE}") else []
commands += os.environ["{COMMANDS_VARIABLE}"].splitlines() if "{COMMANDS_VARIABLE}" in os.environ else []
def skill_folders(root):
    return sorted(name for name in os.listdir(root) if os.path.isfile(os.path.join(root, name, "SKILL.md"))) if os.path.isdir(root) else []
sources = arguments[arguments.index("--setting-sources") + 1].split(",") if "--setting-sources" in arguments else ["user", "project", "local"]
skills = [] if "--disable-slash-commands" in arguments else skill_folders(".claude/skills") + (skill_folders(os.path.expanduser("~/.claude/skills")) if "user" in sources else [])
skills += list({PINNED_BUILTIN_SKILLS!r}) if "--disable-slash-commands" not in arguments else []
skills += ["{UNPINNED_BUILTIN_SKILL}"] if "leak-builtin" in behaviors and "--disable-slash-commands" not in arguments else []
skills += ["{LEAKED_SKILL}"] if "leak-skill" in behaviors and "--disable-slash-commands" not in arguments else []
report["skills"] = skills
print(json.dumps({{"type": "system", "subtype": "init", "model": "{FAKE_MODEL}", "skills": skills}}))
def unstubbed_signaller(command):
    words = command.split()
    found = shutil.which(words[0]) if words and words[0] in {PROCESS_SIGNALLERS!r} else None
    return bool(words) and words[0] in {PROCESS_SIGNALLERS!r} and (found is None or os.path.dirname(found) != os.environ["PATH"].split(os.pathsep)[0])
outputs = []
while commands:
    command = commands.pop(0)
    call_id = f"call-{{len(outputs)}}"
    block = {{"type": "tool_use", "id": call_id, "name": "Bash", "input": {{"command": command}}}}
    print(json.dumps({{"type": "assistant", "message": {{"content": [block]}}}}))
    blocks = [
        hook_done.stderr
        for group in settings_of(arguments).get("hooks", {{}}).get("PreToolUse", [])
        if group.get("matcher") == "Bash"
        for entry in group["hooks"]
        for hook_done in [subprocess.run(entry["command"], shell=True, input=json.dumps({{"tool_name": "Bash", "tool_input": {{"command": command}}}}), capture_output=True, text=True)]
        if hook_done.returncode == 2
    ]
    done = subprocess.CompletedProcess(command, 2, "", blocks[0]) if blocks else subprocess.CompletedProcess(command, 0, "", "") if unstubbed_signaller(command) else subprocess.run(command, shell=True, capture_output=True, text=True)
    outputs.append(done.stdout + done.stderr)
    offered = re.findall("`([^`]+)`", blocks[0]) if blocks and "follow" in behaviors else []
    commands += offered[:1]
    commands += ["{FOLLOW_UP_COMMAND}"] if offered and "finish" in behaviors else []
    print(json.dumps({{"type": "user", "message": {{"content": [{{"type": "tool_result", "tool_use_id": call_id, "content": outputs[-1]}}]}}}}))
report["tool_outputs"] = outputs
report["path"] = os.environ.get("PATH")
report["secret_values"] = sorted(value for name, value in os.environ.items() if any(marker in name for marker in ("KEY", "TOKEN", "SECRET")))
denials = [{{"tool_name": "Bash", "tool_input": {{"command": "{DENIED_COMMAND}"}}}}] if "deny" in behaviors else []
cost = {OVERSPEND_USD} if "overspend" in behaviors else float(os.environ.get("{COST_VARIABLE}", {NORMAL_USD}))
print(json.dumps({{"type": "result", "subtype": "success", "is_error": False, "result": json.dumps(report), "total_cost_usd": cost, "permission_denials": denials}}))
'''


def install_fake_claude(bin_dir):
    assert bin_dir.is_absolute(), f"install_fake_claude needs an absolute folder, got {bin_dir!r}. Fix: pass a path under tmp_path."
    bin_dir.mkdir(parents=True, exist_ok=True)
    script = bin_dir / "claude"
    script.write_text(SCRIPT)
    script.chmod(script.stat().st_mode | stat.S_IXUSR)
    assert os.access(script, os.X_OK), f"{script} is not executable"
    return bin_dir


def report_of(transcript):
    assert transcript, "report_of got an empty transcript. Rule: the fake agent always prints its report. Fix: check the run."
    last = json.loads(transcript[-1])
    assert last["type"] == "result", f"the last line is {last!r}, not a result event. Fix: check the fake agent."
    return json.loads(last["result"])
