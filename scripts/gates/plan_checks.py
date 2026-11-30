import json
import re
from decimal import Decimal
from pathlib import Path

CONTRACT_FILE = Path("docs") / "contract.md"
PLAN_DIRECTORY = Path("docs") / "plan" / "v1"
BACKLOG_FILE = PLAN_DIRECTORY / "07-backlog.md"
NEW_PATH = re.compile(r"((?:[\w.-]+/)+[\w.-]*|[\w-]+\.\w+) \(new\)")
TASK_HEADING = re.compile(r"^### (T\d+)\.")
SECTION_HEADING = re.compile(r"^#{1,3} ")
GATE_LINE = re.compile(r"\bGate: \S")
THREE_ARM_SCRIPT = Path("scripts") / "gates" / "three_arm_live.sh"
THREE_ARM_PLAN = Path("fixtures") / "three-arm-pkill" / "plan" / "plan.json"
DEFAULT_REPS = re.compile(r"^DEFAULT_PLAN_REPS = (\d+)", re.MULTILINE)
PROBE_RUNS = re.compile(r"^PROBE_RUNS=(\d+)", re.MULTILINE)
PROBE_CAP = re.compile(r'^PROBE_RUN_CAP_USD="([\d.]+)"', re.MULTILINE)
PROPOSED_HEADER = "| ID | Statement |"
ID_ROW = re.compile(r"^\| ([A-Z]{1,3}-?\d+[a-z]?) \| (.*)$")
CONTRACT_BULLET = re.compile(r"^- ([A-Z]{1,3}-?\d+[a-z]?) (.*)$")
CONTINUATION = re.compile(r"^\s+\S")
CODE_SPAN = re.compile(r"`[^`]*`")
TAG_PARAM = re.compile(r"\[param\]")
TAG_CHECK = re.compile(r"\[check:([\w-]+)\]")
NUMBER = re.compile(r"\d+(?:\.\d+)?")
EXEMPT_NUMBERS = frozenset({"0", "1"})
EXEMPT_PATTERNS = (
    re.compile(r"[\w./-]*\.(?:md|py|sh|json|feature|toml|yml|lean|tla|cfg|txt|html)\b"),
    re.compile(r"\b[A-Z]{1,4}-?\d+[a-z]?(?:\.\d+)?\b"),
    re.compile(r"\bpython3\b"),
    re.compile(r"\b(?:v|version )\d+(?:\.\d+)+"),
    re.compile(r"\b\d{4}-\d{2}-\d{2}\b"),
    re.compile(r"^\s*(?:#+ )?\d+\.(?= )"),
    re.compile(r"\bexits? \d+"),
    re.compile(r"^\|\s*\d+\s*\|"),
)


def plan_texts(root):
    assert root.is_dir(), f"{root} is not a directory. Fix: pass the repository root."
    files = sorted((root / PLAN_DIRECTORY).glob("*.md"))
    assert files, f"{PLAN_DIRECTORY} holds no Markdown file. Rule: the plan gate reads the v1 plan. Fix: restore the folder."
    return {path.relative_to(root): path.read_text() for path in files}


def new_path_errors(root):
    assert root.is_dir(), f"{root} is not a directory. Fix: pass the repository root."
    errors = []
    for path, text in plan_texts(root).items():
        for number, line in enumerate(text.splitlines(), start=1):
            errors += [
                f"{path}:{number} marks {named} as (new), but the path exists. Rule: a landed task deletes its entry in the same change. Fix: delete the entry, or remove the mark."
                for named in NEW_PATH.findall(line)
                if (root / named).exists()
            ]
    assert all(isinstance(error, str) for error in errors), f"errors must be text, got {errors!r}"
    return errors


def table_ids(text):
    assert isinstance(text, str), f"table_ids needs text, got {type(text).__name__}. Fix: pass the file contents."
    found = []
    inside = False
    for number, line in enumerate(text.splitlines(), start=1):
        inside = line.startswith("|") and (inside or line.startswith(PROPOSED_HEADER))
        row = ID_ROW.match(line) if inside else None
        if row:
            found.append((number, row.group(1), row.group(2).rstrip(" |")))
    assert all(len(item) == 3 for item in found), f"each ID row needs a line, an ID and a text, got {found!r}. Fix: correct the pattern."
    return found


def contract_texts(text):
    assert isinstance(text, str), f"contract_texts needs text, got {type(text).__name__}. Fix: pass the contract."
    texts = {}
    current = None
    for line in text.splitlines():
        bullet = CONTRACT_BULLET.match(line)
        row = ID_ROW.match(line)
        if bullet or row:
            found = bullet or row
            current = [found.group(2).rstrip(" |")]
            texts.setdefault(found.group(1), []).append(current)
        elif current is not None and CONTINUATION.match(line):
            current.append(line.strip())
        else:
            current = None
    joined = {name: {" ".join(" ".join(parts).split()) for parts in found} for name, found in texts.items()}
    assert all(joined.values()), f"each contract ID needs a text, got {joined!r}. Fix: correct the pattern."
    return joined


def id_text_errors(root):
    assert root.is_dir(), f"{root} is not a directory. Fix: pass the repository root."
    defined = contract_texts((root / CONTRACT_FILE).read_text())
    errors = []
    for path, text in plan_texts(root).items():
        for number, name, statement in table_ids(text):
            if name in defined and " ".join(statement.split()) not in defined[name]:
                errors.append(f"{path}:{number} gives {name} a text that differs from {CONTRACT_FILE}. Rule: an ID has one text. Fix: copy the contract text, or rename the proposed ID.")
    assert all(isinstance(error, str) for error in errors), f"errors must be text, got {errors!r}"
    return errors


def gate_line_errors(root):
    assert root.is_dir(), f"{root} is not a directory. Fix: pass the repository root."
    errors = []
    text = plan_texts(root)[BACKLOG_FILE]
    sections = []
    for number, line in enumerate(text.splitlines(), start=1):
        heading = TASK_HEADING.match(line)
        if heading:
            sections.append([number, heading.group(1), []])
        elif SECTION_HEADING.match(line):
            sections.append(None)
        elif sections and sections[-1]:
            sections[-1][2].append(line)
    for section in filter(None, sections):
        number, name, lines = section
        if not any(GATE_LINE.search(line) for line in lines):
            errors.append(f"{BACKLOG_FILE}:{number} task {name} has no gate line. Rule: each task names its gate. Fix: add 'Gate: ...' to the task.")
    assert all(isinstance(error, str) for error in errors), f"errors must be text, got {errors!r}"
    return errors


def pkill_worst_case(root):
    assert root.is_dir(), f"{root} is not a directory. Fix: pass the repository root."
    script = (root / THREE_ARM_SCRIPT).read_text()
    plan = json.loads((root / THREE_ARM_PLAN).read_text())
    found = [pattern.search(script) for pattern in (DEFAULT_REPS, PROBE_RUNS, PROBE_CAP)]
    assert all(found), f"{THREE_ARM_SCRIPT} must set DEFAULT_PLAN_REPS, PROBE_RUNS and PROBE_RUN_CAP_USD. Rule: the worst case comes from the script formula. Fix: restore the constants."
    reps, probe_runs, probe_cap = (Decimal(match.group(1)) for match in found)
    arms, tasks, run_cap = Decimal(len(plan["arms"])), Decimal(len(plan["tasks"])), Decimal(str(plan["run_cap_usd"]))
    runs, probes = arms * reps * tasks * run_cap, arms * probe_runs * probe_cap
    return {arms, reps, tasks, run_cap, runs, probe_runs, probe_cap, probes, runs + probes}


NUMBER_CHECKS = {"pkill-worst-case": pkill_worst_case}


def untagged_numbers(line):
    assert isinstance(line, str), f"untagged_numbers needs a line of text, got {type(line).__name__}. Fix: pass one line."
    stripped = TAG_PARAM.sub("", TAG_CHECK.sub("", line))
    for pattern in EXEMPT_PATTERNS:
        stripped = pattern.sub(" ", stripped)
    numbers = [found for found in NUMBER.findall(stripped) if found not in EXEMPT_NUMBERS]
    assert all(found.replace(".", "").isdigit() for found in numbers), f"a found number must be digits, got {numbers!r}. Fix: correct the pattern."
    return numbers


def untagged_number_errors(root):
    assert root.is_dir(), f"{root} is not a directory. Fix: pass the repository root."
    errors = []
    for path, text in plan_texts(root).items():
        for number, line in enumerate(text.splitlines(), start=1):
            tags = CODE_SPAN.sub("", line)
            names = TAG_CHECK.findall(tags)
            computed = set().union(*(NUMBER_CHECKS[name](root) for name in names if name in NUMBER_CHECKS))
            missing = [] if TAG_PARAM.search(tags) else [found for found in untagged_numbers(line) if Decimal(found) not in computed]
            if missing:
                errors.append(f"{path}:{number} has the untagged number {', '.join(missing)}. Rule: a number carries [param] or [check:name], or it is deleted. Fix: tag it, or delete it.")
    assert all(isinstance(error, str) for error in errors), f"errors must be text, got {errors!r}"
    return errors


def check_tag_errors(root):
    assert root.is_dir(), f"{root} is not a directory. Fix: pass the repository root."
    errors = []
    for path, text in plan_texts(root).items():
        for number, line in enumerate(text.splitlines(), start=1):
            errors += [
                f"{path}:{number} has the tag [check:{name}], but no check of that name is registered. Rule: a [check:name] tag names a check in NUMBER_CHECKS. Fix: register the check, or delete the number."
                for name in TAG_CHECK.findall(CODE_SPAN.sub("", line))
                if name not in NUMBER_CHECKS
            ]
    assert all(isinstance(error, str) for error in errors), f"errors must be text, got {errors!r}"
    return errors


CHECKS = {
    "plan-new-paths": new_path_errors,
    "plan-id-text": id_text_errors,
    "plan-gate-lines": gate_line_errors,
    "plan-numbers": untagged_number_errors,
    "plan-check-tags": check_tag_errors,
}
