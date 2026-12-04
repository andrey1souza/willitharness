import json
import re
from pathlib import Path

import docs_freshness
from audit_docs import module_constant
from willitharness.load_report import split_skill

MANIFEST_FILE = Path("plugin") / ".claude-plugin" / "plugin.json"
SKILL_FILE = Path("plugin") / "skills" / "audit-rules" / "SKILL.md"
MANIFEST_FIELDS = ("name", "version", "description")
SKILL_FIELDS = ("name", "description")
PAID_SOURCE = Path("src") / "willitharness" / "paid_step.py"
RULES_SOURCE = Path("src") / "willitharness" / "pipeline_rules.py"
PAID_COMMAND_CONSTANT = "PAID_COMMAND"
WORST_CASE_CONSTANT = "WORST_CASE_SENTENCE"
STATE_CONSTANT = "STATE_SENTENCE"
OUTPUT_CONSTANT = "AUDIT_OUTPUT_SENTENCE"
FORMULA_MARK = ": "
COMMAND_NAME = "audit"
PROGRAM = "willitharness"
COMMAND_TEXT = f"{PROGRAM} {COMMAND_NAME}"
CAP_OPTION = "--cap-usd"
REPORT_PHRASE = "Show the whole report"
CAP_PHRASE = "Ask the user for a cap"
ACCEPT_SENTENCE = "Run nothing paid until the user accepts the worst case."
REQUIRED_PHRASES = ("Never edit", "Paid tests", REPORT_PHRASE, CAP_PHRASE, ACCEPT_SENTENCE)
ALLOWED_TOOLS_FIELD = "allowed-tools"
DISALLOWED_TOOLS_FIELD = "disallowed-tools"
WRITE_TOOLS = ("Edit", "Write", "NotebookEdit")
ALLOWED_RULE = f"Bash({COMMAND_TEXT} *)"
TOOL_RULE = re.compile(r"[^\s,()]+(?:\([^)]*\))?")
COMMAND_MENTION = re.compile(rf"{PROGRAM}\s+(\S+)")
MENTION_TRIM = "`'\".,;:)"
MAX_SENTENCE_WORDS = 20
SENTENCE_BREAK = re.compile(r"(?<=[.!?])(?<!\be\.g\.)(?<!\bi\.e\.)\s+")
UNSPACED_JOIN = re.compile(r"(?<=\S)(?:[\u2014\u2013/]|--)(?=\S)")
BLOCK_LINE = re.compile(r"(?:[-*+]\s|\d+[.)]\s|\||#|>|<!--)")
FENCES = ("```", "~~~")
WORD = re.compile(r"\S+")
JSON_TYPES = (str, int, float, bool, list, dict)


def is_filled_text(value):
    assert value is None or isinstance(value, JSON_TYPES), f"is_filled_text reads a value of the manifest, got {value!r}. Fix: pass parsed JSON."
    result = isinstance(value, str) and bool(value.strip())
    assert result is True or result is False, f"is_filled_text built the non-boolean {result!r} for {value!r}"
    return result


def manifest_errors(root):
    assert root.is_dir(), f"{root} is not a directory. Fix: pass the repository root."
    path = root / MANIFEST_FILE
    if not path.is_file():
        return [f"{MANIFEST_FILE} is missing. Rule: the plugin has a manifest. Fix: restore the file."]
    try:
        manifest = json.loads(path.read_text())
    except json.JSONDecodeError:
        return [f"{MANIFEST_FILE} is not valid JSON. Rule: Claude Code reads the manifest as JSON. Fix: correct the file."]
    missing = [field for field in MANIFEST_FIELDS if not isinstance(manifest, dict) or not is_filled_text(manifest.get(field))]
    errors = [f"{MANIFEST_FILE} lacks {field}. Rule: the manifest names the plugin. Fix: add the field." for field in missing]
    assert len(errors) == len(missing), f"manifest_errors lost an error: {errors!r} for {missing!r}"
    return errors


def sentences(text):
    assert isinstance(text, str), f"sentences needs text, got {text!r}."
    units = []
    in_fence = False
    after_prose = False
    for line in text.splitlines():
        stripped = line.strip()
        fence = stripped.startswith(FENCES)
        literal = in_fence or fence
        in_fence = in_fence != fence
        prose = bool(stripped) and not literal and not BLOCK_LINE.match(stripped)
        if prose and after_prose:
            units[-1] += " " + stripped
        elif stripped:
            units.append(stripped)
        after_prose = prose
    result = [sentence for unit in units for sentence in SENTENCE_BREAK.split(unit) if sentence]
    assert all(isinstance(sentence, str) for sentence in result), f"sentences must return text, got {result!r}"
    return result


def word_count(sentence):
    assert isinstance(sentence, str), f"word_count needs text, got {sentence!r}."
    count = len(WORD.findall(UNSPACED_JOIN.sub(" ", sentence)))
    assert count <= len(sentence), f"word_count built {count!r} words from {len(sentence)} characters of {sentence!r}"
    return count


def sentence_errors(body):
    assert isinstance(body, str), f"sentence_errors needs text, got {body!r}."
    errors = [
        f"{SKILL_FILE} has a sentence of {word_count(sentence)} words: {sentence!r}. Rule: a sentence has {MAX_SENTENCE_WORDS} words or fewer. Fix: split it."
        for sentence in sentences(body)
        if word_count(sentence) > MAX_SENTENCE_WORDS
    ]
    assert all(isinstance(error, str) for error in errors), f"sentence_errors must return text, got {errors!r}"
    return errors


def read_constant(root, source, name):
    assert root.is_dir(), f"{root} is not a directory. Fix: pass the repository root."
    assert isinstance(source, Path) and name, f"read_constant needs a source path and a constant name, got {source!r} and {name!r}. Fix: pass both."
    value = module_constant((root / source).read_text(), name)
    assert isinstance(value, str) and value, f"{name} of {source} must be a non-empty text, got {value!r}. Fix: restore the constant."
    return value


def named_commands(body):
    assert isinstance(body, str), f"named_commands needs the skill text, got {body!r}. Fix: pass the body."
    commands = [name for name in (mention.strip(MENTION_TRIM) for mention in COMMAND_MENTION.findall(body)) if name]
    assert all(isinstance(command, str) for command in commands), f"named_commands must return text, got {commands!r}"
    return commands


def skill_command_errors(root, body):
    assert root.is_dir(), f"{root} is not a directory. Fix: pass the repository root."
    assert isinstance(body, str), f"skill_command_errors needs the skill text, got {body!r}. Fix: pass the body."
    usage = docs_freshness.usage_text((root / docs_freshness.CLI_FILE).read_text())
    commands = docs_freshness.usage_commands(usage)
    paid_command = read_constant(root, PAID_SOURCE, PAID_COMMAND_CONSTANT)
    errors = []
    for name in (COMMAND_NAME, paid_command):
        if name not in commands:
            errors.append(f"the CLI has no {name} command, but {SKILL_FILE} names it. Rule: a skill names a real command. Fix: add the command or correct the skill.")
        if f"{PROGRAM} {name}" not in body:
            errors.append(f"{SKILL_FILE} never names `{PROGRAM} {name}`. Rule: the skill runs the real command. Fix: add the line.")
    errors += [
        f"{SKILL_FILE} names `{PROGRAM} {command}`. Rule: the skill runs only {COMMAND_NAME} and {paid_command}, and neither writes to the audited folder. Fix: delete the command."
        for command in sorted(set(named_commands(body)) - {COMMAND_NAME, paid_command})
    ]
    if CAP_OPTION not in usage:
        errors.append(f"the CLI usage lacks {CAP_OPTION}. Rule: the skill asks for the cap of a real option. Fix: restore the option.")
    assert all(isinstance(error, str) for error in errors), f"skill_command_errors must return text, got {errors!r}"
    return errors


def paid_step_errors(root, body):
    assert root.is_dir(), f"{root} is not a directory. Fix: pass the repository root."
    assert isinstance(body, str), f"paid_step_errors needs the skill text, got {body!r}. Fix: pass the body."
    paid_command = read_constant(root, PAID_SOURCE, PAID_COMMAND_CONSTANT)
    formula = read_constant(root, PAID_SOURCE, WORST_CASE_CONSTANT).partition(FORMULA_MARK)[2]
    assert formula, f"{WORST_CASE_CONSTANT} of {PAID_SOURCE} holds no formula after {FORMULA_MARK!r}. Fix: restore the sentence."
    quoted = (read_constant(root, PAID_SOURCE, STATE_CONSTANT), read_constant(root, RULES_SOURCE, OUTPUT_CONSTANT))
    errors = [f"{SKILL_FILE} lacks the sentence {sentence!r}. Rule: the skill quotes the rule of the source. Fix: copy the sentence." for sentence in quoted if sentence not in body]
    if CAP_OPTION not in body:
        errors.append(f"{SKILL_FILE} never names {CAP_OPTION}. Rule: the paid step needs the cap of the user. Fix: add the option.")
    if formula not in body:
        errors.append(f"{SKILL_FILE} never shows the worst case {formula!r}. Rule: the user sees the worst case before the paid step. Fix: add the formula.")
    steps = (COMMAND_TEXT, REPORT_PHRASE, CAP_PHRASE, formula, f"{PROGRAM} {paid_command}")
    positions = [body.index(step) for step in steps if step in body]
    if positions != sorted(positions):
        errors.append(f"{SKILL_FILE} gives the steps in the wrong order. Rule: the order is the audit, the whole report, the cap, the worst case, the paid command. Fix: reorder the lines.")
    assert all(isinstance(error, str) for error in errors), f"paid_step_errors must return text, got {errors!r}"
    return errors


def tool_errors(fields):
    assert isinstance(fields, dict), f"tool_errors needs the frontmatter fields, got {fields!r}. Fix: pass the fields."
    allowed = TOOL_RULE.findall(fields.get(ALLOWED_TOOLS_FIELD, ""))
    removed = TOOL_RULE.findall(fields.get(DISALLOWED_TOOLS_FIELD, ""))
    errors = []
    if not allowed:
        errors.append(f"{SKILL_FILE} lacks {ALLOWED_TOOLS_FIELD} in its frontmatter. Rule: the skill lists the tools it may use. Fix: add the field.")
    elif allowed != [ALLOWED_RULE]:
        errors.append(f"{SKILL_FILE} lists {', '.join(allowed)} in {ALLOWED_TOOLS_FIELD}. Rule: the field runs a tool without asking, and only the free audit may run that way. Fix: list only {ALLOWED_RULE}.")
    missing = [tool for tool in WRITE_TOOLS if tool not in removed]
    if missing:
        errors.append(f"{SKILL_FILE} does not list {', '.join(missing)} in {DISALLOWED_TOOLS_FIELD}. Rule: the skill removes the tools that edit files. Fix: list them.")
    assert all(isinstance(error, str) for error in errors), f"tool_errors must return text, got {errors!r}"
    return errors


def skill_errors(root):
    assert root.is_dir(), f"{root} is not a directory. Fix: pass the repository root."
    path = root / SKILL_FILE
    if not path.is_file():
        return [f"{SKILL_FILE} is missing. Rule: the plugin has the audit skill. Fix: restore the file."]
    fields, body = split_skill(path.read_text())
    if not fields:
        return [f"{SKILL_FILE} has no frontmatter. Rule: a skill opens with a name and a description. Fix: add the block."]
    errors = [f"{SKILL_FILE} lacks {field} in its frontmatter. Rule: a skill has both fields. Fix: add it." for field in SKILL_FIELDS if not fields.get(field)]
    if fields.get("name") and fields["name"] != SKILL_FILE.parent.name:
        errors.append(f"the skill name {fields['name']!r} differs from its folder {SKILL_FILE.parent.name!r}. Rule: the folder carries the name. Fix: make them equal.")
    errors += [f"{SKILL_FILE} lacks the phrase {phrase!r}. Rule: the skill states the read-only rule and the paid step. Fix: restore the sentence." for phrase in REQUIRED_PHRASES if not any(sentence.startswith(phrase) for sentence in sentences(body))]
    result = [*errors, *skill_command_errors(root, body), *paid_step_errors(root, body), *tool_errors(fields), *sentence_errors(body), *sentence_errors(fields.get("description", ""))]
    assert len(result) >= len(errors), f"skill_errors lost an error: {result!r}"
    return result


def plugin_errors(root):
    assert root.is_dir(), f"{root} is not a directory. Fix: pass the repository root."
    result = [*manifest_errors(root), *skill_errors(root)]
    assert all(isinstance(error, str) for error in result), f"plugin_errors must return text, got {result!r}"
    return result


CHECKS = {"plugin-files": plugin_errors}
